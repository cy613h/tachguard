import math
import re
from urllib.parse import urlparse

SUSPICIOUS_WORDS = ["login", "verify", "secure", "account", "update", "bank",
                    "confirm", "password", "signin", "wallet", "paypal", "mpesa"]

FEATURE_NAMES = [
    "url_length", "host_length", "path_length", "host_dots", "host_hyphens",
    "at_symbols", "question_marks", "equals", "ampersands", "percent_signs",
    "digits_in_url", "digits_in_host", "ip_address_host", "punycode",
    "suspicious_words", "host_entropy",
]


def _entropy(text):
    if not text:
        return 0.0
    counts = {c: text.count(c) for c in set(text)}
    return -sum((n / len(text)) * math.log2(n / len(text)) for n in counts.values())


def extract_features(url):
    url = str(url).strip()
    try:
        parsed = urlparse(url if "://" in url else "http://" + url)
        host = parsed.hostname or ""
        path = parsed.path or ""
    except ValueError:
        host = ""
        path = ""
    lower = url.lower()
    return [
        len(url),
        len(host),
        len(path),
        host.count("."),
        host.count("-"),
        url.count("@"),
        url.count("?"),
        url.count("="),
        url.count("&"),
        url.count("%"),
        sum(c.isdigit() for c in url),
        sum(c.isdigit() for c in host),
        1 if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host) else 0,
        1 if "xn--" in host else 0,
        sum(w in lower for w in SUSPICIOUS_WORDS),
        _entropy(host),
    ]
