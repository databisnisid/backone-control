from django.core.management.base import BaseCommand

from controllers.client import ControllerError, ZTClient
from devices.models import Device
from networks.models import Network


class Command(BaseCommand):
    help = "Poll controller peer presence; write last_seen only when online is observed (V11)."

    def add_arguments(self, parser):
        parser.add_argument("--network", help="Limit to one network id")

    def handle(self, *args, **options):
        client_cache = {}
        qs = Network.objects.select_related("controller")
        if options.get("network"):
            qs = qs.filter(network_id=options["network"])
        for net in qs:
            c = net.controller
            client = client_cache.setdefault(c.id, ZTClient(c.uri, c.token))
            for d in Device.objects.filter(network=net, authorized=True):
                try:
                    online = client.member_online(d.member_id)
                except ControllerError:
                    # V11: failed read leaves online + last_seen untouched.
                    continue
                d.mark_seen(online)
