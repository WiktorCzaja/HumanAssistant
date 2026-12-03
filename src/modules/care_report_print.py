from PySide6.QtCore import (
    QByteArray, QBuffer, QIODevice
)

from PySide6.QtGui import QPainter, QPageSize
from PySide6.QtPdf import QPdfDocument

from PySide6.QtPrintSupport import (
    QPrinter,
    QPrinterInfo,
    QPrintDialog,
    QAbstractPrintDialog
)

from modules.document_print import (
    selected_pages,
    draw_image
)

from modules.document_pdf_preview import (
    DocumentPdfPreview
)


def print_care_report(session, content, parent=None):

    session.get_master_key()

    if not isinstance(content, bytes):
        raise ValueError("Nieprawidlowy raport.")

    if not content.startswith(b"%PDF-"):
        raise ValueError("Nieprawidlowy dokument PDF.")

    if not QPrinterInfo.availablePrinters():
        raise RuntimeError("Brak dostepnej drukarki.")

    buffer = QBuffer()
    pdf = QPdfDocument()
    painter = QPainter()

    printer = QPrinter(
        QPrinter.PrinterMode.HighResolution
    )

    printer.setPageSize(
        QPageSize(QPageSize.PageSizeId.A4)
    )

    printer.setResolution(300)
    printer.setFullPage(False)
    printer.setDocName("Human Assistant - Raport opieki")

    dialog = None

    def on_locked(reason):

        if dialog is not None:
            dialog.reject()

        if painter.isActive():
            printer.abort()

    session.locked.connect(on_locked)

    try:

        buffer.setData(QByteArray(content))

        if not buffer.open(
            QIODevice.OpenModeFlag.ReadOnly
        ):
            raise RuntimeError("Blad bufora PDF.")

        pdf.load(buffer)

        if pdf.status() != QPdfDocument.Status.Ready:
            raise RuntimeError("Blad odczytu PDF.")

        count = pdf.pageCount()

        if count <= 0:
            raise ValueError("Brak stron raportu.")

        session.get_master_key()

        dialog = QPrintDialog(printer, parent)
        dialog.setWindowTitle("Drukowanie raportu opieki")
        dialog.setMinMax(1, count)
        dialog.setFromTo(1, count)

        options = QAbstractPrintDialog.PrintDialogOption

        dialog.setOption(
            options.PrintPageRange,
            count > 1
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

        pages = selected_pages(printer, count)

        session.get_master_key()

        if not painter.begin(printer):
            raise RuntimeError("Blad rozpoczecia drukowania.")

        for index, page in enumerate(pages):

            session.get_master_key()

            if index > 0 and not printer.newPage():
                raise RuntimeError("Blad kolejnej strony.")

            points = pdf.pagePointSize(page)

            size, limited = DocumentPdfPreview.bounded_size(
                points.width(),
                points.height(),
                min(printer.resolution(), 300) / 72
            )

            rendered = pdf.render(page, size)

            session.get_master_key()

            draw_image(painter, printer, rendered)

            del rendered

        session.get_master_key()

        if not painter.end():
            raise RuntimeError("Blad zakonczenia drukowania.")

        if printer.printerState() in (
            QPrinter.PrinterState.Error,
            QPrinter.PrinterState.Aborted
        ):
            raise RuntimeError("Blad drukowania.")

        return True

    except Exception:

        if painter.isActive():
            printer.abort()

        raise

    finally:

        if painter.isActive():
            painter.end()

        try:
            session.locked.disconnect(on_locked)
        except (RuntimeError, TypeError):
            pass

        if dialog is not None:
            dialog.deleteLater()

        pdf.close()
        buffer.close()
        buffer.setData(QByteArray())
