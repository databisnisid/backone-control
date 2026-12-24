from django.conf import settings
from django.views.decorators.cache import never_cache

from config.api import error, ok

@never_cache
def version(request):
    """Public read-only build version: GET /api/version/."""
    if request.method != "GET":
        return error("method_not_allowed", 405)
    return ok({
        "version": settings.APP_VERSION,
        "commit": settings.GIT_COMMIT,
    })
