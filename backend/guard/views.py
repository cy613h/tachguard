import json

from django.db.models import Count
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .analysis.llm import analyze_with_llm
from .analysis.scoring import combine
from .analysis.url_rules import analyze_url
from .models import Scan


def scan_to_dict(s: Scan) -> dict:
    return {
        "scan_id": str(s.scan_id),
        "id": str(s.scan_id),
        "scan_type": s.scan_type,
        "input_ref": s.input_ref,
        "verdict": s.verdict,
        "risk_score": s.risk_score,
        "confidence": s.confidence,
        "explanation": s.explanation,
        "signals": s.signals,
        "breakdown": s.breakdown,
        "scanned_at": s.scanned_at.isoformat(),
    }


@ensure_csrf_cookie
def csrf(request):
    return JsonResponse({"ok": True})


@require_POST
def scan_url(request):
    try:
        url = json.loads(request.body).get("url", "").strip()
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({"error": True, "detail": "Invalid request."}, status=400)
    if not url:
        return JsonResponse({"error": True, "detail": "No URL provided."}, status=400)

    rules = analyze_url(url)
    llm = analyze_with_llm("url", {"url": url, "rule_findings": rules["signals"], "rule_score": rules["score"]})

    result = combine({"rules": rules["score"], "ml": None, "llm": llm["risk_score"] if llm else None})

    # Merge signals from the rules and the AI, without duplicates
    signals = list(rules["signals"])
    seen = {s["label"].lower() for s in signals}
    for s in (llm or {}).get("signals", []):
        if s.get("label", "").lower() not in seen:
            signals.append({"severity": s.get("severity", "low"), "label": s["label"]})

    explanation = (llm or {}).get(
        "explanation",
        "AI explanation unavailable. This verdict is based on rule-based checks only.",
    )

    scan = Scan.objects.create(
        scan_type="url",
        input_ref=url[:500],
        verdict=result["verdict"],
        risk_score=result["score"],
        confidence=result["confidence"],
        explanation=explanation,
        signals=signals,
        breakdown=result["breakdown"],
    )
    return JsonResponse(scan_to_dict(scan))


@require_http_methods(["GET", "DELETE"])
def scan_detail(request, scan_id):
    try:
        scan = Scan.objects.get(pk=scan_id)
    except Scan.DoesNotExist:
        return JsonResponse({"error": True, "detail": "Not found."}, status=404)
    if request.method == "DELETE":
        scan.delete()
        return JsonResponse({"ok": True})
    return JsonResponse(scan_to_dict(scan))


@require_GET
def history(request):
    qs = Scan.objects.all()
    if request.GET.get("scan_type"):
        qs = qs.filter(scan_type=request.GET["scan_type"])
    if request.GET.get("verdict"):
        qs = qs.filter(verdict=request.GET["verdict"])

    limit = min(int(request.GET.get("limit", 20)), 100)
    offset = max(int(request.GET.get("offset", 0)), 0)
    return JsonResponse({
        "count": qs.count(),
        "results": [scan_to_dict(s) for s in qs[offset:offset + limit]],
    })


@require_http_methods(["DELETE"])
def history_clear(request):
    Scan.objects.all().delete()
    return JsonResponse({"ok": True})


@require_GET
def stats(request):
    by_verdict = dict(Scan.objects.values_list("verdict").annotate(n=Count("pk")))
    by_type = dict(Scan.objects.values_list("scan_type").annotate(n=Count("pk")))
    return JsonResponse({
        "total_scans": Scan.objects.count(),
        "phishing_caught": by_verdict.get("phishing", 0),
        "suspicious": by_verdict.get("suspicious", 0),
        "safe": by_verdict.get("safe", 0),
        "by_type": by_type,
    })