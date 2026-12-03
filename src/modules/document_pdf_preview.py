from math import sqrt

from PySide6.QtCore import (
    QByteArray,
    QBuffer,
    QIODevice,
    QSize,
    Qt,
    QTimer
)

from PySide6.QtGui import QPixmap

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QComboBox,
    QScrollArea
)

from PySide6.QtPdf import QPdfDocument


MAX_RENDER_PIXELS = 16000000
MAX_RENDER_DIMENSION = 8192


class DocumentPdfPreview(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.buffer = QBuffer(self)
        self.document = QPdfDocument(self)

        self.current_page = 0

        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()

        self.first_button = QPushButton("Pierwsza")
        self.previous_button = QPushButton("Poprzednia")
        self.next_button = QPushButton("Następna")
        self.last_button = QPushButton("Ostatnia")

        self.page_label = QLabel("0 / 0")

        self.zoom_input = QComboBox()

        self.zoom_input.addItem(
            "Dopasuj szerokość", "width"
        )

        self.zoom_input.addItem(
            "Dopasuj stronę", "page"
        )

        for percent in (50, 75, 100, 125, 150, 200, 250):

            self.zoom_input.addItem(
                f"{percent}%", percent / 100
            )

        toolbar.addWidget(self.first_button)
        toolbar.addWidget(self.previous_button)
        toolbar.addWidget(self.page_label)
        toolbar.addWidget(self.next_button)
        toolbar.addWidget(self.last_button)
        layout.addLayout(toolbar)
        zoom_row = QHBoxLayout()
        zoom_row.addStretch()
        zoom_row.addWidget(self.zoom_input)
        layout.addLayout(zoom_row)

        self.scroll = QScrollArea()

        self.scroll.setWidgetResizable(False)

        self.scroll.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.image_label = QLabel()

        self.image_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.scroll.setWidget(self.image_label)

        layout.addWidget(self.scroll, 1)

        self.render_info = QLabel("")
        self.render_info.setWordWrap(True)

        layout.addWidget(self.render_info)

        self.resize_timer = QTimer(self)
        self.resize_timer.setSingleShot(True)
        self.resize_timer.setInterval(180)

        self.resize_timer.timeout.connect(
            self.render_current_page
        )

        self.first_button.clicked.connect(
            lambda: self.go_to_page(0)
        )

        self.previous_button.clicked.connect(
            lambda: self.go_to_page(
                self.current_page - 1
            )
        )

        self.next_button.clicked.connect(
            lambda: self.go_to_page(
                self.current_page + 1
            )
        )

        self.last_button.clicked.connect(
            lambda: self.go_to_page(
                self.document.pageCount() - 1
            )
        )

        self.zoom_input.currentIndexChanged.connect(
            self.change_zoom
        )

        self.update_navigation()


    @staticmethod
    def bounded_size(width, height, zoom):

        width = max(1, int(width * zoom))
        height = max(1, int(height * zoom))

        factor = min(
            1.0,
            sqrt(MAX_RENDER_PIXELS / (width * height)),
            MAX_RENDER_DIMENSION / width,
            MAX_RENDER_DIMENSION / height
        )

        size = QSize(
            max(1, int(width * factor)),
            max(1, int(height * factor))
        )

        return size, factor < 1.0


    def is_ready(self):

        return (
            self.document.status()
            == QPdfDocument.Status.Ready
            and self.document.pageCount() > 0
        )


    def load_content(self, content):

        self.clear_content()

        try:

            self.buffer.setData(QByteArray(content))

            if not self.buffer.open(
                QIODevice.OpenModeFlag.ReadOnly
            ):
                raise ValueError("Blad bufora PDF.")

            self.document.load(self.buffer)

            if not self.is_ready():

                raise ValueError(
                    "Nie mozna otworzyc dokumentu PDF."
                )

            self.current_page = 0

            if not self.render_current_page():

                raise ValueError(
                    "Nie mozna wyswietlic strony PDF."
                )

            self.update_navigation()

        except Exception:

            self.clear_content()
            raise


    def render_current_page(self):

        if not self.is_ready():
            return False

        self.image_label.clear()
        self.image_label.resize(1, 1)
        self.render_info.clear()

        try:

            points = self.document.pagePointSize(
                self.current_page
            )

            width = points.width()
            height = points.height()

            if not (
                0 < width <= 14400
                and 0 < height <= 14400
            ):

                raise ValueError(
                    "Nieprawidlowy rozmiar strony."
                )

            value = self.zoom_input.currentData()

            viewport = self.scroll.viewport()

            available_width = max(
                1, viewport.width() - 20
            )

            available_height = max(
                1, viewport.height() - 20
            )

            if value == "width":

                zoom = available_width / width

            elif value == "page":

                zoom = min(
                    available_width / width,
                    available_height / height
                )

            else:

                zoom = float(value)

            size, limited = self.bounded_size(
                width, height, zoom
            )

            image = self.document.render(
                self.current_page, size
            )

            if image.isNull():

                raise ValueError(
                    "Blad renderowania strony."
                )

            if (
                image.size() != size
                or image.width() * image.height()
                > MAX_RENDER_PIXELS
            ):

                raise ValueError(
                    "Nieprawidlowy rozmiar renderowania."
                )

            pixmap = QPixmap.fromImage(image)

            if pixmap.isNull():

                raise ValueError(
                    "Blad wyswietlania strony."
                )

            self.image_label.setPixmap(pixmap)
            self.image_label.resize(pixmap.size())

            info = (
                f"Rozdzielczość: "
                f"{size.width()} × {size.height()} px"
            )

            if limited:

                info += (
                    " | Powiększenie ograniczone "
                    "ze względu na rozmiar strony."
                )

            self.render_info.setText(info)

            return True

        except Exception:

            self.image_label.clear()
            self.image_label.resize(1, 1)

            self.render_info.setText(
                "Nie udało się wyświetlić strony."
            )

            return False


    def go_to_page(self, page):

        if not self.is_ready():
            return

        self.resize_timer.stop()

        self.current_page = max(
            0,
            min(page, self.document.pageCount() - 1)
        )

        self.render_current_page()

        self.scroll.verticalScrollBar().setValue(0)
        self.scroll.horizontalScrollBar().setValue(0)

        self.update_navigation()


    def change_zoom(self, *args):

        self.resize_timer.stop()
        self.render_current_page()


    def resizeEvent(self, event):

        super().resizeEvent(event)

        if (
            hasattr(self, "resize_timer")
            and self.is_ready()
            and self.zoom_input.currentData()
            in ("width", "page")
        ):

            self.resize_timer.start()


    def showEvent(self, event):

        super().showEvent(event)

        if self.is_ready():

            self.resize_timer.start()


    def update_navigation(self):

        ready = self.is_ready()

        count = self.document.pageCount()
        page = self.current_page

        self.page_label.setText(
            f"{page + 1} / {count}" if ready else "0 / 0"
        )

        self.first_button.setEnabled(
            ready and page > 0
        )

        self.previous_button.setEnabled(
            ready and page > 0
        )

        self.next_button.setEnabled(
            ready and page < count - 1
        )

        self.last_button.setEnabled(
            ready and page < count - 1
        )

        self.zoom_input.setEnabled(ready)


    def clear_content(self):

        self.resize_timer.stop()

        self.image_label.clear()
        self.image_label.resize(1, 1)

        self.document.close()

        self.buffer.close()
        self.buffer.setData(QByteArray())

        self.current_page = 0

        self.render_info.clear()

        self.zoom_input.setCurrentIndex(0)

        self.update_navigation()
