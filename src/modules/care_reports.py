from PySide6.QtCore import (
    Qt, QDate, QByteArray, QBuffer, QIODevice
)

from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QDateEdit,
    QMessageBox,
    QFileDialog
)

from modules.care_report_export import export_care_report
from modules.care_report_print import print_care_report

from modules.care_report_repository import (
    CARE_REPORT_TYPES,
    get_care_report_data
)

from modules.care_report_pdf import (
    generate_care_report_pdf
)


class CareReportsDialog(QDialog):

    def __init__(self, session, profile_id, parent=None):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.pdf_content = None

        self.setWindowTitle("Raporty opieki")
        self.resize(1250, 850)

        self.buffer = QBuffer(self)
        self.document = QPdfDocument(self)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Raporty opieki")
        title.setObjectName("title")
        layout.addWidget(title)

        settings = QHBoxLayout()

        self.report_type = QComboBox()

        for value, label in CARE_REPORT_TYPES.items():
            self.report_type.addItem(label, value)

        settings.addWidget(QLabel("Rodzaj raportu"))
        settings.addWidget(self.report_type, 1)

        today = QDate.currentDate()

        self.start_date = QDateEdit(today)
        self.end_date = QDateEdit(today)

        for widget in (
            self.start_date,
            self.end_date
        ):
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("dd.MM.yyyy")
            widget.setMaximumDate(today)
            widget.setMinimumHeight(40)

        settings.addWidget(QLabel("Od"))
        settings.addWidget(self.start_date)
        settings.addWidget(QLabel("Do"))
        settings.addWidget(self.end_date)

        layout.addLayout(settings)

        self.generate_button = QPushButton(
            "Generuj raport"
        )

        layout.addWidget(self.generate_button)

        navigation = QHBoxLayout()

        self.previous_button = QPushButton(
            "Poprzednia strona"
        )

        self.next_button = QPushButton(
            "Następna strona"
        )

        self.page_label = QLabel("0 / 0")
        self.page_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        navigation.addWidget(self.previous_button)
        navigation.addWidget(self.page_label, 1)
        navigation.addWidget(self.next_button)

        self.zoom_input = QComboBox()

        for label, value in [
            ("Cała strona", "fit"),
            ("Dopasuj szerokość", "width"),
            ("75%", 0.75),
            ("100%", 1.0),
            ("125%", 1.25),
            ("150%", 1.5),
            ("200%", 2.0)
        ]:
            self.zoom_input.addItem(label, value)

        navigation.addWidget(QLabel("Powiększenie"))
        navigation.addWidget(self.zoom_input)

        layout.addLayout(navigation)

        self.view = QPdfView(self)

        self.view.setDocument(self.document)

        self.view.setPageMode(
            QPdfView.PageMode.SinglePage
        )

        self.view.setZoomMode(
            QPdfView.ZoomMode.FitInView
        )

        self.view.setMinimumSize(320, 300)
        layout.addWidget(self.view, 1)

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Zapisz PDF")
        self.print_button = QPushButton("Drukuj")
        self.back_button = QPushButton("Powrót")

        for button in (
            self.save_button,
            self.print_button,
            self.back_button
        ):
            button.setMinimumHeight(55)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        self.status_label = QLabel(
            "Wybierz rodzaj raportu."
        )

        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.save_button.setEnabled(False)
        self.print_button.setEnabled(False)

        self.generate_button.clicked.connect(
            self.generate_report
        )

        self.previous_button.clicked.connect(
            lambda: self.change_page(-1)
        )

        self.next_button.clicked.connect(
            lambda: self.change_page(1)
        )

        self.save_button.clicked.connect(
            self.save_report
        )

        self.print_button.clicked.connect(
            self.print_report
        )

        self.back_button.clicked.connect(self.reject)

        self.report_type.currentIndexChanged.connect(
            self.update_period
        )

        self.start_date.dateChanged.connect(
            self.update_period
        )

        self.end_date.dateChanged.connect(
            self.invalidate_report
        )

        self.view.pageNavigator().currentPageChanged.connect(
            self.update_navigation
        )

        self.zoom_input.currentIndexChanged.connect(
            self.change_zoom
        )

        self._cleaned_up = False

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.update_period()
        self.update_navigation()

        if not self.session.is_unlocked():
            self.on_locked("Sejf jest zablokowany.")

    def update_period(self, *args):

        daily = self.report_type.currentData() == "daily"

        self.end_date.setEnabled(not daily)

        if daily:
            self.end_date.setDate(
                self.start_date.date()
            )

        self.invalidate_report()

    def invalidate_report(self, *args):

        self.clear_report()

        self.status_label.setText(
            "Wygeneruj raport dla wybranego okresu."
        )

    def clear_report(self):

        self.document.close()
        self.buffer.close()
        self.buffer.setData(QByteArray())

        self.pdf_content = None

        self.save_button.setEnabled(False)
        self.print_button.setEnabled(False)

        self.update_navigation()

    def generate_report(self):

        self.clear_report()

        try:

            key = self.session.get_master_key()

            data = get_care_report_data(
                self.profile_id,
                key,
                self.report_type.currentData(),
                self.start_date.date().toPython(),
                self.end_date.date().toPython()
            )

            del key

            self.session.get_master_key()

            content = generate_care_report_pdf(data)

            del data

            self.session.get_master_key()

            self.buffer.setData(QByteArray(content))

            if not self.buffer.open(
                QIODevice.OpenModeFlag.ReadOnly
            ):
                raise RuntimeError("Blad bufora.")

            self.document.load(self.buffer)

            if self.document.status() != QPdfDocument.Status.Ready:
                raise RuntimeError("Blad dokumentu.")

            self.session.get_master_key()

            self.pdf_content = content
            self.save_button.setEnabled(True)
            self.print_button.setEnabled(True)

            self.view.pageNavigator().jump(
                0, self.view.pageNavigator().currentLocation()
            )

            self.update_navigation()

            self.status_label.setText(
                f"Raport gotowy. "
                f"Liczba stron: {self.document.pageCount()}"
            )

        except Exception:

            self.clear_report()

            if self.session.is_unlocked():

                QMessageBox.warning(
                    self,
                    "Raporty opieki",
                    "Nie udało się wygenerować raportu. "
                    "Sprawdź zakres dat."
                )

    def save_report(self):

        if self.pdf_content is None:
            return

        try:

            self.session.get_master_key()

            answer = QMessageBox.warning(
                self,
                "Poufność dokumentu",
                "Raport zawiera dane poufne.\n\n"
                "Zapisany plik PDF nie będzie szyfrowany.\n"
                "Czy chcesz kontynuować?",
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if answer != QMessageBox.StandardButton.Yes:
                return

            self.session.get_master_key()

            filename, _ = QFileDialog.getSaveFileName(
                self,
                "Zapisz raport opieki",
                "Raport_opieki.pdf",
                "Dokument PDF (*.pdf)"
            )

            if not filename:
                return

            self.session.get_master_key()

            if not filename.lower().endswith(".pdf"):
                filename += ".pdf"

            export_care_report(
                self.session,
                self.pdf_content,
                filename
            )

            self.status_label.setText(
                "Raport zapisany pomyślnie."
            )

        except FileExistsError:

            QMessageBox.warning(
                self,
                "Zapis raportu",
                "Plik już istnieje. Wybierz inną nazwę."
            )

        except Exception:

            if self.session.is_unlocked():

                QMessageBox.warning(
                    self,
                    "Zapis raportu",
                    "Nie udało się zapisać raportu."
                )

    def print_report(self):

        if self.pdf_content is None:
            return

        try:

            self.session.get_master_key()

            answer = QMessageBox.warning(
                self,
                "Poufność wydruku",
                "Raport zawiera dane poufne.\n\n"
                "Upewnij się, że wybrana drukarka "
                "jest bezpieczna.\n"
                "Czy chcesz kontynuować?",
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if answer != QMessageBox.StandardButton.Yes:
                return

            self.session.get_master_key()

            printed = print_care_report(
                self.session,
                self.pdf_content,
                self
            )

            if printed and self.session.is_unlocked():

                self.status_label.setText(
                    "Raport przekazany do drukowania."
                )

        except Exception:

            if self.session.is_unlocked():

                QMessageBox.warning(
                    self,
                    "Drukowanie raportu",
                    "Nie udało się wydrukować raportu. "
                    "Sprawdź drukarkę i kolejkę wydruku."
                )

    def change_zoom(self, *args):

        value = self.zoom_input.currentData()

        if value == "fit":

            self.view.setZoomMode(
                QPdfView.ZoomMode.FitInView
            )

        elif value == "width":

            self.view.setZoomMode(
                QPdfView.ZoomMode.FitToWidth
            )

        else:

            self.view.setZoomMode(
                QPdfView.ZoomMode.Custom
            )

            self.view.setZoomFactor(float(value))

    def change_page(self, direction):

        if not self.session.is_unlocked():
            return

        navigator = self.view.pageNavigator()

        page = navigator.currentPage() + direction

        if 0 <= page < self.document.pageCount():

            navigator.jump(
                page, navigator.currentLocation()
            )

    def update_navigation(self, *args):

        count = self.document.pageCount()

        page = self.view.pageNavigator().currentPage()

        self.page_label.setText(
            f"{page + 1 if count else 0} / {count}"
        )

        self.previous_button.setEnabled(
            count > 0 and page > 0
        )

        self.next_button.setEnabled(
            count > 0 and page < count - 1
        )

    def on_locked(self, reason):

        self.clear_report()

        self.zoom_input.setEnabled(False)
        self.generate_button.setEnabled(False)
        self.report_type.setEnabled(False)
        self.start_date.setEnabled(False)
        self.end_date.setEnabled(False)

        self.status_label.setText(reason)

        self.reject()

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True

        self.clear_report()

        try:
            self.session.locked.disconnect(
                self.on_locked
            )
        except (RuntimeError, TypeError):
            pass
