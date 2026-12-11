"""Static file analysis. Files are only READ, never opened by the OS or executed."""
import hashlib
import io
import re
import tarfile
import zipfile

from .common import URL_RE, link_signals, score_signals, text_signals

MAX_TEXT = 6000                  # characters of extracted text kept per file
MAX_DEPTH = 2                    # archives inside archives
MAX_ENTRIES = 60                 # files inspected per archive
MAX_MEMBER = 50 * 1024 * 1024    # largest single file we will read
MAX_TOTAL = 500 * 1024 * 1024    # largest total an archive may expand to

DANGEROUS_EXT = {"exe", "scr", "bat", "cmd", "com", "pif", "ps1", "vbs", "vbe", "js", "jse", "wsf",
                 "wsh", "hta", "jar", "msi", "dll", "lnk", "reg", "cpl", "iso", "img", "apk", "sh"}
MACRO_EXT = {"docm", "xlsm", "pptm", "dotm", "xltm", "xlam", "ppam"}
SCRIPT_EXT = {"js", "jse", "vbs", "vbe", "ps1", "bat", "cmd", "sh", "wsf", "hta"}
DOUBLE_EXT = re.compile(r"\.(pdf|docx?|xlsx?|pptx?|jpe?g|png|gif|txt|zip)\.(exe|scr|bat|cmd|com|pif|js|vbs|lnk|hta|jar)$", re.I)

KIND_LABEL = {
    "exe": "Windows program (EXE/DLL)", "elf": "Linux program", "pdf": "PDF document",
    "ooxml": "Office document", "ole": "Legacy Office document", "zip": "ZIP archive",
    "tar": "TAR archive", "gzip": "GZIP archive", "rar": "RAR archive", "7z": "7-Zip archive",
    "png": "PNG image", "jpg": "JPEG image", "gif": "GIF image", "rtf": "RTF document",
    "html": "HTML page", "svg": "SVG image", "text": "Text file", "unknown": "Unknown binary",
}

EXPECTED = {
    "pdf": {"pdf"}, "docx": {"ooxml"}, "xlsx": {"ooxml"}, "pptx": {"ooxml"},
    "docm": {"ooxml"}, "xlsm": {"ooxml"}, "pptm": {"ooxml"},
    "doc": {"ole", "rtf", "ooxml"}, "xls": {"ole", "ooxml", "text", "html"}, "ppt": {"ole", "ooxml"},
    "zip": {"zip"}, "rar": {"rar"}, "7z": {"7z"}, "tar": {"tar"}, "gz": {"gzip"}, "tgz": {"gzip"},
    "png": {"png"}, "jpg": {"jpg"}, "jpeg": {"jpg"}, "gif": {"gif"},
    "txt": {"text"}, "csv": {"text"}, "rtf": {"rtf"},
    "html": {"html", "text"}, "htm": {"html", "text"}, "svg": {"svg", "html", "text"},
    "exe": {"exe"}, "dll": {"exe"},
}

PDF_FLAGS = [
    (rb"/Launch\b", "high", "PDF can launch other programs", True),
    (rb"/JavaScript\b|/JS\b", "medium", "PDF contains JavaScript", False),
    (rb"/EmbeddedFile\b", "medium", "PDF contains embedded files", False),
    (rb"/SubmitForm\b", "medium", "PDF form sends data to a server", False),
    (rb"/OpenAction\b|/AA\b", "low", "PDF runs an action when opened", False),
]

SCRIPT_PATTERNS = [
    (r"powershell(\.exe)?\s.*(-enc\b|-encodedcommand|-w\w*\s+hidden|-nop\b)", "Runs PowerShell with a hidden or encoded command", True),
    (r"invoke-expression|\biex\b|downloadstring|downloadfile|net\.webclient|invoke-webrequest|bitsadmin", "Downloads and runs code from the internet", True),
    (r"frombase64string|certutil\s+-decode|\batob\(", "Decodes hidden (base64) content", False),
    (r"wscript\.shell|createobject\(|activexobject|shell\.application", "Starts other programs (WScript/ActiveX)", False),
    (r"\beval\(|unescape\(|fromcharcode", "Obfuscated code", False),
]

_SEV = {"high": 0, "medium": 1, "low": 2}


def _sig(sev, label, critical=False):
    s = {"severity": sev, "label": label}
    if critical:
        s["critical"] = True
    return s


