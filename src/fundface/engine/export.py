"""Server-side export of a PII-scanned ``Result`` to a card PNG or report PDF.

The only input is an already-reduced, PII-free ``Result``. No CAS PDF, no
investor data, no file reads, no cache and no persistence. Pillow and reportlab
are imported lazily so the core engine keeps its small dependency set; if they
are missing, :class:`ExportUnavailable` is raised with an actionable message.

The card is a server-side rendering of the same six-stat geometry as
``web/components/PlayerCard.tsx``: a shaped metal card with a double frame,
crest, slanted nameplate and level bars, in the finish for the rating band.
It is intentionally an approximation of the CSS card, not a pixel copy: the
browser card remains the source of truth.
"""

from __future__ import annotations

import io
import json
import os
import re
from typing import Any

from .analyze import Result
from .privacy import find_pii

CARD_WIDTH = 540
CARD_HEIGHT = 820

# Mirrors the website's rating-based finishes. The key point is that the band
# comes from `overall`, not from the Result's legacy `tier` string, so the
# downloaded card matches the one on screen.
_TIER_PALETTES: dict[str, dict[str, str]] = {
    "silver": {
        "top": "#2a2f38", "mid": "#c9d1d9", "bottom": "#10141a", "hi": "#e6edf3",
        "ink": "#2b3038", "shade": "#0b0e12", "banner": "#20262e",
        "banner_ink": "#eef3f8", "accent": "#c9d1d9", "frame": "#e2e8f0",
    },
    "gold": {
        "top": "#3a2806", "mid": "#e1b950", "bottom": "#1d1303", "hi": "#e9cc74",
        "ink": "#46390c", "shade": "#150d02", "banner": "#3a2806",
        "banner_ink": "#f3d688", "accent": "#d4af37", "frame": "#f3d688",
    },
    "crimson": {
        "top": "#1F0202", "mid": "#A80A0A", "bottom": "#4A0404", "hi": "#D41111",
        "ink": "#F3D688", "shade": "#1F0202", "banner": "#4A0404",
        "banner_ink": "#F3D688", "accent": "#D41111", "frame": "#f3d688",
    },
    "emerald": {
        "top": "#02301C", "mid": "#0E7A46", "bottom": "#01170D", "hi": "#34D399",
        "ink": "#E8F7D0", "shade": "#01170D", "banner": "#02301C",
        "banner_ink": "#E8F7D0", "accent": "#34D399", "frame": "#6EE7B7",
    },
    "blue": {
        "top": "#05194D", "mid": "#0042A5", "bottom": "#05194D", "hi": "#1E78D6",
        "ink": "#F3D688", "shade": "#02103a", "banner": "#3E1466",
        "banner_ink": "#F3D688", "accent": "#1E78D6", "frame": "#C8BFE7",
        "emblem": "#D4AF37", "gem": "#6A1B9A",
    },
}


def _tier_for(overall: int) -> str:
    """Same ranges as the website: <60 silver, 60-70 gold, 70-80 crimson,
    80-90 emerald, 91+ blue."""
    if overall > 90:
        return "blue"
    if overall >= 80:
        return "emerald"
    if overall >= 70:
        return "crimson"
    if overall >= 60:
        return "gold"
    return "silver"

# Core PDF fonts are WinAnsi and cannot encode the rupee sign. Register a
# Unicode TTF when one is available; otherwise fall back to "Rs" in the PDF.
_TTF_CANDIDATES: tuple[tuple[str, str], ...] = (
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ),
)


class ExportUnavailable(RuntimeError):
    """Raised when an optional renderer dependency is not installed."""


def _require_pillow() -> tuple[Any, Any, Any, Any]:
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise ExportUnavailable(
            "PNG export needs Pillow; install the optional 'api' extra."
        ) from exc
    return Image, ImageDraw, ImageFilter, ImageFont


def _require_reportlab() -> Any:
    try:
        import reportlab
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise ExportUnavailable(
            "PDF export needs reportlab; install the optional 'api' extra."
        ) from exc
    return reportlab


def _guard(result: Result) -> None:
    """Last-resort PII check on the serialised result before rendering."""
    hits = find_pii(result.model_dump_json())
    if hits:
        raise ValueError(f"Refusing to export PII-like output: {', '.join(hits)}")


def _rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def _lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _font(size: int, bold: bool = False) -> Any:
    """Pick a system TrueType font, falling back to Pillow's bundled bitmap."""
    _, _, _, ImageFont = _require_pillow()
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _cell(value: int | None) -> str:
    return "—" if value is None else str(max(0, value)).zfill(2)


