import re

from .url_rules import POINTS, analyze_url

URL_RE = re.compile(r"https?://[^\s\"'<>)\]\\]+", re.I)

URGENCY = [
    "urgent", "immediately", "within 24 hours", "within 48 hours", "account suspended",
    "account will be", "verify your account", "confirm your identity", "unusual activity",
    "unusual sign-in", "password expires", "final notice", "act now", "limited time",
    "payment overdue", "failure to comply", "your account has been",
]
CREDENTIALS = [
    "password", "passcode", "one-time", "otp", "your pin", "mpesa pin", "card number",
    "cvv", "social security", "bank details", "login details", "security code",
]


def score_signals(signals) -> int:
    return min(100, sum(POINTS[s["severity"]] for s in signals))


def text_signals(text: str) -> list:
    """Pressure and credential-request wording found in the readable text."""
    low = (text or "").lower()
    out = []
    urgency = [p for p in URGENCY if p in low]
    creds = [p for p in CREDENTIALS if p in low]
    if len(urgency) >= 2:
        out.append({"severity": "medium", "label": "Pressure/urgency wording: " + ", ".join(f"'{u}'" for u in urgency[:3])})
    elif urgency:
        out.append({"severity": "low", "label": f"Urgency wording: '{urgency[0]}'"})
    if creds:
        out.append({"severity": "medium", "label": "Asks for sensitive details: " + ", ".join(f"'{c}'" for c in creds[:3])})
    return out


def link_signals(urls, limit=15):
    """Rule-check every link. Returns (signals, highest_score, details)."""
    seen, signals, details, top = set(), [], [], 0
    for raw in urls:
        u = raw.strip().rstrip(".,;")
        if not u.lower().startswith("http") or u in seen:
            continue
        seen.add(u)
        if len(seen) > limit:
            break
        r = analyze_url(u)
        details.append({"url": u[:140], "score": r["score"]})
        top = max(top, r["score"])
        if r["score"] >= 30:
            reason = r["signals"][0]["label"] if r["signals"] else "risky pattern"
            sev = "high" if r["score"] >= 60 else "medium"
            signals.append({"severity": sev, "label": f"Suspicious link ({r['host'] or u[:40]}): {reason}"})
    return signals, top, details