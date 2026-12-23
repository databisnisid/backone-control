from config.api import body, error, ok, require_superuser
from controllers.models import Controller


def _controller(c):
    """Controller serializer: token is write-only (V5, V15)."""
    return {
        "id": c.id, "name": c.name, "uri": c.uri,
        "has_token": bool(c.token), "created_at": c.created_at.isoformat(),
    }


@require_superuser
def controllers(request):
    if request.method == "GET":
        from networks.models import Network
        out = []
        for c in Controller.objects.all():
            item = _controller(c)
            item["networks"] = Network.objects.filter(controller=c).count()
            out.append(item)
        return ok({"controllers": out})
    if request.method != "POST":
        return error("method_not_allowed", 405)
    data = body(request)
    name = (data.get("name") or "").strip()
    uri = (data.get("uri") or "").strip()
    token = data.get("token") or ""
    if not name or not uri or not token:
        return error("invalid_input", 400)
    c = Controller(name=name, uri=uri, token=token)
    c.full_clean()
    c.save()
    return ok({"controller": _controller(c)}, status=201)


@require_superuser
def controller_detail(request, controller_id):
    c = Controller.objects.filter(pk=controller_id).first()
    if c is None:
        return error("not_found", 404)
    if request.method == "GET":
        return ok({"controller": _controller(c)})
    if request.method == "PUT":
        data = body(request)
        if "name" in data:
            c.name = (data.get("name") or "").strip()
        if "uri" in data:
            c.uri = (data.get("uri") or "").strip()
        # V15: blank/missing token keeps the stored value.
        if data.get("token"):
            c.token = data["token"]
        if not c.name or not c.uri:
            return error("invalid_input", 400)
        c.full_clean()
        c.save()
        return ok({"controller": _controller(c)})
    if request.method == "DELETE":
        if c.networks.exists():
            return error("controller_in_use", 409)
        c.delete()
        return ok({"ok": True})
    return error("method_not_allowed", 405)
