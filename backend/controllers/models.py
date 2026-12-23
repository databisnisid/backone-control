from django.db import models


class Controller(models.Model):
    name = models.CharField(max_length=120)
    uri = models.CharField(max_length=300)
    token = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name
