from django.urls import path

from networks import views

urlpatterns = [
    path("networks/", views.networks),
    path("networks/<str:network_id>/", views.network_detail),
    path("summary/", views.summary),
]
