from django.urls import path

from controllers import views

urlpatterns = [
    path("controllers/", views.controllers),
    path("controllers/<int:controller_id>/", views.controller_detail),
]
