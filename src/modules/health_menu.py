from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton
)

from modules.health_measurements import HealthMeasurementsDialog
from modules.health_charts import HealthChartsDialog
from modules.health_journal import HealthJournalDialog


class HealthMenuDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.setWindowTitle("Moje zdrowie")
        self.resize(850, 550)
        self.setMinimumSize(320, 240)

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
        layout.setSpacing(16)

        title = QLabel("Moje zdrowie")
        title.setObjectName("title")
        layout.addWidget(title)

        subtitle = QLabel("Wybierz funkcję")
        layout.addWidget(subtitle)

        grid = QGridLayout()
        grid.setSpacing(12)

        actions = [
            ("Pomiary zdrowotne", self.open_measurements),
            ("Wykresy zdrowotne", self.open_charts),
            ("Dziennik zdrowia", self.open_journal),
            ("Raporty zdrowotne", self.open_reports)
        ]

        for index, (name, action) in enumerate(actions):

            button = QPushButton(name)
            button.setMinimumHeight(100)
            button.clicked.connect(action)

            grid.addWidget(
                button,
                index // 2,
                index % 2
            )

        layout.addLayout(grid, 1)

        info = QLabel(
            "Moduł służy do zapisywania własnych "
            "obserwacji i pomiarów. "
            "Nie zastępuje konsultacji lekarskiej."
        )

        info.setWordWrap(True)
        layout.addWidget(info)

        back = QPushButton("Powrót")
        back.setMinimumHeight(55)
        back.clicked.connect(self.accept)
        layout.addWidget(back)

    def open_measurements(self):

        dialog = HealthMeasurementsDialog(self)

        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def open_charts(self):

        dialog = HealthChartsDialog(self)

        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def open_journal(self):

        dialog = HealthJournalDialog(self)

        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def open_reports(self):

        from modules.health_reports import HealthReportsDialog

        dialog = HealthReportsDialog(self)

        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
