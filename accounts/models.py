from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    We extend Django's built-in user instead of writing auth from scratch —
    this gives us battle-tested password hashing, login, and password reset
    for free. We only add what's specific to Flori Home Circle: a role.
    """

    class Role(models.TextChoices):
        CLIENT = "CLIENT", "Client"
        PROVIDER = "PROVIDER", "Provider"

    role = models.CharField(max_length=20, choices=Role.choices)
    phone = models.CharField(max_length=30, blank=True)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"
