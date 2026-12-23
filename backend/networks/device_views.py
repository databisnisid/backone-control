from django.utils import timezone

from config.api import error, ok, require_org
from controllers.client import ControllerError, ZTClient
from devices.models import Device
from networks.models import Network
from orgs.rbac import can_manage, limit_denial


def _device(d):
    return {
        "id": d.id, "member_id": d.member_id, "name": d.name,
        "authorized": d.authorized, "online": d.online,
        "last_seen": d.last_seen.isoformat() if d.last_seen else None,
        "version": d.version,
    }


def _fetch_online(client, member_id):
    """Returns True/False, or None when the controller read failed (V11)."""
    try:
        return client.member_online(member_id)
    except ControllerError:
        return None


def sync_members(client, net):
    """Pull controller members into Device rows; keep prior presence on failure."""
    members = client.list_members(net.network_id)
    out = []
    for member_id, m in members.items():
        d, _ = Device.objects.get_or_create(network=net, member_id=member_id)
        changed = []
        if m.get("name") != d.name:
            d.name = m.get("name") or ""
            changed.append("name")
        if bool(m.get("authorized")) != d.authorized:
            d.authorized = bool(m.get("authorized"))
            changed.append("authorized")
        version = f"{m.get('vMajor', '')}.{m.get('vMinor', '')}".strip(".")
        if version and version != d.version:
            d.version = version
            changed.append("version")
        ts = m.get("lastAuthorizedTime")
        if ts:
            d.last_authorized_at = timezone.datetime.fromtimestamp(
                ts / 1000 if ts > 1e12 else ts, tz=timezone.get_current_timezone()
            )
            changed.append("last_authorized_at")
        if changed:
            d.save(update_fields=changed)
        online = _fetch_online(client, member_id)
        if online is not None:
            d.mark_seen(online)
        out.append(d)
    return out


def _net_or_404(org, network_id):
    return Network.objects.filter(org=org, network_id=network_id).select_related("controller").first()


@require_org
def devices(request, network_id):
    net = _net_or_404(request.user.org, network_id)
    if net is None:
        return error("not_found", 404)
    if request.method != "GET":
        return error("method_not_allowed", 405)
    client = ZTClient(net.controller.uri, net.controller.token)
    try:
        sync_members(client, net)
    except ControllerError as exc:
        return error("controller_error", 502, detail=str(exc))
    qs = Device.objects.filter(network=net).order_by("id")
    return ok({"devices": [_device(d) for d in qs]})


@require_org
def authorize(request, network_id, member_id):
    net = _net_or_404(request.user.org, network_id)
    if net is None:
        return error("not_found", 404)
    if not can_manage(request.user):
        return error("admin_required", 403)
    if request.method != "POST":
        return error("method_not_allowed", 405)
    d = Device.objects.filter(network=net, member_id=member_id).first()
    if d is None:
        return error("not_found", 404)
    if not d.authorized:
        denial = limit_denial(request.user.org, "devices")
        if denial:
            return error(denial, 403)
    try:
        ZTClient(net.controller.uri, net.controller.token).set_member(
            net.network_id, member_id, {"authorized": True}
        )
    except ControllerError as exc:
        return error("controller_error", 502, detail=str(exc))
    d.authorized = True
    d.save(update_fields=["authorized"])
    return ok({"device": _device(d)})


@require_org
def revoke(request, network_id, member_id):
    net = _net_or_404(request.user.org, network_id)
    if net is None:
        return error("not_found", 404)
    if not can_manage(request.user):
        return error("admin_required", 403)
    if request.method != "POST":
        return error("method_not_allowed", 405)
    d = Device.objects.filter(network=net, member_id=member_id).first()
    if d is None:
        return error("not_found", 404)
    try:
        ZTClient(net.controller.uri, net.controller.token).set_member(
            net.network_id, member_id, {"authorized": False}
        )
    except ControllerError as exc:
        return error("controller_error", 502, detail=str(exc))
    d.authorized = False
    d.save(update_fields=["authorized"])
    return ok({"device": _device(d)})


@require_org
def device_delete(request, network_id, member_id):
    net = _net_or_404(request.user.org, network_id)
    if net is None:
        return error("not_found", 404)
    if not can_manage(request.user):
        return error("admin_required", 403)
    if request.method != "DELETE":
        return error("method_not_allowed", 405)
    d = Device.objects.filter(network=net, member_id=member_id).first()
    if d is None:
        return error("not_found", 404)
    try:
        ZTClient(net.controller.uri, net.controller.token).delete_member(net.network_id, member_id)
    except ControllerError as exc:
        return error("controller_error", 502, detail=str(exc))
    d.delete()
    return ok({"ok": True})
