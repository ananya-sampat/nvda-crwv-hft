"""Render FINAL_REPORT.md with ReportLab; equations are pre-rendered by project artifacts."""

from __future__ import annotations

import argparse
import re
from html import escape
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]


def clean_math(source):
    for old, new in [
        (r"\widehat", ""),
        (r"\sigma", "sigma"),
        (r"\tau", "tau"),
        (r"\Pi", "PnL"),
        (r"\sqrt", "sqrt"),
        (r"\ge", ">="),
        (r"\le", "<="),
        (r"\log", "log"),
    ]:
        source = source.replace(old, new)
    return source.replace("\\", "").replace("{", "(").replace("}", ")")


def inline(text):
    chunks = re.split(r"(\\\(.*?\\\))", text)
    text = "".join(
        f'<font name="Courier" size="8.8">{escape(clean_math(c[2:-2]))}</font>'
        if c.startswith(r"\(")
        else escape(c)
        for c in chunks
    )
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+)`", r'<font name="Courier" size="8.5">\1</font>', text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<link href="\2" color="#235789">\1</link>', text)
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "reports/FINAL_REPORT.md")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/FINAL_REPORT.pdf")
    a = parser.parse_args()
    fontdir = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont("Vera", str(fontdir / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont("VeraBold", str(fontdir / "VeraBd.ttf")))
    pdfmetrics.registerFont(TTFont("VeraItalic", str(fontdir / "VeraIt.ttf")))
    pdfmetrics.registerFontFamily(
        "Vera", normal="Vera", bold="VeraBold", italic="VeraItalic", boldItalic="VeraBold"
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="BodyFinal",
            fontName="Vera",
            fontSize=9.5,
            leading=13.6,
            spaceAfter=8,
            textColor=colors.HexColor("#26313d"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="TitleFinal",
            fontName="VeraBold",
            fontSize=22,
            leading=28,
            textColor=colors.HexColor("#173f5f"),
            spaceAfter=18,
        )
    )
    styles.add(
        ParagraphStyle(
            name="HeadingFinal",
            fontName="VeraBold",
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#173f5f"),
            spaceBefore=14,
            spaceAfter=9,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CaptionFinal",
            fontName="VeraItalic",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#52616f"),
            spaceAfter=10,
        )
    )
    styles.add(ParagraphStyle(name="TableFinal", fontName="Vera", fontSize=7.5, leading=10))
    styles.add(
        ParagraphStyle(
            name="TableHeadFinal",
            fontName="VeraBold",
            fontSize=7.5,
            leading=10,
            textColor=colors.white,
        )
    )
    width = A4[0] - 100
    story = []
    lines = a.input.read_text().splitlines()
    i = 0
    equation = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith("<!--"):
            i += 1
            continue
        if line.startswith("# "):
            story.append(Paragraph(inline(line[2:]), styles["TitleFinal"]))
            i += 1
            continue
        if line.startswith("## "):
            story.append(Paragraph(inline(line[3:]), styles["HeadingFinal"]))
            i += 1
            continue
        if line == "$$":
            equation += 1
            i += 1
            while i < len(lines) and lines[i].strip() != "$$":
                i += 1
            math = ROOT / "results/final/private" / f"equation_{equation:02d}.png"
            if not math.exists():
                raise FileNotFoundError(
                    "Generate equation bitmaps with final_publication first: " + str(math)
                )
            image = Image(str(math))
            scale = min(width / image.imageWidth, 72 / 240)
            image.drawWidth = image.imageWidth * scale
            image.drawHeight = image.imageHeight * scale
            image.hAlign = "CENTER"
            story.extend([image, Spacer(1, 9)])
            i += 1
            continue
        if line.startswith("|"):
            table = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"[-: ]+", c) for c in row):
                    table.append(row)
                i += 1
            cells = [
                [
                    Paragraph(
                        inline(c), styles["TableHeadFinal"] if j == 0 else styles["TableFinal"]
                    )
                    for c in row
                ]
                for j, row in enumerate(table)
            ]
            n = len(table[0])
            colwidths = [width * 0.64, width * 0.36] if n == 2 else [width / n] * n
            t = Table(cells, colWidths=colwidths, repeatRows=1, hAlign="LEFT")
            t.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173f5f")),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.HexColor("#f1f5f8"), colors.white],
                        ),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("LINEBELOW", (0, 0), (-1, 0), 0.4, colors.HexColor("#173f5f")),
                    ]
                )
            )
            story.append(KeepTogether([t, Spacer(1, 10)]))
            continue
        match = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
        if match:
            path = (a.input.parent / match.group(2)).resolve()
            image = Image(str(path))
            scale = min(width / image.imageWidth, 370 / image.imageHeight)
            image.drawWidth = image.imageWidth * scale
            image.drawHeight = image.imageHeight * scale
            caption = ""
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].strip().startswith("*"):
                caption = lines[j].strip().strip("*")
                i = j
            story.append(
                KeepTogether(
                    [
                        Spacer(1, 7),
                        image,
                        Spacer(1, 5),
                        Paragraph(inline(caption), styles["CaptionFinal"]),
                    ]
                )
            )
            i += 1
            continue
        paragraph = []
        while (
            i < len(lines)
            and lines[i].strip()
            and not lines[i].startswith(("## ", "# ", "|", "!["))
            and lines[i].strip() != "$$"
        ):
            paragraph.append(lines[i].strip())
            i += 1
        story.append(Paragraph(inline(" ".join(paragraph)), styles["BodyFinal"]))

    def page(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#d6e0e6"))
        canvas.line(50, A4[1] - 38, A4[0] - 50, A4[1] - 38)
        canvas.setFont("Vera", 7)
        canvas.setFillColor(colors.HexColor("#52616f"))
        canvas.drawString(
            50, A4[1] - 29, "NVDA opening-range acceptance | Graduate Algorithmic Trading"
        )
        canvas.drawString(50, 27, "Examined historical results; no independently validated alpha")
        canvas.drawRightString(A4[0] - 50, 27, str(doc.page))
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(a.output),
        pagesize=A4,
        rightMargin=50,
        leftMargin=50,
        topMargin=52,
        bottomMargin=47,
        title="Opening-Range Acceptance in NVDA",
        author="Graduate Algorithmic Trading final project",
    )
    doc.build(story, onFirstPage=page, onLaterPages=page)
    print(a.output)


if __name__ == "__main__":
    main()
