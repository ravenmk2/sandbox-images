"""Round-trip Office files and extract text without external services or model downloads."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from docx import Document
from markitdown import MarkItDown
from openpyxl import Workbook, load_workbook
from pptx import Presentation
import xlrd
import xlsxwriter


def check_office(root):
    word, excel, slides = (root / f"test.{ext}" for ext in ("docx", "xlsx", "pptx"))
    text = "SandboxOffice"
    doc = Document()
    doc.add_paragraph(text)
    doc.save(word)
    assert Document(word).paragraphs[0].text == text

    book = Workbook()
    book.active.append(["Title"])
    book.active.append([text])
    book.save(excel)
    assert load_workbook(excel).active["A2"].value == text

    deck = Presentation()
    deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = text
    deck.save(slides)
    assert Presentation(slides).slides[0].shapes.title.text == text

    converter = MarkItDown(enable_plugins=False)
    for path in (word, excel, slides):
        assert text in converter.convert_local(str(path)).text_content, path


def check_flash(root):
    # Generate an actual text PDF, then exercise the default CLI with an empty model cache.
    subprocess.run(
        ["mineru-python", "-c", "from reportlab.pdfgen.canvas import Canvas; "
         "c = Canvas('input.pdf'); c.drawString(60, 750, 'OfflineFlash'); c.save()"],
        cwd=root, check=True,
    )
    subprocess.run(
        ["mineru-kit", "parse", "input.pdf", "-o", "output.md"],
        cwd=root, check=True, env={**os.environ, "MINERU_HOME": str(root / "mineru-home")},
    )
    assert "OfflineFlash" in (root / "output.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        check_office(Path(directory))
        if os.environ.get("BUILDARCH") == os.environ.get("TARGETARCH"):
            check_flash(Path(directory))
