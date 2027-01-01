"""Makes the manual that Help > ReGenesis Help opens, regenesis/data/manual.pdf, from MANUAL.md.

    .venv/bin/python packaging/make_manual.py

Run it after every change to MANUAL.md. It needs nothing but Qt. tests/test_manual.py fails if the PDF is out of date.
"""
import hashlib
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen" if sys.platform != "darwin" else "cocoa")
from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush, QColor, QFont, QGuiApplication, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QTextBlockFormat, QTextCharFormat,
    QTextCursor, QTextDocument, QTextFormat, QTextFrameFormat, QTextLength, QTextTable)

ROOT = Path(__file__).resolve().parent.parent
SOURCE, RESULT = ROOT / "MANUAL.md", ROOT / "regenesis" / "data" / "manual.pdf"
DPI, MARGIN, FOOT = 96, 62, 30
TEXT, HEADINGS, CODE, GREEN = 10, {1: 24, 2: 16, 3: 12.5}, "Menlo, Consolas, DejaVu Sans Mono, monospace", QColor("#2E6B33")


def fingerprint() -> str:
    """Changes if the text or a picture does."""
    text = SOURCE.read_bytes()
    pictures = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text.decode("utf-8"))
    return hashlib.sha256(text + b"".join((ROOT / p).read_bytes() for p in pictures)).hexdigest()[:16]


def for_paper(text: str, pages: dict[str, int]) -> str:
    """Links within the manual become page numbers in the contents, and plain words elsewhere."""
    before, contents, after = re.split(r"(?<=\n)(## Contents\n.*?)(?=\n## |\n\*\*Keys)", text, maxsplit=1, flags=re.S)
    contents = re.sub(r"\[([^\]]+)\]\(#[^)]+\)", lambda m: f"{m[1]} · page {pages.get(m[1], 0)}", contents)
    return re.sub(r"(?<!!)\[([^\]]+)\]\(#[^)]+\)", r"*\1*", before) + contents + re.sub(r"(?<!!)\[([^\]]+)\]\(#[^)]+\)", r"*\1*", after)


def blocks(document: QTextDocument):
    block = document.begin()
    while block.isValid():
        yield block
        block = block.next()


def style(document: QTextDocument, width: float) -> None:
    for block in blocks(document):
        level, form, cursor = block.blockFormat().headingLevel(), block.blockFormat(), QTextCursor(block)
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        in_table = QTextCursor(block).currentTable() is not None
        if level:
            look = QTextCharFormat()
            look.setFontPointSize(HEADINGS[level])
            look.setFontWeight(QFont.Weight.Bold)
            look.setForeground(GREEN)
            cursor.setCharFormat(look)
            form.setTopMargin({1: 0, 2: 18, 3: 12}[level])
            form.setBottomMargin(6)
        elif block.blockFormat().hasProperty(QTextFormat.Property.BlockCodeFence) or form.hasProperty(QTextFormat.Property.BlockCodeLanguage):
            form.setBackground(QColor("#EEF3EC"))
            form.setLeftMargin(10)
            first, last = (not b.blockFormat().hasProperty(QTextFormat.Property.BlockCodeLanguage) for b in (block.previous(), block.next()))
            form.setTopMargin(4 if first else 0)
            form.setBottomMargin(10 if last else 0)
        elif not in_table:
            form.setTopMargin(0)
            form.setBottomMargin(3 if block.textList() and block.next().textList() else 9)
        form.setLineHeight(0 if level else 118, (QTextBlockFormat.LineHeightTypes.SingleHeight if level else
                                                 QTextBlockFormat.LineHeightTypes.ProportionalHeight).value)
        QTextCursor(block).setBlockFormat(form)
        pieces = []
        it = block.begin()
        while not it.atEnd():
            pieces.append(it.fragment())
            it += 1
        for piece in pieces:
            look, at = piece.charFormat(), QTextCursor(document)
            at.setPosition(piece.position())
            at.setPosition(piece.position() + piece.length(), QTextCursor.MoveMode.KeepAnchor)
            if look.isImageFormat():
                picture = look.toImageFormat()
                size = QImage(str(ROOT / picture.name())).size()
                wide = min(width, size.width() / 2 * .85)       # the pictures have two pixels for each point on the screen
                if wide < 300:
                    wide = min(wide, 230)
                wide *= QGuiApplication.primaryScreen().logicalDotsPerInch() / DPI      # Qt enlarges pictures from the screen to the paper
                picture.setWidth(wide)
                picture.setHeight(wide * size.height() / size.width())
                at.setCharFormat(picture)
                plain = QTextCursor(block).blockFormat()
                plain.setLineHeight(0, QTextBlockFormat.LineHeightTypes.SingleHeight.value)     # or Qt leaves a gap above a picture
                QTextCursor(block).setBlockFormat(plain)
            elif look.fontFixedPitch():
                code = QTextCharFormat()
                code.setFontFamilies([f.strip() for f in CODE.split(",")])
                code.setFontPointSize(TEXT - 1)
                at.mergeCharFormat(code)
    for frame in document.rootFrame().childFrames():
        if isinstance(frame, QTextTable):
            form = frame.format()
            form.setBorder(.6)
            form.setBorderBrush(QBrush(QColor("#C4CCC2")))
            form.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
            form.setBorderCollapse(True)
            form.setCellPadding(4)
            form.setCellSpacing(0)
            form.setTopMargin(2)
            form.setBottomMargin(12)
            form.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
            form.setHeaderRowCount(1)
            frame.setFormat(form)
            for column in range(frame.columns()):
                cell = frame.cellAt(0, column)
                look = cell.format()
                look.setBackground(QColor("#E3ECE0"))
                cell.setFormat(look)


