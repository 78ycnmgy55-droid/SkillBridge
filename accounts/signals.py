from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver

from .groups import assign_role_groups, ensure_role_groups
from .models import User


@receiver(post_migrate)
def provision_skillbridge_role_groups(sender, **kwargs):
    ensure_role_groups()


@receiver(post_save, sender=User)
def synchronize_user_role_groups(sender, instance, created, update_fields=None, **kwargs):
    if created or update_fields is None or "role" in update_fields:
        assign_role_groups(instance)
