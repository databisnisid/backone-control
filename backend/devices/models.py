from django.db import models
from django.utils import timezone


class Device(models.Model):
    network = models.ForeignKey("networks.Network", on_delete=models.CASCADE, related_name="devices")
    member_id = models.CharField(max_length=64)
    name = models.CharField(max_length=120, blank=True, default="")
    authorized = models.BooleanField(default=False)
    online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(null=True, blank=True)
    last_authorized_at = models.DateTimeField(null=True, blank=True)
    version = models.CharField(max_length=32, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["network", "member_id"], name="uniq_device_per_network"),
        ]

    def mark_seen(self, online):
        """Write only on observation; a failed controller read never reaches this."""
        self.online = online
        if online:
            self.last_seen = timezone.now()
        self.save(update_fields=["online", "last_seen"] if online else ["online"])
