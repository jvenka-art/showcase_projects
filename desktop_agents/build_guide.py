"""Build a native Word guide from this project's maintained README."""
from pathlib import Path
import re
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

root = Path(__file__).parent
doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Inches(8.5), Inches(11)
section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
for name, size in [("Normal", 12), ("Title", 18), ("Heading 1", 15), ("Caption", 10)]:
    style = doc.styles[name]
    style.font.name, style.font.size, style.font.color.rgb = "Times New Roman", Pt(size), RGBColor(0, 0, 0)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for key in list(fonts.attrib):
        fonts.attrib.pop(key)
    for script in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + script), "Times New Roman")
    style.paragraph_format.line_spacing = 1.1
    style.paragraph_format.space_after = Pt(6)
    if name == "Normal":
        style.paragraph_format.line_spacing = 1.05
        style.paragraph_format.space_after = Pt(4)
for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
    border.set(qn("w:val"), "nil")
footer = section.footer.paragraphs[0]
footer.style = "Caption"
footer.add_run("Desktop Agents   ")
field = OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)
source = (root / "README.md").read_text(encoding="utf-8")
blocks = []
for part in re.split(r"(```[\s\S]*?```)", source):
    blocks.extend([part] if part.startswith("```") else part.split("\n\n"))
for block in blocks:
    block = block.strip()
    if not block:
        continue
    if block.startswith("# "):
        doc.add_paragraph("Desktop Agents developer guide", "Title")
        doc.add_paragraph("9 December 2026. Project 2. Implementation review; user acceptance pending.")
    elif block.startswith("## "):
        doc.add_heading(block[3:].strip(), 1)
    elif block.startswith("```"):
        lines = block.splitlines()[1:-1]
        for i, line in enumerate(lines):
            p = doc.add_paragraph(line)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = i < len(lines)-1
    elif "https://" in block and block.count("\n") == 0:
        label, url = block.split("https://", 1)
        p = doc.add_paragraph()
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), p.part.relate_to("https://" + url, RT.HYPERLINK, is_external=True))
        run, text = OxmlElement("w:r"), OxmlElement("w:t")
        text.text = label.rstrip(": ")
        run.append(text)
        link.append(run)
        p._p.append(link)
    else:
        doc.add_paragraph(block.replace("`", "").strip())
output = root / "docs" / "desktop-agents-guide.docx"
output.parent.mkdir(exist_ok=True)
doc.save(output)
print(output)
