from django.utils import timezone

from config.api import body, error, ok, require_org
from controllers.client import ControllerError, ZTClient
from controllers.models import Controller
from devices.models import Device
from networks.models import Network
from orgs.rbac import can_manage, limit_denial


def _network(n, with_commands=False):
    data = {
        "id": n.id, "network_id": n.network_id, "name": n.name,
        "description": n.description, "controller_id": n.controller_id,
        "created_at": n.created_at.isoformat(),
    }
    if with_commands:
        data["join_commands"] = join_commands(n.network_id)
    return data


def join_commands(network_id):
    return {
        "linux": f"curl -s https://install.zerotier.com | sudo bash && sudo zerotier-cli join {network_id}",
        "macos": f"curl -s https://install.zerotier.com | sudo bash && sudo zerotier-cli join {network_id}",
        "windows": f"zerotier-cli.bat join {network_id}",
        "android": f"ZeroTier app -> Add Network -> {network_id}",
        "ios": f"ZeroTier app -> Add Network -> {network_id}",
    }


def _client(controller):
    return ZTClient(controller.uri, controller.token)


@require_org
def networks(request):
    org = request.user.org
    if request.method == "GET":
        qs = org.networks.select_related("controller").order_by("id")
        return ok({"networks": [_network(n) for n in qs]})
    if request.method != "POST":
        return error("method_not_allowed", 405)
    if not can_manage(request.user):
        return error("admin_required", 403)
    denial = limit_denial(org, "networks")
    if denial:
        return error(denial, 403)
    controller = Controller.objects.order_by("id").first()
    if controller is None:
        return error("no_controller", 409)
    data = body(request)
    name = (data.get("name") or "").strip()
    if not name:
        return error("invalid_input", 400)
    try:
        created = _client(controller).create_network(name) or {}
    except ControllerError as exc:
        return error("controller_error", 502, detail=str(exc))
    nid = created.get("id") or created.get("nwid")
    if not nid:
        return error("controller_error", 502, detail="no network id returned")
    net = Network.objects.create(
        org=org, controller=controller, network_id=nid,
        name=name, description=(data.get("description") or "").strip(),
    )
    return ok({"network": _network(net)}, status=201)


def _org_network(org, network_id):
    return Network.objects.filter(org=org, network_id=network_id).select_related("controller").first()


@require_org
def network_detail(request, network_id):
    org = request.user.org
    net = _org_network(org, network_id)
    if net is None:
        return error("not_found", 404)
    if request.method == "GET":
        return ok({"network": _network(net, with_commands=True)})
    if not can_manage(request.user):
        return error("admin_required", 403)
    if request.method == "PUT":
        data = body(request)
        if "name" in data:
            net.name = (data.get("name") or "").strip()
        if "description" in data:
            net.description = (data.get("description") or "").strip()
        if not net.name:
            return error("invalid_input", 400)
        net.full_clean()
        net.save()
        return ok({"network": _network(net, with_commands=True)})
    if request.method == "DELETE":
        # Match controller delete to the DB row; missing member/network tolerated.
        try:
            _client(net.controller).delete_network(net.network_id)
        except ControllerError as exc:
            return error("controller_error", 502, detail=str(exc))
        net.delete()
        return ok({"ok": True})
    return error("method_not_allowed", 405)


@require_org
def summary(request):
    if request.method != "GET":
        return error("method_not_allowed", 405)
    org = request.user.org
    devices = Device.objects.filter(network__org=org)
    return ok({
        "members": org.users.count(),
        "networks": org.networks.count(),
        "devices": devices.count(),
        "online": devices.filter(online=True).count(),
        "offline": devices.filter(online=False).count(),
        "pending": devices.filter(authorized=False).count(),
    })
