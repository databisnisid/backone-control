import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models
from django.utils import timezone


class UserManager(DjangoUserManager):
    """createsuperuser passes USERNAME_FIELD (email); username mirrors email."""

    def create_superuser(self, email=None, password=None, **extra_fields):
        username = extra_fields.pop("username", None) or email
        return super().create_superuser(username, email, password, **extra_fields)


class Org(models.Model):
    name = models.CharField(max_length=120)
    plan = models.ForeignKey("plans.Plan", on_delete=models.PROTECT, related_name="orgs")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class User(AbstractUser):
    ROLE_MEMBER = "member"
    ROLE_ADMIN = "admin"
    ROLE_OWNER = "owner"
    ROLE_CHOICES = [
        (ROLE_MEMBER, "Member"),
        (ROLE_ADMIN, "Admin"),
        (ROLE_OWNER, "Owner"),
    ]

    username = models.CharField(max_length=254, unique=True, blank=True, null=True)
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=150, blank=True)
    org = models.ForeignKey(Org, null=True, blank=True, on_delete=models.SET_NULL, related_name="users")
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, default=ROLE_MEMBER)
    email_verified = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = self.email
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email


class EmailVerification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="verifications")
    token = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def issue(cls, user):
        return cls.objects.create(
            user=user,
            token=secrets.token_urlsafe(32),
            expires_at=timezone.now() + timedelta(hours=48),
        )


class Invite(models.Model):
    org = models.ForeignKey(Org, on_delete=models.CASCADE, related_name="invites")
    email = models.EmailField()
    role = models.CharField(max_length=16, choices=User.ROLE_CHOICES)
    token = models.CharField(max_length=64, unique=True)
    invited_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="invites_sent")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]

    def is_pending(self):
        return self.accepted_at is None and self.expires_at > timezone.now()

    @classmethod
    def issue(cls, org, email, role, invited_by):
        return cls.objects.create(
            org=org,
            email=email.lower(),
            role=role,
            token=secrets.token_urlsafe(32),
            invited_by=invited_by,
            expires_at=timezone.now() + timedelta(days=7),
        )
