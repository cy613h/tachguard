import json

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from django.conf import settings

from .analysis.email_rules import analyze_email
from .analysis.file_rules import build_evidence, scan_bytes, summarize
from .analysis.llm import analyze_with_llm
from .analysis.scoring import FLOOR, combine, fallback_explanation
from .analysis.url_rules import analyze_url
from .analysis.ml_model import email_text_from_raw, predict_email, predict_file, predict_url
from .models import Download, Scan
from .ownership import (claim_anonymous_scans, get_anon_id, login_required_json,
                        owned_downloads, owned_scans, owner_fields)
from .reports import build_pdf

MAX_UPLOAD = settings.MAX_UPLOAD_MB * 1024 * 1024


def scan_to_dict(s: Scan, full: bool = True) -> dict:
    data = {
        "scan_id": str(s.scan_id),
        "id": str(s.scan_id),
        "scan_type": s.scan_type,
        "input_ref": s.input_ref,
        "verdict": s.verdict,
        "risk_score": s.risk_score,
        "confidence": s.confidence,
        "scanned_at": s.scanned_at.isoformat(),
    }
    if full:   # the History list doesn't need the heavy parts
        data.update(explanation=s.explanation, signals=s.signals, breakdown=s.breakdown, details=s.details)
    return data


def error(detail, status=400):
    return JsonResponse({"error": True, "detail": detail}, status=status)


def finalize(request, scan_type, input_ref, rules_score, rules_signals, llm, details=None, extra=None, ml_text=None, ml_score=None):
    """Combine rules + AI into one verdict, save it, and build the response."""
    has_critical = any(s.get("critical") for s in rules_signals)
    result = combine(
        {"rules": rules_score, "ml": (predict_url(input_ref) if scan_type == "url" else predict_email(ml_text) if scan_type == "email" and ml_text else ml_score), "llm": llm["risk_score"] if llm else None},
        floor=FLOOR if has_critical else None,
    )

    # Merge the AI's findings with the rule findings, without duplicates
    signals = [{**s, "source": "rules"} for s in rules_signals]
    seen = {s["label"].lower() for s in signals}
    for s in (llm or {}).get("signals", []):
        label = str(s.get("label", "")).strip()
        if label and label.lower() not in seen:
            sev = s.get("severity") if s.get("severity") in ("high", "medium", "low") else "low"
            signals.append({"severity": sev, "label": label, "source": "ai"})
            seen.add(label.lower())

    explanation = (llm or {}).get("explanation") or fallback_explanation(signals, result["verdict"], result["score"])

    scan = Scan.objects.create(
        scan_type=scan_type,
        input_ref=input_ref[:500],
        verdict=result["verdict"],
        risk_score=result["score"],
        confidence=result["confidence"],
        explanation=explanation,
        signals=signals,
        breakdown=result["breakdown"],
        details=details or {},
        **owner_fields(request),
    )
    data = scan_to_dict(scan)
    data.update(extra or {})
    return JsonResponse(data)


@ensure_csrf_cookie
def csrf(request):
    return JsonResponse({"ok": True})


# ── Scans ─────────────────────────────────────────────────────────────────────

@require_POST
def scan_url(request):
    try:
        url = json.loads(request.body).get("url", "").strip()
    except (json.JSONDecodeError, AttributeError):
        return error("Invalid request.")
    if not url:
        return error("No URL provided.")

    rules = analyze_url(url)
    llm = analyze_with_llm("url", {"url": url, "rule_findings": rules["signals"], "rule_score": rules["score"]})
    return finalize(request, "url", url, rules["score"], rules["signals"], llm, details={"host": rules["host"]})


