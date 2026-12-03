from io import BytesIO

from PIL import Image, ImageOps

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QScrollArea
)

from modules.document_import import validate_image


class DocumentImagePreview(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.original_pixmap = QPixmap()

        layout = QVBoxLayout(self)

        toolbar = QHBoxLayout()

        self.info_label = QLabel("Brak obrazu")

        self.zoom_input = QComboBox()

        self.zoom_input.addItem(
            "Dopasuj do okna", "fit"
        )

        for percent in (25, 50, 75, 100, 125, 150, 200):

            self.zoom_input.addItem(
                f"{percent}%", percent / 100
            )

        toolbar.addWidget(self.info_label)
        toolbar.addStretch()
        toolbar.addWidget(QLabel("Powiększenie:"))
        toolbar.addWidget(self.zoom_input)

        layout.addLayout(toolbar)

        self.scroll = QScrollArea()

        self.scroll.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.scroll.setWidgetResizable(False)

        self.image_label = QLabel()

        self.image_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.scroll.setWidget(self.image_label)

        layout.addWidget(self.scroll, 1)

        self.zoom_input.currentIndexChanged.connect(
            self.update_image
        )

        self.zoom_input.setEnabled(False)


    def load_content(self, content, extension):

        self.clear_content()

        try:

            validate_image(content, extension)

            with Image.open(BytesIO(content)) as image:

                image = ImageOps.exif_transpose(image)

                image = image.convert("RGBA")

                width, height = image.size

                raw = image.tobytes()

                qt_image = QImage(
                    raw,
                    width,
                    height,
                    width * 4,
                    QImage.Format.Format_RGBA8888
                ).copy()

            self.original_pixmap = QPixmap.fromImage(
                qt_image
            )

            if self.original_pixmap.isNull():

                raise ValueError(
                    "Nie mozna wyswietlic obrazu."
                )

            self.info_label.setText(
                f"{width} × {height} px"
            )

            self.zoom_input.setEnabled(True)
            self.zoom_input.setCurrentIndex(0)

            self.update_image()

        except Exception:

            self.clear_content()
            raise


    def update_image(self, *args):

        if self.original_pixmap.isNull():
            return

        value = self.zoom_input.currentData()

        if value == "fit":

            width = max(
                1, self.scroll.viewport().width() - 4
            )

            height = max(
                1, self.scroll.viewport().height() - 4
            )

            width = min(
                width, self.original_pixmap.width()
            )

            height = min(
                height, self.original_pixmap.height()
            )

        else:

            width = max(
                1,
                int(self.original_pixmap.width() * value)
            )

            height = max(
                1,
                int(self.original_pixmap.height() * value)
            )

        # Ograniczenie pamieci podczas powiekszania

        pixels = width * height

        if pixels > 25000000:

            factor = (25000000 / pixels) ** 0.5

            width = max(1, int(width * factor))
            height = max(1, int(height * factor))

        pixmap = self.original_pixmap.scaled(
            width,
            height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        self.image_label.setPixmap(pixmap)
        self.image_label.resize(pixmap.size())


    def resizeEvent(self, event):

        super().resizeEvent(event)

        if (
            hasattr(self, "zoom_input")
            and self.zoom_input.currentData() == "fit"
        ):
            self.update_image()


    def clear_content(self):

        self.image_label.clear()
        self.image_label.resize(1, 1)

        self.original_pixmap = QPixmap()

        self.info_label.setText("Brak obrazu")

        self.zoom_input.setCurrentIndex(0)
        self.zoom_input.setEnabled(False)