def render_card_png(result: Result) -> bytes:
    """Render the six-stat rating card as a shaped, tier-coloured 540x820 PNG."""
    _guard(result)
    Image, ImageDraw, ImageFilter, _ = _require_pillow()

    palette = {
        key: _rgb(value)
        for key, value in _TIER_PALETTES[_tier_for(result.overall)].items()
    }
    top, mid, bottom = palette["top"], palette["mid"], palette["bottom"]
    hi, ink_rgb = palette["hi"], palette["ink"]
    shade, banner, accent, frame = (
        palette["shade"], palette["banner"], palette["accent"], palette["frame"]
    )
    banner_ink = palette["banner_ink"]
    W, H = CARD_WIDTH, CARD_HEIGHT

    # Three-stop metal ramp, then angled streaks for a brushed finish.
    card = Image.new("RGBA", (W, H), (*top, 255))
    draw = ImageDraw.Draw(card)
    for y in range(H):
        t = y / (H - 1)
        if t <= 0.32:
            colour = _lerp(top, mid, t / 0.32)
        elif t <= 0.76:
            colour = mid
        else:
            colour = _lerp(mid, bottom, (t - 0.76) / 0.24)
        draw.line((0, y, W, y), fill=(*colour, 255))

    streaks = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    streak_draw = ImageDraw.Draw(streaks)
    for i, x in enumerate(range(-180, W + 320, 62)):
        streak_draw.polygon(
            [(x, 0), (x + 16, 0), (x + 166, H), (x + 150, H)],
            fill=(*hi, 16 if i % 2 == 0 else 9),
        )
    card = Image.alpha_composite(card, streaks)

    def soft_glow(box: tuple[float, float, float, float], colour: tuple[int, int, int], alpha: int, blur: int) -> Any:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse(box, fill=(*colour, alpha))
        return layer.filter(ImageFilter.GaussianBlur(blur))

    card = Image.alpha_composite(card, soft_glow((0, -H * 0.26, W, H * 0.40), hi, 120, 58))
    card = Image.alpha_composite(card, soft_glow((W * 0.10, H * 0.70, W * 0.90, H * 1.02), accent, 95, 46))

    # Pointed-bottom silhouette, as in the browser card.
    notch = int(H * 0.935)
    silhouette = [(0, 0), (W, 0), (W, notch), (W // 2, H), (0, notch)]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(silhouette, fill=255)
    card.putalpha(mask)

    draw = ImageDraw.Draw(card, "RGBA")
    ink = (*ink_rgb, 255)
    muted = (*_lerp(ink_rgb, mid, 0.22), 255)

    # Double frame: bright outer edge plus a tier-coloured inner rule.
    draw.polygon(
        [(16, 16), (W - 16, 16), (W - 16, notch - 12), (W // 2, H - 26), (16, notch - 12)],
        outline=(*frame, 195), width=3,
    )
    draw.polygon(
        [(25, 25), (W - 25, 25), (W - 25, notch - 22), (W // 2, H - 44), (25, notch - 22)],
        outline=(*accent, 120), width=2,
    )

    # Crest: metal rim, dark core and a rupee mark.
    cx, cy, r = int(W * 0.685), int(H * 0.205), 58
    draw.ellipse((cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6), outline=(*frame, 210), width=4)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*shade, 235), outline=(*accent, 235), width=3)
    draw.ellipse((cx - r + 12, cy - r + 12, cx + r - 12, cy + r - 12), outline=(*hi, 160), width=2)
    emblem = palette.get("emblem", frame)
    rupee, rupee_font = "₹", _font(62, True)
    if draw.textlength(rupee, font=rupee_font) <= 0:
        rupee, rupee_font = "Rs", _font(44, True)
    draw.text((cx - draw.textlength(rupee, font=rupee_font) / 2, cy - 38), rupee,
              font=rupee_font, fill=(*emblem, 255))

    # Overall score with an offset shadow.
    score_font = _font(118, True)
    draw.text((48, 50), _cell(result.overall), font=score_font, fill=(*shade, 170))
    draw.text((42, 44), _cell(result.overall), font=score_font, fill=ink)
    draw.text((92, 158), "PORTFOLIO", font=_font(27, True), fill=ink)
    draw.line((92, 196, 278, 196), fill=(*accent, 160), width=3)

    composition = (result.composition or "mixed").upper()
    draw.rounded_rectangle((98, 216, 302, 266), radius=9, outline=(*accent, 225), width=2)
    draw.text((112, 224), composition, font=_font(24, True), fill=ink)
    draw.text((98, 284), f"{result.n_schemes} FUNDS", font=_font(26, True), fill=ink)
    draw.line((98, 328, 302, 328), fill=(*accent, 140), width=2)

    # Slanted nameplate with a bright top edge. Drawn at 2x and downsampled so
    # the diagonal edges stay clean instead of stair-stepping.
    by = 364
    banner_layer = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    bd = ImageDraw.Draw(banner_layer, "RGBA")
    scaled = lambda pts: [(round(x * 2), round(y * 2)) for x, y in pts]
    bd.polygon(scaled([(46, by + 12), (W - 46, by), (W - 62, by + 74), (62, by + 86)]),
               fill=(*banner, 245))
    bd.line(scaled([(46, by + 12), (W - 46, by)]), fill=(*accent, 235), width=8)
    bd.line(scaled([(62, by + 86), (W - 62, by + 74)]), fill=(*hi, 140), width=4)
    card = Image.alpha_composite(card, banner_layer.resize((W, H), Image.LANCZOS))
    draw = ImageDraw.Draw(card, "RGBA")
    name = (result.archetype or "PORTFOLIO").upper()
    name_size = 40
    name_font = _font(name_size, True)
    while draw.textlength(name, font=name_font) > W - 120 and name_size > 26:
        name_size -= 2
        name_font = _font(name_size, True)
    draw.text(((W - draw.textlength(name, font=name_font)) / 2, by + 22), name,
              font=name_font, fill=(*banner_ink, 255))

    # Six stats in two columns, each with a tier-coloured level bar.
    for code, x, y in (
        ("RET", 44, 494), ("RSK", 292, 494),
        ("DIV", 44, 581), ("CON", 292, 581),
        ("FEE", 44, 668), ("DSC", 292, 668),
    ):
        value = getattr(result.stats, code, None)
        draw.text((x, y), _cell(value), font=_font(46, True), fill=ink)
        draw.text((x + 78, y + 12), code, font=_font(24, True), fill=muted)
        draw.rounded_rectangle((x, y + 56, x + 196, y + 62), radius=3, fill=(*shade, 200))
        if value is not None:
            filled = max(4, int(196 * min(100, max(0, value)) / 100))
            draw.rounded_rectangle((x, y + 56, x + filled, y + 62), radius=3, fill=(*accent, 255))
    for y in (568, 655):
        draw.line((44, y, W - 44, y), fill=(*accent, 90), width=2)

    draw.line((44, 752, W - 44, 752), fill=(*accent, 120), width=2)
    foot_font = _font(18, True)
    draw.text((44, 764), "FOLIOXI", font=foot_font, fill=(*banner_ink, 220))
    draw.text((W - 44 - draw.textlength(result.as_of, font=foot_font), 764),
              result.as_of, font=foot_font, fill=(*banner_ink, 220))
    if "gem" in palette:
        gem = palette["gem"]
        draw.polygon(
            [(W // 2, 772), (W // 2 + 11, 783), (W // 2, 794), (W // 2 - 11, 783)],
            fill=(*gem, 255), outline=(*frame, 220),
        )

    buffer = io.BytesIO()
    card.convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()


def _pct(value: float | None, digits: int = 1) -> str:
    return "—" if value is None else f"{value * 100:.{digits}f}%"


def _group_indian(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    tail, head = digits[-3:], digits[:-3]
    parts: list[str] = []
    while head:
        parts.append(head[-2:])
        head = head[:-2]
    return ",".join(reversed(parts)) + "," + tail


def _inr(value: float | None, symbol: str = "₹") -> str:
    if value is None:
        return "—"
    sign = "-" if value < 0 else ""
    whole, frac = f"{abs(value):.2f}".split(".")
    return f"{sign}{symbol}{_group_indian(whole)}.{frac}"


def _num(value: float | None, digits: int = 2) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def render_report_pdf(result: Result) -> bytes:
    """Render the full breakdown sheet as a multi-page A4 PDF."""
    _guard(result)
    _require_reportlab()

    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        KeepTogether,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    analytics = result.analytics

    font_name, bold_name, rupee = "Helvetica", "Helvetica-Bold", "Rs "
    for regular, bold in _TTF_CANDIDATES:
        if not (os.path.exists(regular) and os.path.exists(bold)):
            continue
        try:
            pdfmetrics.registerFont(TTFont("FolioSans", regular))
            pdfmetrics.registerFont(TTFont("FolioSans-Bold", bold))
            pdfmetrics.registerFontFamily(
                "FolioSans", normal="FolioSans", bold="FolioSans-Bold",
                italic="FolioSans", boldItalic="FolioSans-Bold",
            )
        except Exception:
            continue
        font_name, bold_name, rupee = "FolioSans", "FolioSans-Bold", "₹"
        break

    base = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=base["Title"], fontName=bold_name, fontSize=22, leading=26, textColor=colors.HexColor("#101020"))
    sub = ParagraphStyle("sub", parent=base["Normal"], fontName=font_name, fontSize=9, textColor=colors.HexColor("#5a5a70"))
    heading = ParagraphStyle("heading", parent=base["Heading2"], fontName=bold_name, fontSize=12, leading=14, spaceBefore=12, spaceAfter=6, textColor=colors.HexColor("#101020"))
    body = ParagraphStyle("body", parent=base["Normal"], fontName=font_name, fontSize=8.5, leading=11, textColor=colors.HexColor("#333344"))
    right = ParagraphStyle("right", parent=body, alignment=TA_RIGHT)

    def text(value: Any) -> str:
        return escape(str(value if value is not None else "—"))

    def table(header: list[str], rows: list[list[str]], widths: list[float]) -> Table:
        data = [[Paragraph(f"<b>{escape(h)}</b>", body) for h in header]]
        data.extend([[Paragraph(text(cell), body) for cell in row] for row in rows])
        t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eceaf3")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9c6d6")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f6fb")]),
                ]
            )
        )
        return t

    story: list[Any] = [
        Paragraph("PORTFOLIO BREAKDOWN", title),
        Paragraph(
            text(f"{result.archetype} · {result.source} · {result.n_schemes} funds · as of {result.as_of}"),
            sub,
        ),
        Spacer(1, 6),
        Paragraph(text(f"{result.overall}/99 · {result.tier.upper()} · {result.composition.upper()}"), sub),
        Paragraph("Six card stats", heading),
    ]

    big_stats = [
        ("PORTFOLIO XIRR", _pct(analytics.xirr.rate), analytics.xirr.reason or "from dated cash flows"),
        ("BENCHMARK XIRR", _pct(analytics.benchmark.benchmark_xirr.rate), "same cash flows"),
        ("EXCESS RETURN", _pct(analytics.excess_return), "over the index fund"),
        ("WEIGHTED TER", _pct(analytics.fees.weighted_ter, 2), f"{_inr(analytics.fees.annual_cost_inr, rupee)} a year"),
        ("TOP-10 EXPOSURE", _pct(analytics.concentration.top10_share), f"HHI {_num(analytics.concentration.hhi, 3)}"),
        ("SIP CONTINUITY", _pct(analytics.discipline.continuity), f"{analytics.discipline.sip_count} installments"),
    ]
    stat_rows = [[Paragraph(f"<b>{escape(label)}</b><br/>{text(detail)}", body), Paragraph(text(value), right)] for label, value, detail in big_stats]
    stat_table = Table(stat_rows, colWidths=[110 * mm, 60 * mm], hAlign="LEFT")
    stat_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f2fa")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9c6d6")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dedbe8")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(stat_table)

    story.append(Paragraph("FUNDS IN THE PORTFOLIO", heading))
    story.append(
        table(
            ["Fund", "Plan", "Value", "TER", "Annual cost"],
            [
                [r.scheme_id, r.plan, _inr(r.value, rupee), _pct(r.ter, 2), _inr(r.annual_cost_inr, rupee)]
                for r in analytics.fees.rows
            ],
            [52 * mm, 24 * mm, 34 * mm, 24 * mm, 36 * mm],
        )
    )

    story.append(Paragraph("TOP HOLDINGS", heading))
    story.append(
        table(
            ["Stock", "ISIN", "Sector", "Exposure", "Funds"],
            [
                [s.name, s.isin, s.industry, _pct(s.exposure), str(s.fund_count)]
                for s in analytics.concentration.top10_stocks
            ],
            [52 * mm, 32 * mm, 38 * mm, 28 * mm, 20 * mm],
        )
    )

    story.append(Paragraph("SECTOR SPREAD", heading))
    story.append(
        table(
            ["Sector", "Exposure"],
            [[s.sector, _pct(s.exposure)] for s in analytics.concentration.sectors],
            [130 * mm, 40 * mm],
        )
    )

    story.append(Paragraph("WHAT THE SCOUT NOTED", heading))
    notes = [
        *result.warnings,
        *(f"Data need: {need}" for need in result.data_needs),
        "RSK describes the current basket at constant weights, not the volatility of your historical account.",
        *(f"Unmapped: {u.scheme_name} — {u.reason}" for u in result.unmapped_schemes),
    ]
    for note in notes:
        story.append(KeepTogether([Paragraph(text(note), body), Spacer(1, 3)]))

    def footer(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#6a6a7c"))
        canvas.drawString(18 * mm, 10 * mm, "FolioXI — portfolio-health signals, not buy/sell advice.")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title="FolioXI portfolio breakdown",
        author="FolioXI",
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
