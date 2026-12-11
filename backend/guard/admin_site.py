"""The TachGuard admin site: needs a second sign-in step (2FA) and shows a dashboard."""
from datetime import timedelta

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import redirect
from django.utils import timezone
from django_otp import user_has_device
from two_factor.admin import AdminSiteOTPRequiredMixin
from two_factor.utils import default_device

from .models import Download, Scan

CHART_DAYS = 14


def _pct(part, whole):
    return round(part * 100 / whole, 1) if whole else 0


def _security_status(user):
    """Which second step protects this admin account (shown on the dashboard)."""
    device = default_device(user)
    if device is None:
        return {"enabled": False, "label": ""}
    label = {"TOTPDevice": "Authenticator app", "PhoneDevice": "Text message"}.get(
        type(device).__name__, "Enabled"
    )
    return {"enabled": True, "label": label}


def dashboard_data(user):
    """Everything the admin home page shows, computed from the database."""
    now = timezone.now()
    today = timezone.localdate()
    days = [today - timedelta(days=i) for i in range(CHART_DAYS - 1, -1, -1)]

    scans = Scan.objects.order_by()
    by_verdict = dict(scans.values_list("verdict").annotate(n=Count("pk")))
    total = sum(by_verdict.values())
    per_day = {
        row["day"]: row["n"]
        for row in scans.filter(scanned_at__date__gte=days[0])
        .annotate(day=TruncDate("scanned_at"))
        .values("day")
        .annotate(n=Count("pk"))
    }
    counts = [per_day.get(d, 0) for d in days]
    peak = max(counts) or 1

    return {
        "total": total,
        "scans_today": per_day.get(today, 0),
        "scans_14d": sum(counts),
        "phishing": by_verdict.get("phishing", 0),
        "phishing_pct": _pct(by_verdict.get("phishing", 0), total),
        "verdicts": [
            {"key": key, "label": label, "n": by_verdict.get(key, 0), "pct": _pct(by_verdict.get(key, 0), total)}
            for key, label in (("phishing", "Phishing"), ("suspicious", "Suspicious"), ("safe", "Safe"))
        ],
        "chart": [
            {
                "n": n,
                "h": round(n * 100 / peak, 1),
                "label": d.day,
                "full": f"{d:%b} {d.day}",
                "is_today": d == today,
            }
            for d, n in zip(days, counts)
        ],
        "downloads_total": Download.objects.count(),
        "downloads_7d": Download.objects.filter(downloaded_at__gte=now - timedelta(days=7)).count(),
        "accounts": get_user_model().objects.count(),
        "recent_downloads": Download.objects.order_by("-downloaded_at")[:8],
        "recent_threats": scans.filter(verdict="phishing").order_by("-scanned_at")[:5],
        "security": _security_status(user),
    }


class TachGuardAdminSite(AdminSiteOTPRequiredMixin, admin.AdminSite):
    site_header = "TachGuard Admin"
    site_title = "TachGuard Admin"
    index_title = "Overview"
    site_url = None            # the website is a separate app, so no "View site" link

    def login(self, request, extra_context=None):
        # Signed in with a password but no second step set up yet: send them to set one up.
        # (Staff without a verified second step can never open the admin itself.)
        user = request.user
        if user.is_authenticated and user.is_staff and not user_has_device(user):
            return redirect("two_factor:setup")
        return super().login(request, extra_context)

    def index(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), "dash": dashboard_data(request.user)}
        return super().index(request, extra_context)
