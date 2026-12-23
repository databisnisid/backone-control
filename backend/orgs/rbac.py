from django.utils import timezone

from devices.models import Device


def pending_invites(org):
    return org.invites.filter(accepted_at__isnull=True, expires_at__gt=timezone.now())


def usage(org):
    members = org.users.count()
    return {
        "users": members + pending_invites(org).count(),
        "admins": org.users.filter(role__in=["owner", "admin"]).count(),
        "networks": org.networks.count(),
        "devices": Device.objects.filter(network__org=org).count(),
    }


LIMIT_MAP = {
    "users": "max_users",
    "admins": "max_admins",
    "networks": "max_networks",
    "devices": "max_devices",
}


def limit_state(org):
    """Per-resource {used, limit, reached} for the /api/me capability block."""
    used = usage(org)
    out = {}
    for key, field in LIMIT_MAP.items():
        limit = getattr(org.plan, field)
        out[key] = {"used": used[key], "limit": limit, "reached": used[key] >= limit}
    return out


def limit_denial(org, resource, amount=1):
    """Return the machine-readable denial reason or None."""
    field = LIMIT_MAP[resource]
    limit = getattr(org.plan, field)
    used = usage(org)[resource]
    if used + amount > limit:
        return f"limit_{resource}_reached"
    return None


def principal_role(user):
    return "owner" if user.is_superuser and not user.org_id else user.role


def is_owner(user):
    return user.is_superuser or user.role == "owner"


def can_manage(user):
    """Write access: admin or owner (superuser allowed only when org-scoped)."""
    if user.is_superuser:
        return True
    return user.role in ("admin", "owner")


def require_owner(user):
    return is_owner(user)


def role_denial(user, need="admin"):
    if need == "owner" and not is_owner(user):
        return "owner_required"
    if need == "admin" and not can_manage(user):
        return "admin_required"
    return None


def capabilities(user):
    """Permission block with machine-readable denial reasons for the SPA."""
    caps = {
        "is_superuser": user.is_superuser,
        "can_write": can_manage(user) if user.org_id else False,
        "can_manage_admins": bool(user.org_id and is_owner(user)),
        "can_change_plan": bool(user.org_id and is_owner(user)),
        "can_delete_org": bool(user.org_id and is_owner(user)),
        "can_manage_plans": user.is_superuser,
        "can_manage_controllers": user.is_superuser,
        "denials": {},
    }
    if not user.org_id:
        return caps
    limits = limit_state(user.org)
    caps["limits"] = limits
    if not caps["can_write"]:
        caps["denials"]["write"] = "admin_required"
    if not caps["can_change_plan"]:
        caps["denials"]["change_plan"] = "owner_required"
    if not caps["can_delete_org"]:
        caps["denials"]["delete_org"] = "owner_required"
    if not caps["can_manage_admins"]:
        caps["denials"]["manage_admins"] = "owner_required"
    for key, state in limits.items():
        if state["reached"]:
            caps["denials"][f"create_{key}"] = f"limit_{key}_reached"
    return caps
