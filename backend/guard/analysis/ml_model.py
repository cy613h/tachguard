import re
from email import policy
from email.parser import BytesParser
from pathlib import Path

import joblib

from .url_features import extract_features

MODEL_PATH = Path(__file__).with_name("url_model.joblib")
_model = None


def predict_url(url):
    """Returns a phishing risk score from 0 to 100, or None if no model is available."""
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            return None
        _model = joblib.load(MODEL_PATH)
    try:
        return round(float(_model.predict_proba([extract_features(url)])[0][1]) * 100)
    except Exception:
        return None


EMAIL_MODEL_PATH = Path(__file__).with_name("email_text_model.joblib")
_email_model = None


def predict_email(text):
    """Returns a phishing risk score from 0 to 100 for email text, or None if unavailable."""
    global _email_model
    if _email_model is None:
        if not EMAIL_MODEL_PATH.exists():
            return None
        _email_model = joblib.load(EMAIL_MODEL_PATH)
    try:
        return round(float(_email_model.predict_proba([str(text)[:5000]])[0][1]) * 100)
    except Exception:
        return None


def email_text_from_raw(raw):
    """Subject + body of a pasted raw email, as plain text for the email model."""
    try:
        msg = BytesParser(policy=policy.default).parsebytes(str(raw).encode("utf-8", errors="replace"))
        part = msg.get_body(preferencelist=("plain", "html"))
        body = part.get_content() if part else ""
        if part is not None and part.get_content_type() == "text/html":
            body = re.sub(r"<[^>]+>", " ", body)
            text = f"{msg.get('Subject', '')} {body}".strip()
        return text if len(text) > 20 else str(raw)
    except Exception:
        return str(raw)
