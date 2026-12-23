import json

from django.http import JsonResponse


def body(request):
    """Parse a JSON request body (empty → {}); malformed JSON → {}."""
    if not request.body:
        return {}
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def error(reason, status=403, **extra):
    payload = {"error": reason}
    payload.update(extra)
    return JsonResponse(payload, status=status)


def ok(data=None, status=200):
    return JsonResponse(data or {}, status=status)


def require_login(view):
    from functools import wraps

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error("authentication_required", 401)
        return view(request, *args, **kwargs)

    return wrapper


def require_superuser(view):
    from functools import wraps

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error("authentication_required", 401)
        if not request.user.is_superuser:
            return error("superuser_required", 403)
        return view(request, *args, **kwargs)

    return wrapper


def require_org(view):
    """Login + org membership: orgless users (social signup pending, superuser) get 403."""
    from functools import wraps

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error("authentication_required", 401)
        if not request.user.org_id:
            return error("org_required", 403)
        return view(request, *args, **kwargs)

    return wrapper


def methods(*allowed):
    def deco(view):
        from functools import wraps

        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in allowed:
                return error("method_not_allowed", 405)
            return view(request, *args, **kwargs)

        return wrapper

    return deco
