from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget
)

from modules.document_preview_data import load_preview_data
from modules.document_pdf_preview import DocumentPdfPreview
from modules.document_image_preview import DocumentImagePreview
from modules.document_docx_preview import DocumentDocxPreview


class DocumentPreviewDialog(QDialog):

    def __init__(self, session, document_id, parent=None):

        super().__init__(parent)

        self.session = session
        self.document_id = document_id
        self.loaded = False

        self.setWindowTitle("Podgląd dokumentu")
        self.resize(1250, 850)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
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

        self.title_label = QLabel("Podgląd dokumentu")
        self.title_label.setObjectName("title")

        self.title_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.title_label.setWordWrap(True)

        layout.addWidget(self.title_label)

        self.info_label = QLabel("")

        self.info_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.info_label.setWordWrap(True)

        layout.addWidget(self.info_label)

        self.stack = QStackedWidget()

        self.empty_label = QLabel(
            "Brak dokumentu do wyświetlenia."
        )

        self.empty_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.pdf_preview = DocumentPdfPreview()
        self.image_preview = DocumentImagePreview()
        self.docx_preview = DocumentDocxPreview()

        self.stack.addWidget(self.empty_label)
        self.stack.addWidget(self.pdf_preview)
        self.stack.addWidget(self.image_preview)
        self.stack.addWidget(self.docx_preview)

        self.stack.setMinimumHeight(300)
        layout.addWidget(self.stack, 1)

        self.status_label = QLabel("")

        self.status_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        buttons = QHBoxLayout()

        buttons.addStretch()

        self.close_button = QPushButton("Zamknij")
        self.close_button.setMinimumHeight(52)

        self.close_button.clicked.connect(self.reject)

        buttons.addWidget(self.close_button)

        layout.addLayout(buttons)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)


    def load_document(self):

        self.clear_content()

        try:

            data = load_preview_data(
                self.session,
                self.document_id
            )

            self.session.get_master_key()

            extension = data["extension"]
            metadata = data["metadata"]

            if extension == ".pdf":

                self.pdf_preview.load_content(
                    data["content"]
                )

                widget = self.pdf_preview

            elif extension in (
                ".jpg", ".jpeg", ".png"
            ):

                self.image_preview.load_content(
                    data["content"], extension
                )

                widget = self.image_preview

            elif extension == ".docx":

                self.docx_preview.load_content(
                    data["content"]
                )

                widget = self.docx_preview

            else:

                raise ValueError(
                    "Nieobslugiwany format."
                )

            self.session.get_master_key()

            self.title_label.setText(
                metadata["title"]
            )

            self.info_label.setText(
                f"Format: {extension.lstrip('.').upper()}  |  "
                f"Data: {metadata['document_date']}"
            )

            self.stack.setCurrentWidget(widget)

            if extension == ".docx":

                self.status_label.setText(
                    "Podgląd tekstowy. "
                    "Oryginalne formatowanie i obrazy "
                    "nie są wyświetlane."
                )

            else:

                self.status_label.setText(
                    "Dokument otwarty w trybie podglądu."
                )

            self.loaded = True

            return True

        except Exception:

            self.clear_content()

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się wyświetlić dokumentu."
                )

            return False


    def clear_content(self):

        self.stack.setCurrentWidget(
            self.empty_label
        )

        self.pdf_preview.clear_content()
        self.image_preview.clear_content()
        self.docx_preview.clear_content()

        self.title_label.setText(
            "Podgląd dokumentu"
        )

        self.info_label.clear()
        self.status_label.clear()

        self.loaded = False


    def on_locked(self, reason):

        self.clear_content()

        self.document_id = None

        self.reject()


    def cleanup(self, *args):

        self.clear_content()

        self.document_id = None

        try:

            self.session.locked.disconnect(
                self.on_locked
            )

        except (RuntimeError, TypeError):

            pass
