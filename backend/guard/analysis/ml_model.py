import io
import re
import zipfile
from email import policy
from email.parser import BytesParser
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pefile
import thrember

from .url_features import extract_features

# ---------- URL ----------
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


# ---------- Email / text ----------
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


# ---------- Files ----------
EMBER_DIR = Path(__file__).resolve().parent / "ember_models"
_ember_cache = {}


def _ember_model(kind):
    if kind not in _ember_cache:
        path = EMBER_DIR / f"EMBER2024_{kind}.model"
        _ember_cache[kind] = lgb.Booster(model_file=str(path)) if path.exists() else None
    return _ember_cache[kind]


def detect_kind(data):
    """Work out which EMBER model fits these bytes, from the file's own header (not its name)."""
    if data[:2] == b"MZ":
        try:
            pe = pefile.PE(data=data, fast_load=True)
            if pe.OPTIONAL_HEADER.DATA_DIRECTORY[14].Size > 0:
                return "Dot_Net"
            if pe.FILE_HEADER.Machine == 0x8664:
                return "Win64"
        except Exception:
            pass
        return "Win32"
    if data[:4] == b"\x7fELF":
        return "ELF"
    if b"%PDF" in data[:1024]:
        return "PDF"
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "AndroidManifest.xml" in z.namelist():
                    return "APK"
        except Exception:
            pass
    return None


def predict_binary(data):
    """0-100 risk from the file's structure. None if the type has no model."""
    kind = detect_kind(data)
    if not kind:
        return None
    model = _ember_model(kind)
    if model is None:
        return None
    try:
        features = np.array(thrember.PEFeatureExtractor().feature_vector(data), dtype=np.float32)
        return round(float(model.predict([features])[0]) * 100)
    except Exception:
        return None


def predict_file_text(result):
    """Text model on the words inside the file (and inside any files in it)."""
    scores = []
    text = str(result.get("text") or "")
    if len(text.strip()) >= 10:
        s = predict_email(text)
        if s is not None:
            scores.append(s)
    for child in result.get("children") or []:
        s = predict_file_text(child)
        if s is not None:
            scores.append(s)
    return max(scores) if scores else None


def predict_generic(data):
    """Last resort for file types with no specific model: byte patterns, entropy and strings only."""
    if len(data) < 1024:
        return None
    model = _ember_model("all")
    if model is None:
        return None
    try:
        features = np.array(thrember.PEFeatureExtractor().feature_vector(data), dtype=np.float32)
        return round(float(model.predict([features])[0]) * 100)
    except Exception:
        return None

def predict_file_text(result):
    """Text model on the words inside the file (and inside any files in it)."""
    scores = []
    text = str(result.get("text") or "")
    if len(text.strip()) >= 10:
        s = predict_email(text)
        if s is not None:
            scores.append(s)
    for child in result.get("children") or []:
        s = predict_file_text(child)
        if s is not None:
            scores.append(s)
    return max(scores) if scores else None

def predict_file(result, data):
    """Highest of: what the text says, what the file structure looks like.
    None when neither applies (e.g. a plain photo with no text)."""
    scores = [s for s in (predict_file_text(result), predict_binary(data)) if s is not None]
    return max(scores) if scores else 0