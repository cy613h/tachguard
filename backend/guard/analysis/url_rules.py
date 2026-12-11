import ipaddress
from urllib.parse import urlparse

SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly", "cutt.ly", "rebrand.ly"}
RISKY_TLDS = {"zip", "mov", "xyz", "top", "tk", "ml", "ga", "cf", "gq", "click", "work", "support", "country", "kim"}
BRANDS = ["paypal", "microsoft", "google", "apple", "amazon", "netflix", "facebook", "instagram",
          "mpesa", "safaricom", "equity", "kcb", "dhl", "fedex", "linkedin", "whatsapp"]
KEYWORDS = ["login", "verify", "secure", "account", "update", "confirm", "password",
            "signin", "banking", "wallet", "invoice"]

# The real domains of the brands above. Links to these are not treated as impersonation.
OFFICIAL_DOMAINS = {
    "google.com", "googleapis.com", "gstatic.com", "googleusercontent.com", "gmail.com", "youtube.com",
    "microsoft.com", "microsoftonline.com", "office.com", "live.com", "outlook.com", "sharepoint.com",
    "apple.com", "icloud.com", "amazon.com", "amazonaws.com", "paypal.com", "netflix.com",
    "facebook.com", "fbcdn.net", "instagram.com", "linkedin.com", "licdn.com", "whatsapp.com",
    "dhl.com", "fedex.com", "github.com", "safaricom.co.ke", "kcbgroup.com", "equitybank.co.ke",
}

POINTS = {"high": 30, "medium": 15, "low": 7}


def registered_domain(host: str) -> str:
    """'mail.google.com' -> 'google.com', 'www.safaricom.co.ke' -> 'safaricom.co.ke'."""
    labels = (host or "").lower().strip(".").split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in {"co", "com", "org", "ac", "go", "ne", "or"}:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def analyze_url(raw: str) -> dict:
    """Static checks only. Never fetches the URL, so there is no SSRF risk."""
    url = raw.strip()
    if "://" not in url:
        url = "http://" + url

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    signals = []

    def add(severity, label):
        signals.append({"severity": severity, "label": label})

    official = registered_domain(host) in OFFICIAL_DOMAINS

    # IP address instead of a domain name
    try:
        ipaddress.ip_address(host)
        add("high", "Uses a raw IP address instead of a domain name")
    except ValueError:
        pass

    if "@" in parsed.netloc:
        add("high", "Contains '@' in the address, which can hide the real destination")

    if "xn--" in host:
        add("high", "Punycode domain, which can imitate look-alike characters")

    labels = host.split(".")
    tld = labels[-1] if labels else ""
    main_label = labels[-2] if len(labels) >= 2 else host

    if not official:
        for brand in BRANDS:
            if brand in host and main_label != brand:
                add("high", f"Possible '{brand}' impersonation: brand name appears in a different domain")
                break

    if host in SHORTENERS:
        add("medium", "URL shortener hides the final destination")

    if tld in RISKY_TLDS:
        add("medium", f"Domain ends in '.{tld}', which is commonly abused")

    if len(labels) >= 5:
        add("medium", "Unusually many subdomains")

    if len(url) > 75 and not official:
        add("medium", "Very long URL")

    hits = [k for k in KEYWORDS if k in url.lower()]
    if len(hits) >= 2 and not official:
        add("medium", "Credential-related words in the URL: " + ", ".join(hits[:4]))

    if parsed.scheme != "https":
        add("low", "Not using HTTPS")

    if host.count("-") >= 3:
        add("low", "Many hyphens in the domain name")

    if parsed.port and parsed.port not in (80, 443):
        add("low", f"Non-standard port {parsed.port}")

    score = min(100, sum(POINTS[s["severity"]] for s in signals))
    return {"score": score, "signals": signals, "host": host}