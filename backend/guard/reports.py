"""Builds the downloadable PDF report. Runs entirely in memory: nothing is written to disk."""
import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#182161")
GREY = colors.HexColor("#515051")
LIGHT = colors.HexColor("#eef0f7")
LINE = colors.HexColor("#c9cde0")
VERDICT_COLORS = {"safe": "#1a7f37", "suspicious": "#9a6700", "phishing": "#cf222e"}
SEV_COLORS = {"high": "#cf222e", "medium": "#9a6700", "low": "#1a7f37"}
SOURCE_LABEL = {"rules": "Rule-based checks", "llm": "AI analysis", "ml": "ML model"}

BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=14, textColor=colors.HexColor("#222222"), wordWrap="CJK")
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8.5, leading=11, textColor=GREY)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.8, leading=11.5)
HEAD = ParagraphStyle("head", parent=BODY, fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=GREY)
H1 = ParagraphStyle("h1", parent=BODY, fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=NAVY)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=NAVY, spaceBefore=14, spaceAfter=6, keepWithNext=1)


def _t(value, limit=None) -> str:
    """Make any text safe for the PDF: Latin-1 only (the built-in font) and escaped for markup."""
    s = "" if value is None else str(value)
    if limit and len(s) > limit:
        s = s[: limit - 1] + "…"
    s = s.encode("cp1252", "replace").decode("cp1252")
    return escape(s)


def _bytes(n) -> str:
    if n is None:
        return "-"
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1024 / 1024:.1f} MB"