@require_POST
def scan_file(request):
    upload = request.FILES.get("file")
    if not upload:
        return error("No file was uploaded.")
    if upload.size > MAX_UPLOAD:
        return error(f"File is larger than the {settings.MAX_UPLOAD_MB} MB limit.", 413)

    data = upload.read()
    result = scan_bytes(upload.name, data)

        # Every file goes through the AI. If it fails (e.g. free-tier limit), the scan still finishes without it.
    try:
        llm = analyze_with_llm("file", build_evidence(result))
    except Exception:
        llm = None

    details = {
        "file": {k: result[k] for k in ("name", "size", "kind_label", "sha256")},
        "children": [summarize(c) for c in result["children"]],
        "links": result["links"],
    }
    return finalize(request, "file", upload.name, result["score"], result["signals"], llm, details=details, ml_score=predict_file(result, data))


@require_POST
def scan_email(request):
    try:
        raw = json.loads(request.body).get("raw", "")
    except (json.JSONDecodeError, AttributeError):
        return error("Invalid request.")
    if not raw.strip():
        return error("No email text provided.")

    result = analyze_email(raw)
    llm = analyze_with_llm("email", result["evidence"])
    label = result["subject"] or "(no subject)"
    return finalize(request, "email", label, result["score"], result["signals"], llm,
                    details=result["details"], extra={"subject": label}, ml_text=email_text_from_raw(raw))


# ── History, detail, stats ────────────────────────────────────────────────────

@require_http_methods(["GET", "DELETE"])
def scan_detail(request, scan_id):
    try:
        scan = owned_scans(request).get(pk=scan_id)   # someone else's scan looks exactly like a missing one
    except Scan.DoesNotExist:
        return error("Not found.", 404)
    if request.method == "DELETE":
        scan.delete()
        return JsonResponse({"ok": True})
    return JsonResponse(scan_to_dict(scan))


@require_GET
def history(request):
    qs = owned_scans(request)
    if request.GET.get("scan_type"):
        qs = qs.filter(scan_type=request.GET["scan_type"])
    if request.GET.get("verdict"):
        qs = qs.filter(verdict=request.GET["verdict"])

    limit = min(int(request.GET.get("limit", 20)), 100)
    offset = max(int(request.GET.get("offset", 0)), 0)
    return JsonResponse({
        "count": qs.count(),
        "results": [scan_to_dict(s, full=False) for s in qs[offset:offset + limit]],
    })


@require_http_methods(["DELETE"])
def history_clear(request):
    owned_scans(request).delete()
    return JsonResponse({"ok": True})


@require_GET
def stats(request):
    scans = owned_scans(request)
    by_verdict = dict(scans.order_by().values_list("verdict").annotate(n=Count("pk")))
    by_type = dict(scans.order_by().values_list("scan_type").annotate(n=Count("pk")))
    return JsonResponse({
        "total_scans": scans.count(),
        "phishing_caught": by_verdict.get("phishing", 0),
        "suspicious": by_verdict.get("suspicious", 0),
        "safe": by_verdict.get("safe", 0),
        "by_type": by_type,
    })


# ── Downloads: export a report and keep a history of every download ────────────

def download_to_dict(d: Download) -> dict:
    return {
        "id": d.id,
        "format": d.format,
        "filename": d.filename,
        "size_bytes": d.size_bytes,
        "scan_id": str(d.scan_id) if d.scan_id else None,   # None once the scan itself was deleted
        "scan_type": d.scan_type,
        "input_ref": d.input_ref,
        "verdict": d.verdict,
        "risk_score": d.risk_score,
        "downloaded_at": d.downloaded_at.isoformat(),
    }