def sniff(data: bytes) -> str:
    """Work out what a file REALLY is from its first bytes, ignoring the filename."""
    head = data[:16]
    if head.startswith(b"MZ"):
        return "exe"
    if head.startswith(b"\x7fELF"):
        return "elf"
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith((b"PK\x03\x04", b"PK\x05\x06")):
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
            if "[Content_Types].xml" in names and any(n.startswith(("word/", "xl/", "ppt/")) for n in names):
                return "ooxml"
        except Exception:
            pass
        return "zip"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return "ole"
    if head.startswith(b"\x89PNG"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"GIF8"):
        return "gif"
    if head.startswith(b"Rar!"):
        return "rar"
    if head.startswith(b"7z\xbc\xaf"):
        return "7z"
    if head.startswith(b"\x1f\x8b"):
        return "gzip"
    if head.startswith(b"{\\rtf"):
        return "rtf"
    if data[257:262] == b"ustar":
        return "tar"
    sample = data[:4096]
    if b"\x00" not in sample:
        low = sample.lower()
        if b"<svg" in low:
            return "svg"
        if any(t in low for t in (b"<html", b"<script", b"<!doctype html", b"<form", b"<body")):
            return "html"
        return "text"
    return "unknown"


def _decode(data: bytes) -> str:
    return data[:2_000_000].decode("utf-8", errors="ignore")


# ── Content scanners: each returns (readable_text, urls) and adds signals ──────────

def _scan_pdf(data, add):
    # Raw keyword scan. PDFs that hide keywords inside compressed streams can slip past this,
    # which is one reason the AI and the other checks are also used.
    for pattern, sev, label, critical in PDF_FLAGS:
        if re.search(pattern, data):
            add(sev, label, critical)

    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    if doc.needs_pass:
        add("medium", "Password-protected PDF: the contents cannot be read")
        return "", []

    text, urls = [], []
    for i, page in enumerate(doc):
        if i >= 15:
            add("low", f"PDF has {len(doc)} pages; only the first 15 were read")
            break
        text.append(page.get_text())
        urls += [l["uri"] for l in page.get_links() if l.get("uri")]

    body = "\n".join(text)
    if len(body.strip()) < 20 and len(doc) > 0:
        add("low", "PDF has almost no readable text (it may be an image-only document)")
    return body, urls + URL_RE.findall(body)


def _scan_ooxml(data, add):
    zf = zipfile.ZipFile(io.BytesIO(data))
    names = zf.namelist()
    low = [n.lower() for n in names]

    if any(n.endswith("vbaproject.bin") for n in low):
        add("high", "Contains VBA macros that can run code when the document is opened")
    if any("oleobject" in n or "/embeddings/" in n for n in low):
        add("medium", "Contains embedded objects")

    urls = []
    for n in names:
        if n.endswith(".rels") and zf.getinfo(n).file_size < 500_000:
            xml = zf.read(n).decode("utf-8", "ignore")
            for tag in re.findall(r"<Relationship [^>]*>", xml):
                if 'TargetMode="External"' in tag:
                    target = re.search(r'Target="([^"]+)"', tag)
                    if target:
                        urls.append(target.group(1))
                    if "attachedTemplate" in tag:
                        add("high", "Document loads a remote template (a known phishing/malware technique)", True)

    parts = []
    if "word/document.xml" in names:
        import docx
        d = docx.Document(io.BytesIO(data))
        parts += [p.text for p in d.paragraphs]
        for table in d.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text for c in row.cells))
    elif "xl/workbook.xml" in names:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        rows = 0
        for ws in wb.worksheets[:5]:
            for row in ws.iter_rows(values_only=True):
                parts.append(" | ".join(str(c) for c in row if c is not None))
                rows += 1
                if rows >= 300:
                    break
    elif "ppt/presentation.xml" in names:
        from pptx import Presentation
        for slide in Presentation(io.BytesIO(data)).slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    parts.append(shape.text_frame.text)

    text = "\n".join(p for p in parts if p)[:20000]
    return text, urls + URL_RE.findall(text)


def _scan_ole(data, add):
    if b"_VBA_PROJECT" in data or b"V\x00B\x00A\x00" in data:
        add("high", "Contains VBA macros that can run code when the document is opened")
    strings = b" ".join(re.findall(rb"[\x20-\x7e]{8,}", data[:3_000_000])).decode("ascii", "ignore")
    return "", URL_RE.findall(strings)


