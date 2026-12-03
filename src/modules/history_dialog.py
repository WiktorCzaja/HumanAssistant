from modules.accessibility import accessible_table_style
import sqlite3

from datetime import datetime

from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QDateEdit,
    QComboBox, QTableWidget,
    QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox
)

from modules.medication_intake import get_history


class HistoryDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle(
            "Human Assistant | Historia przyjmowania"
        )

        self.resize(1200, 700)
        from modules.window_manager import fit_window
        from PySide6.QtCore import QTimer as FitTimer
        FitTimer.singleShot(0, self, lambda: fit_window(self))
        self.setMinimumSize(320, 240)

        from PySide6.QtWidgets import QScrollArea, QWidget
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setSpacing(12)

        title = QLabel("Historia przyjmowania leków")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        filters = QHBoxLayout()

        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd.MM.yyyy")
        self.date_from.setDate(
            QDate.currentDate().addDays(-6)
        )
        self.date_from.setMinimumHeight(40)

        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd.MM.yyyy")
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setMinimumHeight(40)

        filters.addWidget(QLabel("Data od:"))
        filters.addWidget(self.date_from, 1)
        filters.addWidget(QLabel("Data do:"))
        filters.addWidget(self.date_to, 1)

        layout.addLayout(filters)

        quick = QHBoxLayout()

        for label, days in [
            ("Dzisiaj", 0),
            ("Ostatnie 7 dni", 6),
            ("Ostatnie 30 dni", 29),
            ("Ostatnie 90 dni", 89)
        ]:
            button = QPushButton(label)
            button.setMinimumHeight(45)

            button.clicked.connect(
                lambda checked=False, d=days:
                self.set_period(d)
            )

            quick.addWidget(button)

        layout.addLayout(quick)

        filter_row = QHBoxLayout()

        self.status_filter = QComboBox()
        self.status_filter.addItems([
            "Wszystkie wpisy",
            "Potwierdzone",
            "Anulowane"
        ])

        self.status_filter.setMinimumHeight(40)

        filter_row.addWidget(QLabel("Status:"))
        filter_row.addWidget(self.status_filter, 1)

        refresh = QPushButton("Wyświetl")
        refresh.setMinimumHeight(45)
        refresh.clicked.connect(self.load_history)

        filter_row.addWidget(refresh)

        layout.addLayout(filter_row)

        self.table = QTableWidget(0, 8)

        self.table.setHorizontalHeaderLabels([
            "Data",
            "Godzina",
            "Nazwa leku",
            "Moc",
            "Dawkowanie",
            "Potwierdzono",
            "Anulowano",
            "Status"
        ])

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )

        self.table.horizontalHeader().setStretchLastSection(
            True
        )

        widths = [110, 125, 160, 90, 130, 165, 165, 130]

        for column, width in enumerate(widths):
            self.table.setColumnWidth(column, width)

        self.table.setStyleSheet(accessible_table_style("""
            QTableWidget {
                background-color: white;
                alternate-background-color: #edf4f2;
                font-size: 18px;
                selection-background-color: #246b60;
                selection-color: white;
            }

            QHeaderView::section {
                background-color: #dceee8;
                color: #20352f;
                padding: 8px;
                font-weight: bold;
            }

            QScrollBar:vertical {
                width: 22px;
            }

            QScrollBar:horizontal {
                height: 22px;
            }
        """))

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        info = QLabel(
            "Historia zawiera potwierdzenia użytkownika. "
            "Brak wpisu nie oznacza pominięcia dawki."
        )

        info.setWordWrap(True)
        layout.addWidget(info)

        back = QPushButton("Powrót")
        back.setMinimumHeight(50)
        back.clicked.connect(self.accept)

        layout.addWidget(back)

        self.status_filter.currentIndexChanged.connect(
            self.load_history
        )

        self.load_history()

    def set_period(self, days):
        today = QDate.currentDate()

        self.date_from.setDate(today.addDays(-days))
        self.date_to.setDate(today)

        self.load_history()

    @staticmethod
    def format_timestamp(value):
        if not value:
            return ""

        try:
            return datetime.fromisoformat(value).strftime(
                "%d.%m.%Y %H:%M:%S"
            )
        except ValueError:
            return str(value)

    def load_history(self, *_):
        self.table.setRowCount(0)

        start = self.date_from.date()
        end = self.date_to.date()

        if start > end:
            self.summary.setText(
                "Nieprawidłowy zakres dat."
            )

            QMessageBox.warning(
                self,
                "Nieprawidłowa data",
                "Data początkowa nie może być "
                "późniejsza od końcowej."
            )
            return

        try:
            rows = get_history(
                start.toString("yyyy-MM-dd"),
                end.toString("yyyy-MM-dd")
            )

        except sqlite3.Error:
            self.summary.setText("Błąd odczytu historii.")

            QMessageBox.critical(
                self,
                "Błąd",
                "Nie udało się odczytać historii."
            )
            return

        selected = self.status_filter.currentIndex()

        if selected == 1:
            rows = [
                row for row in rows
                if row["cancelled_at"] is None
            ]

        elif selected == 2:
            rows = [
                row for row in rows
                if row["cancelled_at"] is not None
            ]

        self.table.setRowCount(len(rows))

        confirmed = 0
        cancelled = 0

        for index, row in enumerate(rows):

            is_cancelled = row["cancelled_at"] is not None

            if is_cancelled:
                cancelled += 1
                status = "Anulowano"
            else:
                confirmed += 1
                status = "Potwierdzono"

            values = [
                self.format_timestamp(
                    row["scheduled_date"]
                ).split(" ")[0],
                row["scheduled_time"],
                row["medication_name"],
                row["strength"],
                row["dosage"],
                self.format_timestamp(
                    row["confirmed_at"]
                ),
                self.format_timestamp(
                    row["cancelled_at"]
                ),
                status
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value or ""))
                item.setToolTip(str(value or ""))

                if column == 7:
                    item.setForeground(QColor(
                        "#a32432" if is_cancelled
                        else "#246b60"
                    ))

                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)

                self.table.setItem(index, column, item)

        self.table.resizeRowsToContents()

        for row in range(self.table.rowCount()):
            self.table.setRowHeight(
                row,
                max(55, self.table.rowHeight(row))
            )

        self.summary.setText(
            f"Liczba wyświetlonych wpisów: {len(rows)}"
            f" | Potwierdzone: {confirmed}"
            f" | Anulowane: {cancelled}"
        )
