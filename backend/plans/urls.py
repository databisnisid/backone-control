from django.urls import path

from plans import views

urlpatterns = [
    path("plans/", views.public_plans),
    path("admin/plans/", views.plans),
    path("admin/plans/<int:plan_id>/", views.plan_detail),
    path("organizations/plan/", views.org_plan),
    path("admin/organizations/", views.admin_orgs),
    path("admin/organizations/<int:org_id>/plan/", views.admin_org_plan),
]
