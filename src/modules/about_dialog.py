from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton
)


class AboutDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("O programie")
        self.setMinimumSize(320, 240)
        self.resize(600, 520)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setSpacing(16)

        title = QLabel("Human Assistant 1.0")
        title.setStyleSheet(
            "font-size: 30px; font-weight: bold;"
        )
        layout.addWidget(title)

        for text in (
            "Technologia w służbie człowieka",
            "Twórca: Wiktor Czaja (wiki)",
            "Telefon: +48 606 981 693",
            "E-mail: wiktorc80@gmail.com",
            "Copyright © 2026 Wiktor Czaja (wiki)",
            "Licencja: GNU GPL 3.0 lub nowsza",
            "Program bezpłatny i open source.",
            "Program nie zastępuje lekarza ani opiekuna.",
            "Przypomnienia wymagają uruchomionego programu.",
        ):
            label = QLabel(text)
            label.setWordWrap(True)
            layout.addWidget(label)

        close = QPushButton("Powrót")
        close.clicked.connect(self.accept)
        layout.addWidget(close)
