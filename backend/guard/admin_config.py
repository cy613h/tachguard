from django.contrib.admin.apps import AdminConfig


class TachGuardAdminConfig(AdminConfig):
    """Makes Django use our admin site (2FA + dashboard) instead of the plain one."""
    default_site = 'guard.admin_site.TachGuardAdminSite'