def _table(rows, widths, header=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), LIGHT))
    t.setStyle(TableStyle(style))
    return t


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)
    canvas.drawString(20 * mm, 10 * mm, "TachGuard AI. Automated risk assessment: verify before you click, open or reply.")
    canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(data: dict) -> bytes:
    details = data.get("details") or {}
    verdict = data.get("verdict") or "unknown"
    risk = data.get("risk_score", 0)
    vcolor = VERDICT_COLORS.get(verdict, "#515051")
    width = A4[0] - 40 * mm

    try:
        scanned = datetime.fromisoformat(data["scanned_at"]).strftime("%d %b %Y, %H:%M UTC")
    except Exception:
        scanned = "-"

    story = [
        Paragraph("TachGuard scan report", H1),
        Spacer(1, 2),
        Paragraph(f"Generated {datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M')} UTC", SMALL),
        Spacer(1, 10),
    ]

    # ── Summary ──
    big = lambda txt, color: Paragraph(f'<font size="17" color="{color}"><b>{txt}</b></font>', BODY)
    summary = Table(
        [
            [Paragraph("Risk score", HEAD), Paragraph("Verdict", HEAD), Paragraph("Confidence", HEAD), Paragraph("Findings", HEAD)],
            [big(f"{_t(risk)}/100", vcolor), big(_t(verdict.capitalize()), vcolor), big(f"{_t(data.get('confidence', '?'))}%", "#222222"), big(str(len(data.get("signals") or [])), "#222222")],
        ],
        colWidths=[width * 0.27, width * 0.31, width * 0.21, width * 0.21],
    )
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LINEAFTER", (0, 0), (-2, -1), 0.5, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story += [summary, Spacer(1, 10)]

    story.append(_table([
        [Paragraph("Type", HEAD), Paragraph(_t((data.get("scan_type") or "").upper()), CELL)],
        [Paragraph("Scanned", HEAD), Paragraph(_t(data.get("input_ref")), CELL)],
        [Paragraph("Scanned on", HEAD), Paragraph(_t(scanned), CELL)],
        [Paragraph("Scan ID", HEAD), Paragraph(_t(data.get("scan_id")), CELL)],
    ], [28 * mm, width - 28 * mm], header=False))

    # ── Why ──
    if data.get("explanation"):
        story += [Paragraph("Why this verdict", H2), Paragraph(_t(data["explanation"]), BODY)]

    # ── Score breakdown ──
    breakdown = data.get("breakdown") or []
    parts = [b for b in breakdown if b.get("source") != "safety_floor"]
    floor = next((b for b in breakdown if b.get("source") == "safety_floor"), None)
    if parts:
        rows = [[Paragraph("Check", HEAD), Paragraph("Weight", HEAD), Paragraph("Score", HEAD)]]
        for p in parts:
            rows.append([Paragraph(_t(SOURCE_LABEL.get(p["source"], p["source"])), CELL), Paragraph(f"{_t(p.get('weight'))}%", CELL), Paragraph(_t(p.get("score")), CELL)])
        story += [Paragraph("How the score was built", H2), _table(rows, [width - 50 * mm, 25 * mm, 25 * mm])]
        note = "The final score is the weighted average of the checks."
        if floor:
            note += f" A critical red flag set a minimum score of {floor.get('score')}, which was applied."
        story += [Spacer(1, 4), Paragraph(_t(note), SMALL)]

    # ── Findings ──
    signals = sorted(data.get("signals") or [], key=lambda s: {"high": 0, "medium": 1, "low": 2}.get(s.get("severity"), 3))
    story.append(Paragraph("What we found", H2))
    if signals:
        has_source = any(s.get("source") for s in signals)
        head = [Paragraph("Severity", HEAD), Paragraph("Finding", HEAD)] + ([Paragraph("Source", HEAD)] if has_source else [])
        rows = [head]
        for s in signals:
            sev = s.get("severity", "low")
            row = [
                Paragraph(f'<font color="{SEV_COLORS.get(sev, "#515051")}"><b>{_t(sev.capitalize())}</b></font>', CELL),
                Paragraph(_t(s.get("label")), CELL),
            ]
            if has_source:
                row.append(Paragraph({"rules": "Rules", "ai": "AI"}.get(s.get("source"), "-"), CELL))
            rows.append(row)
        widths = [22 * mm, width - (22 + (18 if has_source else 0)) * mm] + ([18 * mm] if has_source else [])
        story.append(_table(rows, widths))
    else:
        story.append(Paragraph("No warning signs were detected.", BODY))

    # ── Type-specific details ──
    file = details.get("file")
    if file:
        story += [Paragraph("File details", H2), _table([
            [Paragraph("Name", HEAD), Paragraph(_t(file.get("name")), CELL)],
            [Paragraph("Real type", HEAD), Paragraph(_t(file.get("kind_label")), CELL)],
            [Paragraph("Size", HEAD), Paragraph(_t(_bytes(file.get("size"))), CELL)],
            [Paragraph("SHA-256", HEAD), Paragraph(_t(file.get("sha256")), CELL)],
        ], [28 * mm, width - 28 * mm], header=False)]

    email = details.get("email")
    if email:
        auth = email.get("auth") or {}
        story += [Paragraph("Email details", H2), _table([
            [Paragraph("From", HEAD), Paragraph(_t(email.get("from")), CELL)],
            [Paragraph("Reply-To", HEAD), Paragraph(_t(email.get("reply_to") or "-"), CELL)],
            [Paragraph("Subject", HEAD), Paragraph(_t(email.get("subject")), CELL)],
            [Paragraph("Authentication", HEAD), Paragraph(_t(f"SPF {auth.get('spf') or 'none'}, DKIM {auth.get('dkim') or 'none'}, DMARC {auth.get('dmarc') or 'none'}"), CELL)],
        ], [28 * mm, width - 28 * mm], header=False)]
        atts = email.get("attachments") or []
        if atts:
            rows = [[Paragraph(h, HEAD) for h in ("File", "Real type", "Size", "Score")]]
            for a in atts:
                rows.append([Paragraph(_t(a.get("name")), CELL), Paragraph(_t(a.get("kind")), CELL), Paragraph(_t(_bytes(a.get("size"))), CELL), Paragraph(_t(a.get("score")), CELL)])
            story += [Paragraph(f"Attachments ({len(atts)})", H2), _table(rows, [width - 90 * mm, 40 * mm, 25 * mm, 25 * mm])]

    children = details.get("children") or []
    if children:
        rows = [[Paragraph(h, HEAD) for h in ("File", "Real type", "Top finding", "Score")]]
        for c in children[:60]:
            top = (c.get("top") or ["-"])[0]
            rows.append([Paragraph(_t(c.get("name")), CELL), Paragraph(_t(c.get("kind")), CELL), Paragraph(_t(top, 90), CELL), Paragraph(_t(c.get("score")), CELL)])
        story += [Paragraph(f"Inside this archive ({len(children)} files)", H2), _table(rows, [50 * mm, 32 * mm, width - 107 * mm, 25 * mm])]

    links = sorted(details.get("links") or [], key=lambda l: -l.get("score", 0))[:15]
    if links:
        rows = [[Paragraph("Link", HEAD), Paragraph("Score", HEAD)]]
        for l in links:
            rows.append([Paragraph(_t(l.get("url"), 160), CELL), Paragraph(_t(l.get("score")), CELL)])
        story += [Paragraph(f"Links found ({len(links)})", H2), _table(rows, [width - 25 * mm, 25 * mm])]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                            title="TachGuard scan report", author="TachGuard AI")
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()