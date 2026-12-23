from django.db import models


class Plan(models.Model):
    name = models.CharField(max_length=80, unique=True)
    display_price = models.CharField(max_length=40, default="Free")
    max_users = models.PositiveIntegerField(default=1)
    max_networks = models.PositiveIntegerField(default=1)
    max_devices = models.PositiveIntegerField(default=1)
    max_admins = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name