def _scan_html(data, add):
    from bs4 import BeautifulSoup
    raw = _decode(data)
    soup = BeautifulSoup(raw, "html.parser")

    if soup.find("input", {"type": re.compile("^password$", re.I)}):
        add("high", "Contains a password field (a credential-harvesting pattern)")
    for form in soup.find_all("form"):
        action = (form.get("action") or "").strip()
        if action.lower().startswith("http"):
            add("medium", "Form sends what you type to an external website")
            break
    scripts = " ".join(s.get_text() for s in soup.find_all("script"))
    if re.search(r"\b(eval|atob|unescape|fromCharCode|document\.write)\b", scripts):
        add("medium", "Obfuscated or dynamic JavaScript (eval/atob/etc.)")
    if soup.find("meta", attrs={"http-equiv": re.compile("refresh", re.I)}):
        add("medium", "Redirects automatically as soon as it loads")
    if soup.find("iframe"):
        add("low", "Contains an embedded iframe")

    hrefs = [a["href"] for a in soup.find_all("a", href=True) if a["href"].lower().startswith("http")]
    return soup.get_text(" ", strip=True), hrefs + URL_RE.findall(raw)


def _scan_script(text, add):
    low = text.lower()
    for pattern, label, critical in SCRIPT_PATTERNS:
        if re.search(pattern, low):
            add("high", label, critical)


def _ocr(data, add):
    """Optional: reads text inside images if pytesseract + the tesseract program are installed."""
    try:
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(io.BytesIO(data)))[:MAX_TEXT]
    except Exception:
        add("low", "Image text was not read (OCR is not installed)")
        return ""


def _scan_archive(kind, data, depth, add):
    children, encrypted, skipped, total = [], 0, 0, 0

    def check_name(fname):
        parts = fname.replace("\\", "/").split("/")
        if fname.startswith(("/", "\\")) or ".." in parts:
            add("high", f"Path traversal in archive entry '{fname}'", True)

    def handle(fname, blob):
        nonlocal total
        total += len(blob)
        if total > MAX_TOTAL:
            add("high", "Zip bomb pattern: the archive expands to an enormous size", True)
            return False
        children.append(scan_bytes(fname, blob, depth + 1))
        return True

    if kind == "zip":
        zf = zipfile.ZipFile(io.BytesIO(data))
        infos = zf.infolist()
        if sum(i.file_size for i in infos) > MAX_TOTAL:
            add("high", "Zip bomb pattern: the archive expands to an enormous size", True)
            return children
        if len(infos) > MAX_ENTRIES:
            add("medium", f"Archive holds {len(infos)} files; only the first {MAX_ENTRIES} were inspected")
        for info in infos[:MAX_ENTRIES]:
            if info.is_dir():
                continue
            check_name(info.filename)
            if info.flag_bits & 0x1:
                encrypted += 1
                continue
            if info.compress_size and info.file_size / info.compress_size > 200 and info.file_size > 5 * 1024 * 1024:
                add("high", "Extreme compression ratio (zip bomb pattern)", True)
                skipped += 1
                continue
            if info.file_size > MAX_MEMBER:
                skipped += 1
                continue
            with zf.open(info) as fh:
                blob = fh.read(MAX_MEMBER + 1)
            if len(blob) > MAX_MEMBER:
                skipped += 1
                continue
            if not handle(info.filename, blob):
                break
    else:  # tar / tar.gz
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tf:
            for n, m in enumerate(tf):
                if n >= MAX_ENTRIES:
                    add("medium", f"Archive holds more than {MAX_ENTRIES} entries; the rest were not inspected")
                    break
                check_name(m.name)
                if m.issym() or m.islnk():
                    add("medium", f"Archive contains a link ('{m.name}')")
                    continue
                if not m.isfile():
                    continue
                if m.size > MAX_MEMBER:
                    skipped += 1
                    continue
                blob = tf.extractfile(m).read(MAX_MEMBER + 1)
                if not handle(m.name, blob):
                    break

    if encrypted:
        add("medium", f"{encrypted} password-protected file(s) inside: contents cannot be inspected (a common way to hide malware)")
    if skipped:
        add("low", f"{skipped} file(s) were too large to inspect")

    promoted = 0
    for c in children:
        for s in c["signals"]:
            if s["severity"] == "high" and promoted < 8:
                add("high", f"Inside '{c['name']}': {s['label']}", bool(s.get("critical")))
                promoted += 1
    return children


