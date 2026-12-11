from django.contrib import admin

from .models import Download, Scan


@admin.register(Download)
class DownloadAdmin(admin.ModelAdmin):
    """The permanent download log. Read-only and undeletable, so entries can't be edited,
    forged or removed from the admin. (Users 'removing' an entry in the app only hides it.)"""
    list_display = ("downloaded_at", "user_email", "format", "filename", "verdict",
                    "risk_score", "hidden_by_user")
    list_filter = ("format", "verdict", "hidden_by_user", "downloaded_at")
    search_fields = ("user_email", "filename", "input_ref")
    date_hierarchy = "downloaded_at"
    readonly_fields = [f.name for f in Download._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Scan)
class ScanAdmin(admin.ModelAdmin):
    list_display = ("scanned_at", "scan_type", "input_ref", "verdict", "risk_score", "user")
    list_filter = ("scan_type", "verdict")
    search_fields = ("input_ref", "user__email")
    readonly_fields = [f.name for f in Scan._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