@require_GET
@login_required_json
def export_scan(request, scan_id):
    fmt = request.GET.get("format", "pdf").lower()
    if fmt not in ("pdf", "json"):
        return error("Format must be pdf or json.")
    try:
        scan = owned_scans(request).get(pk=scan_id)
    except Scan.DoesNotExist:
        return error("Not found.", 404)

    data = scan_to_dict(scan)
    if fmt == "pdf":
        body, content_type = build_pdf(data), "application/pdf"
    else:
        payload = {**data, "exported_at": timezone.now().isoformat()}
        body, content_type = json.dumps(payload, indent=2).encode("utf-8"), "application/json"

    filename = f"tachguard-{scan.verdict}-{str(scan.scan_id)[:8]}.{fmt}"
    Download.objects.create(
        user=request.user, user_email=request.user.email,
        scan=scan, format=fmt, filename=filename, size_bytes=len(body),
        scan_type=scan.scan_type, input_ref=scan.input_ref,
        verdict=scan.verdict, risk_score=scan.risk_score,
    )

    response = HttpResponse(body, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Content-Length"] = str(len(body))
    response["Cache-Control"] = "no-store"
    return response


@require_GET
@login_required_json
def downloads(request):
    qs = owned_downloads(request)
    if request.GET.get("format") in ("pdf", "json"):
        qs = qs.filter(format=request.GET["format"])
    try:
        limit = min(max(int(request.GET.get("limit", 20)), 1), 100)
        offset = max(int(request.GET.get("offset", 0)), 0)
    except ValueError:
        return error("limit and offset must be numbers.")
    return JsonResponse({
        "count": qs.count(),
        "results": [download_to_dict(d) for d in qs[offset:offset + limit]],
    })


@require_http_methods(["DELETE"])
@login_required_json
def download_delete(request, pk):
    hidden = owned_downloads(request).filter(pk=pk).update(hidden_by_user=True)   # hide, never delete
    if not hidden:
        return error("Not found.", 404)
    return JsonResponse({"ok": True})


@require_http_methods(["DELETE"])
@login_required_json
def downloads_clear(request):
    owned_downloads(request).update(hidden_by_user=True)   # hide, never delete
    return JsonResponse({"ok": True})


# ── Accounts: sign up, sign in, sign out ──────────────────────────────────────

# Slow down password guessing: this many failed attempts per email + IP, then a pause.
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 15 * 60


def _user_dict(user):
    return {"id": user.pk, "email": user.email}


def _read_credentials(request):
    try:
        body = json.loads(request.body)
        email = str(body.get("email", "")).strip().lower()
        password = str(body.get("password", ""))
    except (json.JSONDecodeError, AttributeError):
        return None, None
    return email, password


def _start_session(request, user):
    """Log the user in and attach any scans they made before signing in."""
    anon_id = None if request.user.is_authenticated else get_anon_id(request)
    login(request, user)
    claimed = claim_anonymous_scans(anon_id, user)
    return JsonResponse({"user": _user_dict(user), "claimed_scans": claimed})


@ensure_csrf_cookie
@require_GET
def me(request):
    """Who is signed in right now (also makes sure the browser has a CSRF cookie)."""
    return JsonResponse({"user": _user_dict(request.user) if request.user.is_authenticated else None})


@require_POST
def signup(request):
    email, password = _read_credentials(request)
    if email is None:
        return error("Invalid request.")

    try:
        validate_email(email)
    except ValidationError:
        return error("Enter a valid email address.")
    if len(email) > 150:
        return error("That email address is too long.")

    try:
        validate_password(password, user=User(username=email, email=email))
    except ValidationError as e:
        return error(" ".join(e.messages))

    if User.objects.filter(username__iexact=email).exists():
        return error("An account with this email already exists. Try signing in.", 409)
    try:
        user = User.objects.create_user(username=email, email=email, password=password)
    except IntegrityError:
        return error("An account with this email already exists. Try signing in.", 409)

    return _start_session(request, user)


@require_POST
def login_view(request):
    email, password = _read_credentials(request)
    if not email or not password:
        return error("Enter your email and password.")

    key = f"login-fail:{request.META.get('REMOTE_ADDR', '')}:{email}"
    if cache.get(key, 0) >= MAX_FAILED_LOGINS:
        return error("Too many failed attempts. Please wait a few minutes and try again.", 429)

    user = authenticate(request, username=email, password=password)
    if user is None:
        cache.set(key, cache.get(key, 0) + 1, LOCKOUT_SECONDS)
        return error("Incorrect email or password.", 401)

    cache.delete(key)
    return _start_session(request, user)


@require_POST
def logout_view(request):
    logout(request)   # clears the session, so the next visitor on this browser starts fresh
    return JsonResponse({"ok": True})
