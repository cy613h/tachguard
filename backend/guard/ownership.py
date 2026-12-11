"""Who owns what.

A visitor who is not signed in gets a random private id (`anon_id`) stored in their
session. Scans they make are tagged with it, so only that browser can see them.
Signed-in users own their scans directly. Every query for scans or downloads goes
through the helpers here, so one visitor can never see another visitor's data.
"""
import uuid
from functools import wraps

from django.http import JsonResponse

from .models import Download, Scan

ANON_KEY = "anon_id"


def get_anon_id(request):
    """The visitor's anonymous id, or None if they have not scanned anything yet."""
    return request.session.get(ANON_KEY)


def ensure_anon_id(request) -> str:
    """The visitor's anonymous id, creating one the first time."""
    anon = request.session.get(ANON_KEY)
    if not anon:
        anon = str(uuid.uuid4())
        request.session[ANON_KEY] = anon
    return anon


def owner_fields(request) -> dict:
    """Fields to set on a new Scan so it belongs to whoever is making it."""
    if request.user.is_authenticated:
        return {"user": request.user}
    return {"anon_id": ensure_anon_id(request)}


def owned_scans(request):
    """Only the scans that belong to the current visitor."""
    if request.user.is_authenticated:
        return Scan.objects.filter(user=request.user)
    anon = get_anon_id(request)
    # Never filter on anon_id=None: Django turns that into "IS NULL", which would match
    # every account-owned scan.
    return Scan.objects.filter(anon_id=anon) if anon else Scan.objects.none()


def owned_downloads(request):
    """The downloads this user can see. Entries they removed are hidden, not deleted."""
    if request.user.is_authenticated:
        return Download.objects.filter(user=request.user, hidden_by_user=False)
    return Download.objects.none()


def claim_anonymous_scans(anon_id, user) -> int:
    """Move scans made before signing in onto the account. Returns how many moved."""
    if not anon_id:
        return 0
    return Scan.objects.filter(anon_id=anon_id, user__isnull=True).update(user=user, anon_id=None)


def login_required_json(view):
    """Like @login_required, but answers with JSON the frontend can react to."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {"error": True, "auth_required": True, "detail": "Please sign in to continue."},
                status=401,
            )
        return view(request, *args, **kwargs)
    return wrapper
