from django.contrib.auth.models import User
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from .models import Download


@receiver(pre_delete, sender=User)
def blank_email_in_download_log(sender, instance, **kwargs):
    """When an account is deleted, keep its download rows (when, which scan, format)
    but erase the email, so the log no longer says who it was."""
    Download.objects.filter(user=instance).update(user_email="")
