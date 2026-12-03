from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView,
    QAbstractItemView
)

from PySide6.QtGui import QColor

from modules.security_checks import run_security_checks


class SecurityDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.setWindowTitle("Centrum bezpieczeństwa")
        self.resize(1100, 800)
        self.setMinimumSize(800, 600)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Centrum bezpieczeństwa")
        title.setObjectName("title")
        layout.addWidget(title)

        description = QLabel(
            "Kontrola lokalnej konfiguracji "
            "i integralności danych."
        )

        description.setWordWrap(True)
        layout.addWidget(description)

        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        self.table = QTableWidget(0, 3)

        self.table.setHorizontalHeaderLabels([
            "Kontrola",
            "Wynik",
            "Szczegóły"
        ])

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )

        layout.addWidget(self.table, 1)

        notice = QLabel(
            "Pozytywny wynik kontroli nie zastępuje "
            "pełnego audytu bezpieczeństwa."
        )

        notice.setWordWrap(True)
        layout.addWidget(notice)

        buttons = QHBoxLayout()

        self.scan_button = QPushButton(
            "Sprawdź bezpieczeństwo"
        )

        self.back_button = QPushButton("Powrót")

        for button in (
            self.scan_button,
            self.back_button
        ):
            button.setMinimumHeight(60)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        self.scan_button.clicked.connect(self.scan)
        self.back_button.clicked.connect(self.reject)

        self.scan()

    def scan(self):

        self.scan_button.setEnabled(False)
        self.table.setRowCount(0)

        try:

            results = run_security_checks()

            for result in results:

                row = self.table.rowCount()
                self.table.insertRow(row)

                name = QTableWidgetItem(result["name"])

                status = QTableWidgetItem(
                    "OK" if result["ok"] else "UWAGA"
                )

                status.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                status.setForeground(QColor(
                    "#246b60" if result["ok"]
                    else "#a52532"
                ))

                details = QTableWidgetItem(
                    result["details"]
                )

                self.table.setItem(row, 0, name)
                self.table.setItem(row, 1, status)
                self.table.setItem(row, 2, details)

            passed = sum(
                item["ok"] for item in results
            )

            total = len(results)

            self.summary_label.setText(
                f"Wynik kontroli: {passed}/{total}"
            )

            self.summary_label.setStyleSheet(
                "font-size: 24px; font-weight: bold; "
                + (
                    "color: #246b60;"
                    if passed == total and total
                    else "color: #a52532;"
                )
            )

            self.table.resizeRowsToContents()

        except Exception:

            self.table.setRowCount(0)

            self.summary_label.setText(
                "Nie udało się wykonać kontroli."
            )

            self.summary_label.setStyleSheet(
                "color: #a52532;"
            )

        finally:

            self.scan_button.setEnabled(True)
