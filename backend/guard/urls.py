from django.urls import path
from . import views

urlpatterns = [
    path("csrf/", views.csrf),
    path("scan/url/", views.scan_url),
    path("scan/<uuid:scan_id>/", views.scan_detail),
    path("history/", views.history),
    path("history/clear/", views.history_clear),
    path("stats/", views.stats),
]