"""Email analysis: headers, sender, body, links and attachments."""
import re
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .common import URL_RE, link_signals, score_signals, text_signals
from .file_rules import MAX_MEMBER, scan_bytes, summarize
from .url_rules import BRANDS, OFFICIAL_DOMAINS, analyze_url, registered_domain

FREEMAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "aol.com", "proton.me",
            "protonmail.com", "icloud.com", "mail.com"}
ROLE_WORDS = ["support", "security", "admin", "helpdesk", "billing", "accounts", "verification",
              "service", "bank", "payroll", "hr"]


def _domain(addr: str) -> str:
    return addr.rsplit("@", 1)[-1].lower().strip("> ") if "@" in addr else ""


def _auth_results(msg) -> dict:
    blob = " ".join(str(msg.get(h, "")) for h in ("Authentication-Results", "ARC-Authentication-Results"))
    out = {}
    for key in ("spf", "dkim", "dmarc"):
        m = re.search(rf"\b{key}\s*=\s*(\w+)", blob, re.I)
        out[key] = m.group(1).lower() if m else None
    if out["spf"] is None:
        first = str(msg.get("Received-SPF", "")).strip().split(" ")[0].lower()
        if first in {"pass", "fail", "softfail", "neutral", "none"}:
            out["spf"] = first
    return out


def _body(msg):
    """Returns (plain_text, html_soup_or_None)."""
    part = msg.get_body(preferencelist=("html", "plain"))
    if part is None:
        return "", None
    try:
        content = part.get_content()
    except Exception:
        payload = part.get_payload(decode=True) or b""
        content = payload.decode("utf-8", "replace")
    if part.get_content_type() == "text/html":
        soup = BeautifulSoup(content, "html.parser")
        return soup.get_text(" ", strip=True), soup
    return content, None


def analyze_email(raw: str) -> dict:
    msg = BytesParser(policy=policy.default).parsebytes(raw.encode("utf-8", errors="replace"))
    signals = []

    def add(sev, label, critical=False):
        s = {"severity": sev, "label": label}
        if critical:
            s["critical"] = True
        signals.append(s)

    subject = str(msg.get("Subject", "") or "").strip()
    name, addr = parseaddr(str(msg.get("From", "")))
    from_dom = _domain(addr)
    _, reply_to = parseaddr(str(msg.get("Reply-To", "")))
    reply_dom = _domain(reply_to)

    # ── Sender ──
    if not addr:
        add("low", "No sender (From) address was found in the pasted text")
    if reply_dom and from_dom and registered_domain(reply_dom) != registered_domain(from_dom):
        add("medium", f"Replies go to a different domain ({reply_dom}) than the sender ({from_dom})")

    low_name = name.lower()
    for brand in BRANDS:
        if brand in low_name and from_dom and registered_domain(from_dom) not in OFFICIAL_DOMAINS and brand not in from_dom:
            add("high", f"Display name mentions '{brand}' but the email comes from {from_dom}")
            break
    if from_dom in FREEMAIL and any(w in low_name for w in ROLE_WORDS):
        add("medium", f"Official-sounding name ('{name}') sent from a free email service ({from_dom})")
    if from_dom:
        r = analyze_url(from_dom)
        if r["score"] >= 30 and r["signals"]:
            add("high" if r["score"] >= 60 else "medium", f"Sender domain {from_dom} looks suspicious: {r['signals'][0]['label']}")

    auth = _auth_results(msg)
    failed = [k.upper() for k, v in auth.items() if v in ("fail", "softfail", "permerror", "temperror")]
    if failed:
        add("high" if len(failed) >= 2 or "DMARC" in failed else "medium",
            "Email authentication failed: " + ", ".join(failed))

    # ── Body and links ──
    body_text, soup = _body(msg)
    urls = []
    if soup is not None:
        mismatch_reported = False
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href.lower().startswith("http"):
                continue
            urls.append(href)
            shown = a.get_text(" ", strip=True)
            m = URL_RE.search(shown) or re.search(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", shown, re.I)
            if m and not mismatch_reported:
                token = m.group(0)
                shown_dom = urlparse(token if token.lower().startswith("http") else "http://" + token).hostname or ""
                real_dom = urlparse(href).hostname or ""
                if shown_dom and real_dom and registered_domain(shown_dom) != registered_domain(real_dom):
                    add("high", f"A link says '{shown_dom}' but actually goes to '{real_dom}'")
                    mismatch_reported = True
        if soup.find("input", {"type": re.compile("^password$", re.I)}):
            add("high", "The email contains a password form")
    urls += URL_RE.findall(body_text)

    signals += text_signals(subject + "\n" + body_text)
    link_sigs, _top, link_details = link_signals(urls)
    signals += link_sigs

    # ── Attachments: each one goes through the file scanner ──
    results, attachments = [], []
    for part in msg.iter_attachments():
        fname = part.get_filename() or "(unnamed)"
        try:
            blob = part.get_payload(decode=True) or b""
        except Exception:
            blob = b""
        if len(blob) > MAX_MEMBER:
            add("low", f"Attachment '{fname}' is too large to inspect")
            continue
        res = scan_bytes(fname, blob, 0)
        results.append(res)
        attachments.append(summarize(res))
        for s in [x for x in res["signals"] if x["severity"] == "high"][:4]:
            add("high", f"Attachment '{fname}': {s['label']}", bool(s.get("critical")))

    score = score_signals(signals)
    if results:
        score = max(score, max(r["score"] for r in results))

    shown_from = f"{name} <{addr}>".strip() if addr else name
    evidence = {
        "subject": subject[:200], "from": shown_from, "reply_to": reply_to or None,
        "authentication": auth, "rule_score": score, "rule_findings": signals[:25],
        "body_excerpt": body_text[:4000], "links": link_details[:15],
        "attachments": [
            {"name": r["name"], "type": r["kind_label"], "rule_score": r["score"],
             "findings": [s["label"] for s in r["signals"][:4]], "text_excerpt": r["text"][:1500]}
            for r in results[:8]
        ],
    }
    details = {
        "email": {"from": shown_from, "reply_to": reply_to or None, "subject": subject,
                  "auth": auth, "attachments": attachments},
        "links": link_details,
    }
    return {"score": score, "signals": signals, "subject": subject, "details": details, "evidence": evidence}