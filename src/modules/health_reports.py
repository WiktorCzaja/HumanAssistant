from datetime import date
from pathlib import Path
import os
import shutil
import tempfile
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, QDate, QLocale, QPointF, QSize, QRectF
from PySide6.QtGui import QPainter, QPageSize
from PySide6.QtPrintSupport import (
    QPrinter, QPrinterInfo, QPrintDialog, QAbstractPrintDialog
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QFileDialog,
    QDateEdit,
    QComboBox,
    QCheckBox,
    QGroupBox,
    QMessageBox,
    QWidget,
    QApplication
)

from modules.safe_file import protect_file, publish_file
from modules.health_report_repository import get_report_data
from modules.health_report_pdf import (
    REPORT_SECTIONS,
    generate_health_pdf
)


class HealthReportsDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.setWindowTitle("Raporty zdrowotne")
        self.resize(1250, 850)
        self.setMinimumSize(320, 240)

        self.temp_directory = TemporaryDirectory(
            prefix="human_assistant_report_"
        )

        self.preview_path = (
            Path(self.temp_directory.name) / "podglad.pdf"
        )

        from PySide6.QtCore import QBuffer
        self.document = QPdfDocument(self)
        self._preview_buffers = []
        self.document.statusChanged.connect(self._release_preview_buffers)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Raporty zdrowotne")
        title.setObjectName("title")
        layout.addWidget(title)

        content = QHBoxLayout()
        content.setSpacing(16)

        settings = QWidget()
        settings.setMaximumWidth(420)

        panel = QVBoxLayout(settings)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(12)

        panel.addWidget(
            QLabel("Imię i nazwisko (opcjonalnie)")
        )

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(150)
        self.name_input.setPlaceholderText(
            "Wprowadź imię i nazwisko"
        )
        self.name_input.setMinimumHeight(40)

        panel.addWidget(self.name_input)

        panel.addWidget(QLabel("Okres raportu"))

        self.period_input = QComboBox()

        for label, days in [
            ("Ostatnie 7 dni", 7),
            ("Ostatnie 30 dni", 30),
            ("Ostatnie 90 dni", 90),
            ("Własny zakres", None)
        ]:
            self.period_input.addItem(label, days)

        self.period_input.setCurrentIndex(1)
        self.period_input.setMinimumHeight(40)

        panel.addWidget(self.period_input)

        self.start_input = QDateEdit()
        self.end_input = QDateEdit()

        for field in [self.start_input, self.end_input]:

            field.setCalendarPopup(True)
            field.setDisplayFormat("dd.MM.yyyy")
            field.setLocale(
                QLocale(
                    QLocale.Language.Polish,
                    QLocale.Country.Poland
                )
            )
            field.setMaximumDate(QDate.currentDate())
            field.setMinimumHeight(40)

        panel.addWidget(QLabel("Data początkowa"))
        panel.addWidget(self.start_input)

        panel.addWidget(QLabel("Data końcowa"))
        panel.addWidget(self.end_input)

        sections_group = QGroupBox("Zawartość raportu")
        sections_layout = QVBoxLayout(sections_group)

        self.section_checks = {}

        for key, label in REPORT_SECTIONS.items():

            checkbox = QCheckBox(label)
            checkbox.setChecked(True)

            self.section_checks[key] = checkbox
            sections_layout.addWidget(checkbox)

        panel.addWidget(sections_group)

        self.generate_button = QPushButton("Generuj raport")
        self.generate_button.setMinimumHeight(55)
        self.generate_button.clicked.connect(self.generate_report)

        panel.addWidget(self.generate_button)

        info = QLabel(
            "Raport jest generowany lokalnie. "
            "Dokument PDF nie jest szyfrowany."
        )

        info.setWordWrap(True)
        panel.addWidget(info)

        panel.addStretch()

        content.addWidget(settings)

        self.preview = QPdfView(self)
        self.preview.setDocument(self.document)

        self.preview.setPageMode(
            QPdfView.PageMode.MultiPage
        )

        self.preview.setZoomMode(
            QPdfView.ZoomMode.FitToWidth
        )

        self.preview.setStyleSheet(
            "background-color: #dce8e4;"
            "border: 2px solid #b8d0c8;"
            "border-radius: 8px;"
        )

        preview_panel = QVBoxLayout()
        preview_panel.setSpacing(8)

        navigation = QHBoxLayout()

        self.first_button = QPushButton("<<")
        self.previous_button = QPushButton("<")
        self.next_button = QPushButton(">")
        self.last_button = QPushButton(">>")

        self.page_label = QLabel("Strona 0 z 0")
        self.page_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.first_button.setToolTip("Pierwsza strona")
        self.previous_button.setToolTip("Poprzednia strona")
        self.next_button.setToolTip("Następna strona")
        self.last_button.setToolTip("Ostatnia strona")

        self.navigation_buttons = [
            self.first_button,
            self.previous_button,
            self.next_button,
            self.last_button
        ]

        for button in self.navigation_buttons:
            button.setMinimumHeight(40)
            button.setMinimumWidth(45)
            button.setEnabled(False)

        navigation.addWidget(self.first_button)
        navigation.addWidget(self.previous_button)
        navigation.addWidget(self.page_label, 1)
        navigation.addWidget(self.next_button)
        navigation.addWidget(self.last_button)

        preview_panel.addLayout(navigation)

        zoom_layout = QHBoxLayout()

        zoom_layout.addWidget(QLabel("Powiększenie:"))

        self.zoom_input = QComboBox()

        self.zoom_input.addItem("Dopasuj szerokość", "width")
        self.zoom_input.addItem("Dopasuj stronę", "page")

        for percent in [50, 75, 100, 125, 150, 175, 200, 250]:
            self.zoom_input.addItem(
                f"{percent}%", percent / 100
            )

        self.zoom_input.setMinimumHeight(40)
        self.zoom_input.setEnabled(False)

        zoom_layout.addWidget(self.zoom_input, 1)

        preview_panel.addLayout(zoom_layout)
        self.preview.setMinimumSize(320, 300)
        preview_panel.addWidget(self.preview, 1)

        content.addLayout(preview_panel, 1)

        self.navigator = self.preview.pageNavigator()

        self.first_button.clicked.connect(
            lambda: self.go_to_page(0)
        )

        self.previous_button.clicked.connect(
            lambda: self.go_to_page(
                self.navigator.currentPage() - 1
            )
        )

        self.next_button.clicked.connect(
            lambda: self.go_to_page(
                self.navigator.currentPage() + 1
            )
        )

        self.last_button.clicked.connect(
            lambda: self.go_to_page(
                self.document.pageCount() - 1
            )
        )

        self.navigator.currentPageChanged.connect(
            self.update_navigation
        )

        self.document.pageCountChanged.connect(
            self.update_navigation
        )

        self.document.statusChanged.connect(
            self.update_navigation
        )

        self.zoom_input.currentIndexChanged.connect(
            self.change_zoom
        )

        layout.addLayout(content, 1)

        self.status_label = QLabel(
            "Wybierz ustawienia i wygeneruj raport."
        )

        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Zapisz PDF")
        self.print_button = QPushButton("Drukuj")
        back_button = QPushButton("Powrót")

        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self.save_report)
        self.print_button.setEnabled(False)
        self.print_button.clicked.connect(self.print_report)

        back_button.clicked.connect(self.accept)

        for button in [
            self.save_button,
            self.print_button,
            back_button
        ]:
            button.setMinimumHeight(55)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        self.period_input.currentIndexChanged.connect(
            self.update_period
        )

        self.update_period()

        self.name_input.textChanged.connect(
            self.invalidate_report
        )

        self.period_input.currentIndexChanged.connect(
            self.invalidate_report
        )

        self.start_input.dateChanged.connect(
            self.invalidate_report
        )

        self.end_input.dateChanged.connect(
            self.invalidate_report
        )

        for checkbox in self.section_checks.values():

            checkbox.toggled.connect(
                self.invalidate_report
            )

        self.finished.connect(self.cleanup)

    def go_to_page(self, page):

        if self.document.status() != QPdfDocument.Status.Ready:
            return

        count = self.document.pageCount()

        if count <= 0:
            return

        page = max(0, min(page, count - 1))

        self.navigator.jump(
            page, QPointF(0, 0)
        )

        self.update_navigation()

    def update_navigation(self, *args):

        ready = (
            self.document.status()
            == QPdfDocument.Status.Ready
        )

        count = self.document.pageCount() if ready else 0

        page = (
            max(0, min(
                self.navigator.currentPage(),
                count - 1
            ))
            if count else 0
        )

        self.page_label.setText(
            f"Strona {page + 1 if count else 0} z {count}"
        )

        self.first_button.setEnabled(count > 0 and page > 0)
        self.previous_button.setEnabled(count > 0 and page > 0)

        self.next_button.setEnabled(
            count > 0 and page < count - 1
        )

        self.last_button.setEnabled(
            count > 0 and page < count - 1
        )

        self.zoom_input.setEnabled(count > 0)

    def change_zoom(self, *args):

        mode = self.zoom_input.currentData()

        if mode == "width":

            self.preview.setZoomMode(
                QPdfView.ZoomMode.FitToWidth
            )

        elif mode == "page":

            self.preview.setZoomMode(
                QPdfView.ZoomMode.FitInView
            )

        else:

            self.preview.setZoomMode(
                QPdfView.ZoomMode.Custom
            )

            self.preview.setZoomFactor(float(mode))

    def update_period(self):

        days = self.period_input.currentData()
        custom = days is None

        self.start_input.setEnabled(custom)
        self.end_input.setEnabled(custom)

        if not custom:

            today = QDate.currentDate()

            self.start_input.setDate(
                today.addDays(-(days - 1))
            )

            self.end_input.setDate(today)

    def invalidate_report(self, *args):

        had_report = (
            self.document.status() == QPdfDocument.Status.Ready
            or self.preview_path.exists()
        )

        self.save_button.setEnabled(False)
        self.print_button.setEnabled(False)

        self.document.close()
        self.update_navigation()

        try:

            self.preview_path.unlink(missing_ok=True)

        except OSError:

            self.status_label.setText(
                "Podgląd został unieważniony. "
                "Nie udało się usunąć pliku tymczasowego."
            )

            return

        if had_report:

            self.status_label.setText(
                "Ustawienia raportu zostały zmienione. "
                "Wygeneruj raport ponownie."
            )

    def generate_report(self):

        self.invalidate_report()


        selected = [
            key
            for key, checkbox in self.section_checks.items()
            if checkbox.isChecked()
        ]

        if not selected:

            QMessageBox.warning(
                self,
                "Raport zdrowotny",
                "Wybierz przynajmniej jedną sekcję."
            )

            return

        start = self.start_input.date().toString(
            "yyyy-MM-dd"
        )

        end = self.end_input.date().toString(
            "yyyy-MM-dd"
        )

        self.save_button.setEnabled(False)
        self.print_button.setEnabled(False)
        self.generate_button.setEnabled(False)
        self.status_label.setText("Generowanie raportu...")

        QApplication.setOverrideCursor(
            Qt.CursorShape.WaitCursor
        )

        try:

            data = get_report_data(start, end)

            self.document.close()

            generate_health_pdf(
                data,
                self.preview_path,
                patient_name=self.name_input.text(),
                sections=selected
            )

            from PySide6.QtCore import QBuffer, QIODevice
            # Keep each device alive until Qt has released the document.
            buffer = QBuffer(self.document)
            buffer.setData(self.preview_path.read_bytes())
            if not buffer.open(QIODevice.OpenModeFlag.ReadOnly):
                raise RuntimeError('PDF buffer open failed')
            self._preview_buffers.append(buffer)
            self.document.load(buffer)

            if self.document.status() != QPdfDocument.Status.Ready:

                raise RuntimeError(
                    "Nie można otworzyć podglądu PDF."
                )

            self.save_button.setEnabled(True)
            self.print_button.setEnabled(True)
            self.change_zoom()
            self.go_to_page(0)
            self.update_navigation()

            self.status_label.setText(
                "Raport wygenerowany. Liczba stron: "
                + str(self.document.pageCount())
            )

        except Exception as error:

            self.invalidate_report()

            self.status_label.setText(
                "Nie udało się wygenerować raportu."
            )

            QMessageBox.warning(
                self,
                "Błąd raportu",
                str(error)
            )

        finally:

            QApplication.restoreOverrideCursor()
            self.generate_button.setEnabled(True)

    def save_report(self):

        if (
            self.document.status() != QPdfDocument.Status.Ready
            or not self.preview_path.is_file()
        ):
            QMessageBox.warning(
                self,
                "Zapis raportu",
                "Najpierw wygeneruj raport."
            )
            return

        answer = QMessageBox.question(
            self,
            "Ochrona danych",
            "Raport zawiera dane zdrowotne. "
            "Zapisany dokument PDF nie będzie szyfrowany. "
            "Czy chcesz kontynuować?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        dialog = QFileDialog(self)

        dialog.setWindowTitle("Zapisz raport zdrowotny")

        dialog.setOption(
            QFileDialog.Option.DontUseNativeDialog,
            True
        )

        dialog.setOption(
            QFileDialog.Option.DontConfirmOverwrite,
            True
        )

        dialog.setAcceptMode(
            QFileDialog.AcceptMode.AcceptSave
        )

        dialog.setNameFilter("Dokument PDF (*.pdf)")
        dialog.setDefaultSuffix("pdf")
        dialog.setDirectory(str(Path.home()))

        dialog.selectFile(
            "raport_zdrowotny_"
            + date.today().isoformat()
            + ".pdf"
        )

        dialog.setLabelText(
            QFileDialog.DialogLabel.FileName,
            "Nazwa pliku:"
        )

        dialog.setLabelText(
            QFileDialog.DialogLabel.FileType,
            "Typ pliku:"
        )

        dialog.setLabelText(
            QFileDialog.DialogLabel.Accept,
            "Zapisz"
        )

        dialog.setLabelText(
            QFileDialog.DialogLabel.Reject,
            "Anuluj"
        )

        if not dialog.exec():
            return

        target = Path(dialog.selectedFiles()[0])

        if target.suffix.lower() != ".pdf":
            target = target.with_name(
                target.name + ".pdf"
            )

        if target.resolve() == self.preview_path.resolve():

            QMessageBox.warning(
                self,
                "Zapis raportu",
                "Wybierz inny plik docelowy."
            )

            return

        if target.is_symlink():

            QMessageBox.warning(
                self,
                "Zapis raportu",
                "Wybierz zwykły plik docelowy."
            )

            return

        overwrite = target.exists()

        if overwrite:

            question = QMessageBox(self)

            question.setWindowTitle("Nadpisanie raportu")

            question.setTextFormat(
                Qt.TextFormat.PlainText
            )

            question.setText(
                "Plik już istnieje. Czy go nadpisać?"
            )

            question.setInformativeText(str(target))

            question.setIcon(
                QMessageBox.Icon.Question
            )

            yes = question.addButton(
                "Tak", QMessageBox.ButtonRole.YesRole
            )

            no = question.addButton(
                "Nie", QMessageBox.ButtonRole.NoRole
            )

            question.setDefaultButton(no)
            question.setEscapeButton(no)

            question.exec()

            if question.clickedButton() != yes:
                return

        temporary = None

        try:

            fd, name = tempfile.mkstemp(
                prefix=".human_assistant_export_",
                suffix=".pdf",
                dir=target.parent
            )

            temporary = Path(name)

            with os.fdopen(fd, "wb") as destination:

                protect_file(destination)

                with self.preview_path.open("rb") as source:

                    if source.read(5) != b"%PDF-":
                        raise ValueError(
                            "Nieprawidłowy dokument PDF."
                        )

                    source.seek(0)

                    shutil.copyfileobj(
                        source, destination
                    )

                destination.flush()
                os.fsync(destination.fileno())

            if overwrite:
                os.replace(temporary, target)
            else:
                publish_file(temporary, target)

            self.status_label.setText(
                "Raport zapisany: " + str(target)
            )

            QMessageBox.information(
                self,
                "Zapis raportu",
                "Raport PDF został zapisany."
            )

        except Exception as error:

            QMessageBox.warning(
                self,
                "Błąd zapisu",
                str(error)
            )

        finally:

            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def print_report(self):

        if (
            self.document.status() != QPdfDocument.Status.Ready
            or self.document.pageCount() <= 0
        ):
            QMessageBox.warning(
                self,
                "Drukowanie raportu",
                "Najpierw wygeneruj raport."
            )
            return

        if not QPrinterInfo.availablePrinters():

            QMessageBox.warning(
                self,
                "Drukowanie raportu",
                "Nie wykryto dostępnej drukarki. "
                "Możesz zapisać raport jako PDF."
            )

            return

        count = self.document.pageCount()

        printer = QPrinter(
            QPrinter.PrinterMode.HighResolution
        )

        printer.setPageSize(
            QPageSize(QPageSize.PageSizeId.A4)
        )

        printer.setResolution(300)
        printer.setDocName("Human Assistant - Raport zdrowotny")

        dialog = QPrintDialog(printer, self)

        dialog.setWindowTitle("Drukowanie raportu")
        dialog.setMinMax(1, count)
        dialog.setFromTo(1, count)

        dialog.setOption(
            QAbstractPrintDialog.PrintDialogOption.PrintPageRange,
            True
        )

        dialog.setOption(
            QAbstractPrintDialog.PrintDialogOption.PrintSelection,
            False
        )

        dialog.setOption(
            QAbstractPrintDialog.PrintDialogOption.PrintCurrentPage,
            False
        )

        dialog.setOption(
            QAbstractPrintDialog.PrintDialogOption.PrintToFile,
            False
        )

        if not dialog.exec():
            return

        first = 0
        last = count - 1

        if (
            printer.printRange()
            == QPrinter.PrintRange.PageRange
        ):
            first = max(0, printer.fromPage() - 1)
            last = min(count - 1, printer.toPage() - 1)

        if first > last:

            QMessageBox.warning(
                self,
                "Drukowanie raportu",
                "Nieprawidłowy zakres stron."
            )

            return

        pages = list(range(first, last + 1))

        if (
            printer.pageOrder()
            == QPrinter.PageOrder.LastPageFirst
        ):
            pages.reverse()

        copies = max(1, printer.copyCount())
        collate = printer.collateCopies()

        printer.setPrintRange(QPrinter.PrintRange.AllPages)
        printer.setFromTo(0, 0)
        printer.setPageOrder(QPrinter.PageOrder.FirstPageFirst)

        if not printer.supportsMultipleCopies():

            printer.setCopyCount(1)

            if collate:
                pages = pages * copies
            else:
                pages = [
                    page
                    for page in pages
                    for _ in range(copies)
                ]

        painter = QPainter()

        self.print_button.setEnabled(False)

        QApplication.setOverrideCursor(
            Qt.CursorShape.WaitCursor
        )

        try:

            if not painter.begin(printer):
                raise RuntimeError(
                    "Nie można rozpocząć drukowania."
                )

            for index, page in enumerate(pages):

                if index > 0 and not printer.newPage():
                    raise RuntimeError(
                        "Nie można utworzyć kolejnej strony."
                    )

                size = self.document.pagePointSize(page)

                image = self.document.render(
                    page,
                    QSize(
                        round(size.width() * 300 / 72),
                        round(size.height() * 300 / 72)
                    )
                )

                if image.isNull():
                    raise RuntimeError(
                        "Nie można przygotować strony do druku."
                    )

                area = printer.pageLayout().paintRectPixels(
                    printer.resolution()
                )

                scale = min(
                    area.width() / image.width(),
                    area.height() / image.height()
                )

                width = image.width() * scale
                height = image.height() * scale

                rect = QRectF(
                    (area.width() - width) / 2,
                    (area.height() - height) / 2,
                    width,
                    height
                )

                painter.drawImage(rect, image)

            if not painter.end():
                raise RuntimeError(
                    "Nie udało się zakończyć drukowania."
                )

            self.status_label.setText(
                "Raport przekazany do drukowania."
            )

        except Exception as error:

            printer.abort()

            self.status_label.setText(
                "Wystąpił błąd drukowania."
            )

            QMessageBox.warning(
                self,
                "Błąd drukowania",
                str(error)
            )

        finally:

            if painter.isActive():
                painter.end()

            QApplication.restoreOverrideCursor()

            self.print_button.setEnabled(True)

    def _release_preview_buffers(self, status):
        if status == QPdfDocument.Status.Null:
            for buffer in self._preview_buffers:
                buffer.close()
                buffer.deleteLater()
            self._preview_buffers.clear()

    def cleanup(self, *args):
        self.document.close()
        self.temp_directory.cleanup()
