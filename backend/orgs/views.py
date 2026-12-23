from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.mail import send_mail
from django.http import HttpResponse
from django.middleware.csrf import get_token
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie

from config.api import body, error, ok, require_login, require_org
from orgs.models import EmailVerification, Invite, Org, User
from orgs.rbac import can_manage, limit_denial, role_denial
from plans.models import Plan


@ensure_csrf_cookie
def login_view(request):
    """GET /login/ → HTML with csrfmiddlewaretoken; POST → session + {user}."""
    if request.method == "GET":
        html = render_to_string("login.html", {"csrf_token": get_token(request)})
        return HttpResponse(html)
    if request.method != "POST":
        return error("method_not_allowed", 405)
    data = body(request)
    email = (data.get("username") or data.get("email") or "").lower()
    password = data.get("password") or ""
    user = authenticate(request, username=email, password=password)
    if user is None:
        return error("invalid_credentials", 401)
    login(request, user)
    return ok(_user_payload(user))


def logout_view(request):
    if request.method not in ("POST", "GET"):
        return error("method_not_allowed", 405)
    logout(request)
    return ok({"ok": True})


def _user_payload(user):
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "is_superuser": user.is_superuser,
        "org_id": user.org_id,
        "email_verified": user.email_verified,
    }


def _send_verification(request, user):
    verification = EmailVerification.issue(user)
    link = f"{settings.FRONTEND_URL}/verify-email?token={verification.token}"
    if settings.EMAIL_HOST or settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
        send_mail(
            "Verify your BackOne Retail email",
            f"Verify your email: {link}",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=True,
        )


def signup(request):
    """POST /api/auth/signup/ → org + owner user, sends verification link."""
    if request.method != "POST":
        return error("method_not_allowed", 405)
    data = body(request)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    org_name = (data.get("org_name") or "").strip()
    name = (data.get("name") or "").strip()
    plan_id = data.get("plan_id")
    if not email or "@" not in email or not password or not org_name:
        return error("invalid_input", 400)
    if User.objects.filter(email__iexact=email).exists():
        return error("email_taken", 409)
    plan = Plan.objects.filter(pk=plan_id).first()
    if plan is None:
        return error("plan_required", 400)
    org = Org.objects.create(name=org_name, plan=plan)
    user = User.objects.create_user(
        username=email, email=email, password=password, name=name,
        org=org, role=User.ROLE_OWNER, email_verified=False,
    )
    _send_verification(request, user)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return ok({"user": _user_payload(user), "org": {"id": org.id, "name": org.name}})


def verify_email(request):
    if request.method != "POST":
        return error("method_not_allowed", 405)
    token = (body(request).get("token") or "").strip()
    verification = EmailVerification.objects.filter(
        token=token, used_at__isnull=True, expires_at__gt=timezone.now()
    ).select_related("user").first()
    if verification is None:
        return error("invalid_token", 400)
    verification.used_at = timezone.now()
    verification.save(update_fields=["used_at"])
    verification.user.email_verified = True
    verification.user.save(update_fields=["email_verified"])
    return ok({"ok": True})


def providers(request):
    if request.method != "GET":
        return error("method_not_allowed", 405)
    out = []
    if settings.OIDC_RP_CLIENT_ID and settings.OIDC_OP_AUTHORIZATION_ENDPOINT:
        out.append({
            "id": "oidc",
            "name": settings.OIDC_PROVIDER_NAME or "SSO",
            "login_url": "/oidc/authenticate/",
        })
    return ok({"providers": out})


@require_login
def complete_signup(request):
    """Social signup completion: orgless authenticated user picks plan + org."""
    if request.method != "POST":
        return error("method_not_allowed", 405)
    if request.user.org_id:
        return error("org_exists", 409)
    data = body(request)
    org_name = (data.get("org_name") or "").strip()
    plan = Plan.objects.filter(pk=data.get("plan_id")).first()
    if not org_name or plan is None:
        return error("invalid_input", 400)
    org = Org.objects.create(name=org_name, plan=plan)
    request.user.org = org
    request.user.role = User.ROLE_OWNER
    request.user.save(update_fields=["org", "role"])
    return ok({"org": {"id": org.id, "name": org.name}, "role": request.user.role})


@require_login
def me(request):
    """GET /api/me/ — valid for orgless users/superusers (V17)."""
    if request.method != "GET":
        return error("method_not_allowed", 405)
    from orgs.rbac import capabilities
    user = request.user
    payload = {
        "user": _user_payload(user),
        "org": None,
        "role": "owner" if user.is_superuser and not user.org_id else user.role,
        "is_superuser": user.is_superuser,
        "capabilities": capabilities(user),
    }
    if user.org_id:
        org = user.org
        payload["org"] = {"id": org.id, "name": org.name}
        payload["plan"] = {
            "id": org.plan_id, "name": org.plan.name,
            "display_price": org.plan.display_price,
            "limits": {
                "users": org.plan.max_users,
                "networks": org.plan.max_networks,
                "devices": org.plan.max_devices,
                "admins": org.plan.max_admins,
            },
        }
        payload["usage"] = capabilities(user).get("limits", {})
    return ok(payload)


def invite_preview(request, token):
    invite = Invite.objects.select_related("org").filter(token=token).first()
    if invite is None or invite.accepted_at is not None or invite.expires_at <= timezone.now():
        return error("invalid_invite", 404)
    return ok({"org_name": invite.org.name, "email": invite.email, "role": invite.role})


def invite_accept(request, token):
    """POST /api/invites/<token>/accept/ {password, name} — V8, V13."""
    if request.method != "POST":
        return error("method_not_allowed", 405)
    invite = Invite.objects.select_related("org").filter(token=token).first()
    if invite is None or invite.accepted_at is not None or invite.expires_at <= timezone.now():
        return error("invalid_invite", 404)
    data = body(request)
    password = data.get("password") or ""
    if not password:
        return error("password_required", 400)
    if User.objects.filter(email__iexact=invite.email).exists():
        return error("email_taken", 409)
    # Accepting turns this pending invite into a member: count stays unchanged.
    from orgs.rbac import usage
    if usage(invite.org)["users"] > invite.org.plan.max_users:
        return error("limit_users_reached", 403)
    if invite.role in ("admin", "owner"):
        denial = limit_denial(invite.org, "admins")
        if denial:
            return error(denial, 403)
    user = User.objects.create_user(
        username=invite.email, email=invite.email, password=password,
        name=(data.get("name") or "").strip(),
        org=invite.org, role=invite.role, email_verified=False,
    )
    invite.accepted_at = timezone.now()
    invite.save(update_fields=["accepted_at"])
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return ok({"user": _user_payload(user), "org": {"id": invite.org_id, "name": invite.org.name}})