def page_of(document: QTextDocument, block) -> tuple[int, float]:
    """The page, from 0, and how far down it a block starts."""
    top, height = document.documentLayout().blockBoundingRect(block).top(), document.pageSize().height()
    if block.layout().lineCount():
        top += block.layout().lineAt(0).y()     # a line that does not fit is moved to the next page, but its block is not
    return int(top // height), top % height


def break_needed(document: QTextDocument, size: QSizeF) -> bool:
    """Start a new page before the first heading that is alone at the foot of one, or table that would be cut. False if there is none."""
    for block in blocks(document):
        form, after = block.blockFormat(), block.next()
        if form.headingLevel() and not form.pageBreakPolicy() and after.isValid() and (
                page_of(document, block)[1] > size.height() * .88 or page_of(document, after)[0] > page_of(document, block)[0]):
            form.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore)
            QTextCursor(block).setBlockFormat(form)
            return True
    for table in document.rootFrame().childFrames():
        first, last = (document.findBlock(at) for at in (table.firstPosition(), table.lastPosition()))
        if (page_of(document, last)[0] > page_of(document, first)[0]
                and document.documentLayout().frameBoundingRect(table).height() < size.height() * .9):
            start = document.findBlock(table.firstPosition() - 1)       # the line above the table and its heading go along
            if not start.blockFormat().headingLevel() and start.previous().blockFormat().headingLevel():
                start = start.previous()
            above = start.blockFormat()
            if above.pageBreakPolicy():
                continue
            above.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore)
            QTextCursor(start).setBlockFormat(above)
            return True
    return False


KEPT = []       # PySide deletes a copy together with its original, so the originals must stay


def fresh(document: QTextDocument, size: QSizeF, writer: QPdfWriter) -> QTextDocument:
    """A copy that is laid out from the start. After changes to the formats, Qt leaves out parts of the text."""
    copy = document.clone()
    copy.setBaseUrl(document.baseUrl())
    copy.documentLayout().setPaintDevice(writer)        # so that a point is a point on paper, whatever the screen
    copy.setPageSize(size)
    copy.documentLayout().documentSize()
    KEPT.append(document)
    return copy


def lay_out(text: str, size: QSizeF, writer: QPdfWriter) -> tuple[QTextDocument, dict[str, int]]:
    document = QTextDocument()
    document.setDocumentMargin(0)
    font = QFont(["Helvetica Neue", "Segoe UI", "DejaVu Sans", "Arial"])
    font.setPointSizeF(TEXT)
    document.setDefaultFont(font)
    document.setBaseUrl(QUrl.fromLocalFile(str(ROOT) + "/"))
    document.setMarkdown(text, QTextDocument.MarkdownFeature.MarkdownDialectGitHub)
    style(document, size.width())
    document = fresh(document, size, writer)
    while break_needed(document, size):
        document = fresh(document, size, writer)
    return document, {b.text(): page_of(document, b)[0] + 1 for b in blocks(document) if b.blockFormat().headingLevel()}


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication([])
    writer = QPdfWriter(str(RESULT))
    writer.setResolution(DPI)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.Letter), QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
    writer.setTitle("ReGenesis Manual")
    writer.setCreator(f"ReGenesis manual {fingerprint()}")
    paper = QSizeF(writer.width(), writer.height())
    size = QSizeF(paper.width() - 2 * MARGIN, paper.height() - 2 * MARGIN - FOOT)
    text, pages = SOURCE.read_text(encoding="utf-8"), {}
    for _ in range(4):
        document, now = lay_out(for_paper(text, pages), size, writer)
        if now == pages:
            break
        pages = now
    painter, count = QPainter(writer), document.pageCount()
    for page in range(count):
        if page:
            writer.newPage()
        painter.save()
        painter.translate(MARGIN, MARGIN - page * size.height())
        document.drawContents(painter, QRectF(0, page * size.height(), size.width(), size.height() - 1))
        painter.restore()
        small = QFont(document.defaultFont())
        small.setPointSizeF(8)
        painter.setFont(small)
        painter.setPen(QColor("#777777"))
        foot = QRectF(MARGIN, paper.height() - MARGIN - 4, size.width(), 20)
        painter.drawText(foot, Qt.AlignmentFlag.AlignLeft, "ReGenesis Manual")
        painter.drawText(foot, Qt.AlignmentFlag.AlignRight, f"{page + 1} of {count}")
    painter.end()
    print(f"{RESULT.relative_to(ROOT)}: {count} pages, {RESULT.stat().st_size / 1e6:.1f} MB")
    del app


if __name__ == "__main__":
    main()
