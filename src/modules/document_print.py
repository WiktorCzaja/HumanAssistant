from io import BytesIO

from PIL import Image, ImageOps

from PySide6.QtCore import (
    QByteArray, QBuffer, QIODevice, QRectF
)

from PySide6.QtGui import (
    QPainter, QImage, QPageSize,
    QTextDocument, QFont
)

from PySide6.QtPdf import QPdfDocument

from PySide6.QtPrintSupport import (
    QPrinter,
    QPrinterInfo,
    QPrintDialog,
    QAbstractPrintDialog
)

from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table

from modules.document_preview_data import load_preview_data
from modules.document_pdf_preview import DocumentPdfPreview


def draw_image(painter, printer, image):

    if image.isNull():
        raise ValueError("Pusty obraz.")

    area = printer.pageLayout().paintRectPixels(
        printer.resolution()
    )

    scale = min(
        area.width() / image.width(),
        area.height() / image.height()
    )

    width = image.width() * scale
    height = image.height() * scale

    painter.drawImage(
        QRectF(
            (area.width() - width) / 2,
            (area.height() - height) / 2,
            width,
            height
        ),
        image
    )


def docx_text(content):

    document = Document(BytesIO(content))

    lines = []
    total = 0

    def append(text):

        nonlocal total

        total += len(text) + 2

        if total > 1000000:
            raise ValueError("Dokument tekstowy jest zbyt duzy.")

        lines.append(text)

    for block in document.iter_inner_content():

        if isinstance(block, Paragraph):

            append(block.text)

        elif isinstance(block, Table):

            for row in block.rows:

                append(" | ".join(
                    cell.text for cell in row.cells
                ))

    return chr(10).join(lines)


def selected_pages(printer, count):

    first = 1
    last = count

    if printer.printRange() == QPrinter.PrintRange.PageRange:

        first = printer.fromPage()
        last = printer.toPage()

    if not 1 <= first <= last <= count:
        raise ValueError("Nieprawidlowy zakres stron.")

    pages = list(range(first - 1, last))

    if printer.pageOrder() == QPrinter.PageOrder.LastPageFirst:
        pages.reverse()

    copies = max(1, printer.copyCount())
    collate = printer.collateCopies()

    if copies * len(pages) > 2000:
        raise ValueError("Przekroczono limit stron wydruku.")

    printer.setCopyCount(1)
    printer.setPrintRange(QPrinter.PrintRange.AllPages)
    printer.setFromTo(0, 0)
    printer.setPageOrder(QPrinter.PageOrder.FirstPageFirst)

    if collate:
        return pages * copies

    return [
        page
        for page in pages
        for _ in range(copies)
    ]


def print_document(session, document_id, parent=None):

    session.get_master_key()

    if not QPrinterInfo.availablePrinters():
        raise RuntimeError("Brak dostepnej drukarki.")

    data = load_preview_data(session, document_id)

    extension = data["extension"]

    buffer = QBuffer()
    pdf = QPdfDocument()

    image = QImage()
    text_document = QTextDocument()

    painter = QPainter()

    printer = QPrinter(
        QPrinter.PrinterMode.HighResolution
    )

    printer.setPageSize(
        QPageSize(QPageSize.PageSizeId.A4)
    )

    printer.setResolution(300)
    printer.setFullPage(False)
    printer.setDocName("Human Assistant")

    dialog = None

    def on_locked(reason):

        if dialog is not None:
            dialog.reject()

    session.locked.connect(on_locked)

    try:

        if extension == ".pdf":

            buffer.setData(
                QByteArray(data["content"])
            )

            if not buffer.open(
                QIODevice.OpenModeFlag.ReadOnly
            ):
                raise ValueError("Blad bufora PDF.")

            pdf.load(buffer)

            if pdf.status() != QPdfDocument.Status.Ready:
                raise ValueError("Blad odczytu PDF.")

            count = pdf.pageCount()

        elif extension in (".jpg", ".jpeg", ".png"):

            with Image.open(
                BytesIO(data["content"])
            ) as original:

                converted = ImageOps.exif_transpose(
                    original
                ).convert("RGBA")

                width, height = converted.size

                raw = converted.tobytes()

                image = QImage(
                    raw,
                    width,
                    height,
                    width * 4,
                    QImage.Format.Format_RGBA8888
                ).copy()

                del raw, converted

            count = 1

        elif extension == ".docx":

            text_document.setDefaultFont(
                QFont("Sans Serif", 11)
            )

            text_document.setPlainText(
                docx_text(data["content"])
            )

            count = 1

        else:

            raise ValueError("Nieobslugiwany format.")

        if count <= 0:
            raise ValueError("Brak stron do drukowania.")

        session.get_master_key()

        dialog = QPrintDialog(printer, parent)
        dialog.setWindowTitle("Drukowanie dokumentu")

        dialog.setMinMax(1, count)
        dialog.setFromTo(1, count)

        options = QAbstractPrintDialog.PrintDialogOption

        dialog.setOption(
            options.PrintPageRange,
            extension == ".pdf" and count > 1
        )

        dialog.setOption(options.PrintSelection, False)
        dialog.setOption(options.PrintCurrentPage, False)
        dialog.setOption(options.PrintToFile, False)

        if not dialog.exec():
            return False

        session.get_master_key()

        if printer.outputFormat() != QPrinter.OutputFormat.NativeFormat:
            raise ValueError("Wybierz fizyczna drukarke.")

        if printer.outputFileName():
            raise ValueError("Drukowanie do pliku jest wylaczone.")

        if extension == ".docx":

            text_document.print_(printer)

            session.get_master_key()

            if printer.printerState() in (
                QPrinter.PrinterState.Error,
                QPrinter.PrinterState.Aborted
            ):
                raise RuntimeError("Blad drukowania.")

            return True

        pages = selected_pages(printer, count)

        session.get_master_key()

        if not painter.begin(printer):
            raise RuntimeError("Nie mozna rozpoczac drukowania.")

        for index, page in enumerate(pages):

            session.get_master_key()

            if index > 0 and not printer.newPage():
                raise RuntimeError("Blad kolejnej strony.")

            if extension == ".pdf":

                points = pdf.pagePointSize(page)

                size, limited = DocumentPdfPreview.bounded_size(
                    points.width(),
                    points.height(),
                    min(printer.resolution(), 300) / 72
                )

                rendered = pdf.render(page, size)

            else:

                rendered = image

            session.get_master_key()

            draw_image(painter, printer, rendered)

            del rendered

        session.get_master_key()

        if not painter.end():
            raise RuntimeError("Blad zakonczenia drukowania.")

        return True

    except Exception:

        if painter.isActive():
            printer.abort()

        raise

    finally:

        if painter.isActive():
            painter.end()

        session.locked.disconnect(on_locked)

        if dialog is not None:
            dialog.deleteLater()

        pdf.close()
        buffer.close()
        buffer.setData(QByteArray())

        text_document.clear()
        image = QImage()
        data.clear()
