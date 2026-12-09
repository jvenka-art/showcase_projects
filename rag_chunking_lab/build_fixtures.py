"""Rebuild our original demo PDFs. Requires reportlab (authoring only)."""

import json
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

data = Path(__file__).parent / "data"
styles = getSampleStyleSheet()
styles["BodyText"].fontName = "Helvetica"
styles["BodyText"].fontSize = 11
styles["BodyText"].leading = 16
styles["BodyText"].spaceAfter = 12


def footer(canvas, doc):
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.grey)
    canvas.drawString(inch, .55*inch, "Fictional teaching fixture. No real company policy.")
    canvas.drawRightString(7.5*inch, .55*inch, str(doc.page))


for policy in json.loads((data / "policies.json").read_text(encoding="utf-8")):
    story = [Paragraph(policy["title"], styles["Title"]), Spacer(1, 12)]
    for heading, content in policy["sections"]:
        story.extend([Paragraph(heading, styles["Heading2"]), Paragraph(content, styles["BodyText"])])
    SimpleDocTemplate(str(data / f"{policy['name']}.pdf"), pagesize=(8.5*inch, 11*inch),
                      topMargin=.8*inch, bottomMargin=.8*inch).build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Created {policy['name']}.pdf")
