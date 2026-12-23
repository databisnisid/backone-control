from django.urls import path

from orgs import member_views

urlpatterns = [
    path("members/", member_views.members),
    path("members/<int:user_id>/role/", member_views.member_role),
    path("members/<int:user_id>/", member_views.member_delete),
    path("members/invites/", member_views.invites),
    path("members/invites/<int:invite_id>/", member_views.invite_delete),
]
