from django.db.models import Count

from config.api import body, error, ok, require_org, require_superuser
from orgs.models import Org
from orgs.rbac import is_owner
from plans.models import Plan


def _plan(p):
    return {
        "id": p.id, "name": p.name, "display_price": p.display_price,
        "limits": {
            "users": p.max_users, "networks": p.max_networks,
            "devices": p.max_devices, "admins": p.max_admins,
        },
    }


def _apply_plan_data(plan, data):
    plan.name = (data.get("name") or plan.name or "").strip()
    plan.display_price = data.get("display_price", plan.display_price or "Free")
    limits = data.get("limits") or {}
    for key, field in (("users", "max_users"), ("networks", "max_networks"),
                       ("devices", "max_devices"), ("admins", "max_admins")):
        if key in limits:
            try:
                setattr(plan, field, int(limits[key]))
            except (TypeError, ValueError):
                return False
    if not plan.name:
        return False
    plan.full_clean()
    return True


@require_superuser
def plans(request):
    if request.method == "GET":
        return ok({"plans": [_plan(p) for p in Plan.objects.all()]})
    if request.method != "POST":
        return error("method_not_allowed", 405)
    data = body(request)
    plan = Plan()
    if not _apply_plan_data(plan, data):
        return error("invalid_input", 400)
    plan.save()
    return ok({"plan": _plan(plan)}, status=201)


def public_plans(request):
    if request.method != "GET":
        return error("method_not_allowed", 405)
    return ok({"plans": [_plan(p) for p in Plan.objects.all()]})


@require_superuser
def plan_detail(request, plan_id):
    plan = Plan.objects.filter(pk=plan_id).first()
    if plan is None:
        return error("not_found", 404)
    if request.method == "GET":
        return ok({"plan": _plan(plan)})
    if request.method == "PUT":
        data = body(request)
        if not _apply_plan_data(plan, data):
            return error("invalid_input", 400)
        plan.save()
        return ok({"plan": _plan(plan)})
    if request.method == "DELETE":
        if plan.orgs.exists():
            return error("plan_in_use", 409)
        plan.delete()
        return ok({"ok": True})
    return error("method_not_allowed", 405)


@require_org
def org_plan(request):
    """Owner self-serve plan change: downgrade or equal only (no payment)."""
    if request.method != "POST":
        return error("method_not_allowed", 405)
    if not is_owner(request.user):
        return error("owner_required", 403)
    org = request.user.org
    plan = Plan.objects.filter(pk=body(request).get("plan_id")).first()
    if plan is None:
        return error("plan_not_found", 404)
    current = org.plan
    if any(getattr(plan, f) > getattr(current, f) for f in
           ("max_users", "max_networks", "max_devices", "max_admins")):
        return error("plan_upgrade_not_self_serve", 403)
    org.plan = plan
    org.save(update_fields=["plan"])
    return ok({"plan": _plan(plan)})


@require_superuser
def admin_orgs(request):
    if request.method != "GET":
        return error("method_not_allowed", 405)
    orgs = Org.objects.select_related("plan").annotate(user_count=Count("users"))
    return ok({"organizations": [{
        "id": o.id, "name": o.name, "plan": _plan(o.plan), "users": o.user_count,
    } for o in orgs.order_by("id")]})


@require_superuser
def admin_org_plan(request, org_id):
    if request.method != "POST":
        return error("method_not_allowed", 405)
    org = Org.objects.filter(pk=org_id).first()
    plan = Plan.objects.filter(pk=body(request).get("plan_id")).first()
    if org is None or plan is None:
        return error("not_found", 404)
    org.plan = plan
    org.save(update_fields=["plan"])
    return ok({"organization": {"id": org.id, "plan": _plan(plan)}})
