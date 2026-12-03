from io import BytesIO

from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QTextBrowser
)

from modules.document_import import validate_docx


class DocumentDocxPreview(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()

        self.info_label = QLabel("Brak dokumentu")

        self.zoom_input = QComboBox()

        for size in (10, 12, 14, 16, 18, 20, 24, 28):

            self.zoom_input.addItem(
                f"{size} pkt", size
            )

        self.zoom_input.setCurrentIndex(
            self.zoom_input.findData(14)
        )

        toolbar.addWidget(self.info_label)
        toolbar.addStretch()
        toolbar.addWidget(QLabel("Wielkość tekstu:"))
        toolbar.addWidget(self.zoom_input)

        layout.addLayout(toolbar)

        self.browser = QTextBrowser()

        self.browser.setReadOnly(True)
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.setUndoRedoEnabled(False)

        self.browser.setStyleSheet(
            "background: white; color: #20352f;"
        )

        layout.addWidget(self.browser, 1)

        self.zoom_input.currentIndexChanged.connect(
            self.change_zoom
        )

        self.change_zoom()
        self.zoom_input.setEnabled(False)


    def load_content(self, content):

        self.clear_content()

        try:

            details = validate_docx(content)

            document = Document(BytesIO(content))

            lines = []
            total_chars = 0

            for block in document.iter_inner_content():

                if isinstance(block, Paragraph):

                    text = block.text

                elif isinstance(block, Table):

                    rows = []

                    for row in block.rows:

                        rows.append(
                            " | ".join(
                                cell.text
                                for cell in row.cells
                            )
                        )

                    text = chr(10).join(rows)

                else:

                    continue

                total_chars += len(text) + 2

                if total_chars > 1000000:

                    raise ValueError(
                        "Dokument jest zbyt obszerny do podgladu."
                    )

                lines.append(text)

            text = (chr(10) * 2).join(lines)

            if not text.strip():

                text = "Dokument nie zawiera tekstu do wyswietlenia."

            self.browser.setPlainText(text)

            self.info_label.setText(
                f"Akapity: {details['paragraphs']}  |  "
                f"Tabele: {details['tables']}"
            )

            self.zoom_input.setEnabled(True)

            self.change_zoom()

            scrollbar = self.browser.verticalScrollBar()
            scrollbar.setValue(0)

        except Exception:

            self.clear_content()
            raise


    def change_zoom(self, *args):

        size = self.zoom_input.currentData()

        if size is None:
            return

        font = self.browser.document().defaultFont()

        font.setPointSize(int(size))

        self.browser.document().setDefaultFont(font)
        self.browser.setFont(font)


    def clear_content(self):

        self.browser.setPlainText("")
        self.browser.document().clearUndoRedoStacks()

        self.info_label.setText("Brak dokumentu")

        self.zoom_input.setCurrentIndex(
            self.zoom_input.findData(14)
        )

        self.zoom_input.setEnabled(False)