# ── Main entry point ───────────────────────────────────────────────────────────────

def scan_bytes(name: str, data: bytes, depth: int = 0) -> dict:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    kind = sniff(data)
    signals, text, urls, children = [], "", [], []

    def add(sev, label, critical=False):
        signals.append(_sig(sev, label, critical))

    # Filename tricks
    if "\u202e" in name:
        add("high", "Filename uses a hidden right-to-left character to fake its extension", True)
    if DOUBLE_EXT.search(name):
        add("high", f"Double extension ('{name}') hides that this is a program", True)

    # What the file really is vs what it claims to be
    if kind in ("exe", "elf"):
        if ext in EXPECTED and ext not in ("exe", "dll"):
            add("high", f"Disguised program: named .{ext} but it is really a {KIND_LABEL[kind]}", True)
        else:
            add("high", f"Executable program file ({KIND_LABEL[kind]})", True)
    elif ext in DANGEROUS_EXT:
        add("high", f"Risky file type (.{ext}) that can run code", True)
    elif ext in EXPECTED and kind != "unknown" and kind not in EXPECTED[ext]:
        add("medium", f"File type does not match its extension: named .{ext} but it looks like a {KIND_LABEL.get(kind, kind)}")
    if ext in MACRO_EXT:
        add("medium", f"Macro-enabled Office format (.{ext})")

    # Look inside
    try:
        if kind == "pdf":
            text, urls = _scan_pdf(data, add)
        elif kind == "ooxml":
            text, urls = _scan_ooxml(data, add)
        elif kind == "ole":
            text, urls = _scan_ole(data, add)
        elif kind in ("html", "svg"):
            text, urls = _scan_html(data, add)
        elif kind in ("text", "rtf"):
            text = _decode(data)
            urls = URL_RE.findall(text)
            if ext in SCRIPT_EXT:
                _scan_script(text, add)
        elif kind in ("zip", "tar", "gzip"):
            if depth >= MAX_DEPTH:
                add("low", "Archive nested too deep; it was not opened")
            else:
                try:
                    children = _scan_archive("zip" if kind == "zip" else "tar", data, depth, add)
                except (tarfile.TarError, zipfile.BadZipFile):
                    add("low", "Compressed file could not be opened")
        elif kind in ("png", "jpg", "gif"):
            text = _ocr(data, add)
        elif kind in ("rar", "7z"):
            add("medium", f"{KIND_LABEL[kind]}: this format cannot be opened here, so its contents were not inspected")
    except Exception as e:
        add("low", f"Part of this file could not be read ({type(e).__name__})")

    if text and kind not in ("zip", "tar", "gzip"):
        signals += text_signals(text)
    link_sigs, _top, link_details = link_signals(urls)
    signals += link_sigs

    score = score_signals(signals)
    if children:
        score = max(score, max(c["score"] for c in children))

    return {
        "name": name, "size": len(data), "kind": kind, "kind_label": KIND_LABEL.get(kind, "Unknown"),
        "sha256": hashlib.sha256(data).hexdigest(), "signals": signals, "score": score,
        "text": text[:MAX_TEXT], "links": link_details, "children": children,
    }


def summarize(r: dict) -> dict:
    """Small JSON-friendly version of a result, for the Detail page."""
    top = [s["label"] for s in sorted(r["signals"], key=lambda s: _SEV[s["severity"]])[:3]]
    return {"name": r["name"], "kind": r["kind_label"], "size": r["size"], "score": r["score"], "top": top}


def build_evidence(r: dict) -> dict:
    """What gets sent to the AI. Kept short on purpose."""
    ev = {
        "file": {"name": r["name"], "type": r["kind_label"], "size_bytes": r["size"]},
        "rule_score": r["score"],
        "rule_findings": r["signals"][:20],
        "links_found": r["links"][:12],
        "extracted_text": r["text"],
    }
    if r["children"]:
        ev["archive_contents"] = [
            {"name": c["name"], "type": c["kind_label"], "rule_score": c["score"],
             "findings": [s["label"] for s in c["signals"][:4]], "text_excerpt": c["text"][:500]}
            for c in r["children"][:25]
        ]
    return ev