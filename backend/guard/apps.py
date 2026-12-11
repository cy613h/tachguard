from django.apps import AppConfig


class GuardConfig(AppConfig):
    name = 'guard'

    def ready(self):
        from . import signals  # noqa: F401  (connects the account-deletion handler)
