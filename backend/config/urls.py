from django.urls import include, path

from orgs import views as org_views
from config import version_views

urlpatterns = [
    path("login/", org_views.login_view),
    path("logout/", org_views.logout_view),
    path("api/version/", version_views.version),
    path("api/me/", org_views.me),
    path("api/auth/signup/", org_views.signup),
    path("api/auth/verify-email/", org_views.verify_email),
    path("api/auth/providers/", org_views.providers),
    path("api/auth/complete-signup/", org_views.complete_signup),
    path("api/invites/<str:token>/", org_views.invite_preview),
    path("api/invites/<str:token>/accept/", org_views.invite_accept),
    path("oidc/", include("mozilla_django_oidc.urls")),
    path("api/", include("plans.urls")),
    path("api/", include("orgs.member_urls")),
    path("api/", include("controllers.urls")),
    path("api/", include("networks.urls")),
    path("api/", include("networks.device_urls")),
]
