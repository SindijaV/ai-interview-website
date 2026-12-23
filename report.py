"""Generate one in-memory A4 report for the current interview."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, Paragraph, SimpleDocTemplate,
                               Spacer, Table, TableStyle)

from feedback import previous_feedback, sections

for weight in ("regular", "bold"):
    font = Path(__file__).parent / "fonts" / f"carlito-{weight}.ttf"
    pdfmetrics.registerFont(TTFont("Carlito-" + weight, str(font)))

navy, blue, ink, muted = "#17365D", "#215D98", "#172332", "#394F6A"
width = A4[0] - 100


def para(value, size=11.5, color=ink, bold=False, gap=7, keep=False):
    style = ParagraphStyle("text", fontName="Carlito-bold" if bold else "Carlito-regular",
                           fontSize=size, leading=size * 1.33, textColor=HexColor(color),
                           spaceAfter=gap, keepWithNext=keep, allowOrphans=0)
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def grid(columns, rows):
    cells = [[para(c, 10.5, blue, True, 0) for c in columns]]
    cells.extend([para(c, 10.5, gap=0) for c in row] for row in rows)
    widths = [75, 197, width - 272] if len(columns) == 3 else [145, width - 145]
    return Table(cells, colWidths=widths, repeatRows=1, splitInRow=1, spaceAfter=12,
                 style=TableStyle([
                     ("BACKGROUND", (0, 0), (-1, 0), HexColor("#E3EFFB")),
                     ("GRID", (0, 0), (-1, -1), .55, HexColor("#D3D7DC")),
                     ("VALIGN", (0, 0), (-1, -1), "TOP"),
                     ("TOPPADDING", (0, 0), (-1, -1), 6),
                     ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                 ]))


def build_pdf(chat, practice):
    out = BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=44, rightMargin=44,
                            topMargin=68, bottomMargin=40, title="Website interview transcript")
    def header(canvas, document):
        canvas.saveState()
        canvas.setFont("Carlito-bold", 9)
        canvas.setFillColor(HexColor(blue))
        canvas.drawString(50, 799, "AI IN ACCOUNTING     /     ASSIGNMENT 3")
        mode = "PRACTICE" if practice else "WEBSITE INTERVIEW"
        canvas.setFillColor(HexColor(muted))
        canvas.drawRightString(50 + width, 799, f"{mode}     /     {document.page:02d}")
        canvas.setStrokeColor(HexColor("#9DBDE0"))
        canvas.line(50, 786, 50 + width, 786)
        canvas.restoreState()

    story = [para("Website interview transcript", 24, navy, True, 14)]
    if practice:
        story.append(para("Practice only · Course self-checks. Answers were not graded.", 11, blue))
    for i in range(2):
        question, answer = [m["content"] for m in chat[2*i:2*i+2]]
        story.extend([CondPageBreak(98), para(f"INTERVIEWER     /     Question {i+1}", 10, blue, True, 3, True),
                      para(question), para("CANDIDATE", 9, muted, True, 3, True)])
        story.append(Table([[para(answer, 12, gap=0)]], colWidths=[width], splitInRow=1,
                           style=TableStyle([("LINEBEFORE", (0, 0), (0, -1), 1.5, HexColor(blue)),
                                             ("LEFTPADDING", (0, 0), (-1, -1), 15)])))
        story.append(Spacer(1, 16))
    story.extend([CondPageBreak(170), para("Interview feedback", 19, navy, True, 10, True)])
    data = chat[4]["content"]
    if isinstance(data, str):
        data = previous_feedback(data) or data
    if isinstance(data, str):
        story.append(para(data))
    else:
        for heading, columns, rows in sections(data):
            if heading == "Scoring guide":
                story.append(para(rows[0][1], 10, muted, gap=10))
                continue
            story.extend([CondPageBreak(92 if columns else 64), para(heading, 15, navy, True, 6, True)])
            if columns:
                story.append(grid(columns, rows))
            else:
                for label, body in rows:
                    if label:
                        story.append(para(label, 11, blue, True, 2, True))
                    story.append(para(body, gap=10))
    doc.build(story, onFirstPage=header, onLaterPages=header)
    return out.getvalue()
