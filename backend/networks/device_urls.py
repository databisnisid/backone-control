from django.urls import path

from networks import device_views

urlpatterns = [
    path("networks/<str:network_id>/devices/", device_views.devices),
    path("networks/<str:network_id>/devices/<str:member_id>/authorize/", device_views.authorize),
    path("networks/<str:network_id>/devices/<str:member_id>/revoke/", device_views.revoke),
    path("networks/<str:network_id>/devices/<str:member_id>/", device_views.device_delete),
]
