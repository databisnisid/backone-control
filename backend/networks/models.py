from django.db import models


class Network(models.Model):
    org = models.ForeignKey("orgs.Org", on_delete=models.CASCADE, related_name="networks")
    controller = models.ForeignKey("controllers.Controller", on_delete=models.PROTECT, related_name="networks")
    network_id = models.CharField(max_length=24, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.network_id})"
