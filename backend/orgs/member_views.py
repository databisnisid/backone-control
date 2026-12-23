from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from config.api import body, error, ok, require_org
from orgs.models import Invite, User
from orgs.rbac import can_manage, is_owner, limit_denial


def _member(u):
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "email_verified": u.email_verified}


def _invite(i):
    return {"id": i.id, "email": i.email, "role": i.role, "expires_at": i.expires_at.isoformat()}


@require_org
def members(request):
    org = request.user.org
    if request.method == "GET":
        return ok({"members": [_member(u) for u in org.users.order_by("id")]})
    return error("method_not_allowed", 405)


@require_org
def member_role(request, user_id):
    org = request.user.org
    if request.method != "PUT":
        return error("method_not_allowed", 405)
    if not is_owner(request.user):
        return error("owner_required", 403)
    target = User.objects.filter(pk=user_id, org=org).first()
    if target is None:
        return error("not_found", 404)
    role = body(request).get("role")
    if role not in ("member", "admin", "owner"):
        return error("invalid_role", 400)
    if target.role == User.ROLE_OWNER and role != User.ROLE_OWNER:
        if org.users.filter(role=User.ROLE_OWNER).count() <= 1:
            return error("last_owner", 409)
    if role in (User.ROLE_ADMIN, User.ROLE_OWNER) and target.role not in (User.ROLE_ADMIN, User.ROLE_OWNER):
        denial = limit_denial(org, "admins")
        if denial:
            return error(denial, 403)
    target.role = role
    target.save(update_fields=["role"])
    return ok({"member": _member(target)})


@require_org
def member_delete(request, user_id):
    org = request.user.org
    if request.method != "DELETE":
        return error("method_not_allowed", 405)
    if not is_owner(request.user):
        return error("owner_required", 403)
    target = User.objects.filter(pk=user_id, org=org).first()
    if target is None:
        return error("not_found", 404)
    if target.role == User.ROLE_OWNER and org.users.filter(role=User.ROLE_OWNER).count() <= 1:
        return error("last_owner", 409)
    target.org = None
    target.role = User.ROLE_MEMBER
    target.save(update_fields=["org", "role"])
    return ok({"ok": True})


@require_org
def invites(request):
    org = request.user.org
    if request.method == "GET":
        if not can_manage(request.user):
            return error("admin_required", 403)
        qs = org.invites.filter(accepted_at__isnull=True, expires_at__gt=timezone.now())
        return ok({"invites": [_invite(i) for i in qs.order_by("id")]})
    if request.method != "POST":
        return error("method_not_allowed", 405)
    if not can_manage(request.user):
        return error("admin_required", 403)
    data = body(request)
    email = (data.get("email") or "").strip().lower()
    role = data.get("role") or User.ROLE_MEMBER
    if not email or "@" not in email:
        return error("invalid_email", 400)
    if role not in ("member", "admin"):
        return error("invalid_role", 400)
    if role == "admin":
        denial = limit_denial(org, "admins")
        if denial:
            return error(denial, 403)
    denial = limit_denial(org, "users")
    if denial:
        return error(denial, 403)
    invite = Invite.issue(org, email, role, request.user)
    link = f"{settings.FRONTEND_URL}/invite/{invite.token}"
    send_mail(
        f"Invite to {org.name} on BackOne Retail",
        f"Join {org.name}: {link}",
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=True,
    )
    return ok({"invite": _invite(invite)}, status=201)


@require_org
def invite_delete(request, invite_id):
    org = request.user.org
    if request.method != "DELETE":
        return error("method_not_allowed", 405)
    if not can_manage(request.user):
        return error("admin_required", 403)
    invite = Invite.objects.filter(pk=invite_id, org=org).first()
    if invite is None:
        return error("not_found", 404)
    invite.delete()
    return ok({"ok": True})
