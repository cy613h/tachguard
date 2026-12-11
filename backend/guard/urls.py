from django.urls import path
from . import views

urlpatterns = [
    path("csrf/", views.csrf),
    path("auth/me/", views.me),
    path("auth/signup/", views.signup),
    path("auth/login/", views.login_view),
    path("auth/logout/", views.logout_view),
    path("scan/url/", views.scan_url),
    path("scan/file/", views.scan_file),
    path("scan/email/", views.scan_email),
    path("scan/<uuid:scan_id>/", views.scan_detail),
    path("scan/<uuid:scan_id>/export/", views.export_scan),
    path("history/", views.history),
    path("history/clear/", views.history_clear),
    path("downloads/", views.downloads),
    path("downloads/clear/", views.downloads_clear),
    path("downloads/<int:pk>/", views.download_delete),
    path("stats/", views.stats),
]