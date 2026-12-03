import sqlite3

from datetime import datetime, timedelta
from statistics import mean

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QPushButton,
    QMessageBox
)

from matplotlib.figure import Figure
from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
from matplotlib.backends.backend_qtagg import (
    FigureCanvasQTAgg,
    NavigationToolbar2QT
)

from modules.health_repository import (
    get_measurements,
    MEASUREMENT_UNITS
)

from modules.health_measurement_form import MEASUREMENT_NAMES


class PolishNavigationToolbar(NavigationToolbar2QT):

    toolitems = (
        ("Początek", "Przywróć pierwotny widok",
         "home", "home"),

        ("Wstecz", "Poprzedni widok",
         "back", "back"),

        ("Dalej", "Następny widok",
         "forward", "forward"),

        (None, None, None, None),

        ("Przesuń", "Przesuwanie wykresu lewym przyciskiem, powiększanie prawym",
         "move", "pan"),

        ("Powiększ", "Zaznacz obszar do powiększenia",
         "zoom_to_rect", "zoom"),

        ("Układ", "Ustawienia układu wykresu",
         "subplots", "configure_subplots"),

        ("Dostosuj", "Ustawienia osi i linii wykresu",
         "qt4_editor_options", "edit_parameters"),

        (None, None, None, None),

        ("Zapisz", "Zapisz wykres do pliku",
         "filesave", "save_figure")
    )


    def save_figure(self, *args):

        from PySide6.QtWidgets import QFileDialog
        from pathlib import Path

        dialog = QFileDialog(self)
        dialog.setOption(
            QFileDialog.Option.DontUseNativeDialog, True
        )
        dialog.setWindowTitle("Zapisz wykres zdrowotny")
        dialog.setAcceptMode(
            QFileDialog.AcceptMode.AcceptSave
        )
        dialog.setNameFilter("Obraz PNG (*.png)")
        dialog.setDefaultSuffix("png")
        dialog.selectFile("wykres_zdrowotny.png")

        dialog.setLabelText(
            QFileDialog.DialogLabel.FileName, "Nazwa pliku:"
        )
        dialog.setLabelText(
            QFileDialog.DialogLabel.FileType, "Format:"
        )
        dialog.setLabelText(
            QFileDialog.DialogLabel.Accept, "Zapisz"
        )
        dialog.setLabelText(
            QFileDialog.DialogLabel.Reject, "Anuluj"
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        filename = Path(dialog.selectedFiles()[0])

        try:
            self.canvas.figure.savefig(
                filename,
                format="png",
                dpi=150,
                facecolor="white"
            )

        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self, "Błąd zapisu", str(error)
            )
            return

        QMessageBox.information(
            self,
            "Zapisano wykres",
            f"Plik został zapisany:\n{filename}"
        )


class HealthChartsDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Wykresy zdrowotne")
        self.resize(1200, 800)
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
        layout.setSpacing(12)

        title = QLabel("Wykresy pomiarów zdrowotnych")
        title.setObjectName("title")
        layout.addWidget(title)

        filters = QHBoxLayout()

        filters.addWidget(QLabel("Rodzaj pomiaru:"))

        self.kind_input = QComboBox()

        for key, name in MEASUREMENT_NAMES.items():
            if key in MEASUREMENT_UNITS:
                self.kind_input.addItem(name, key)

        filters.addWidget(self.kind_input, 2)

        filters.addWidget(QLabel("Jednostka:"))

        self.unit_input = QComboBox()
        filters.addWidget(self.unit_input, 1)

        filters.addWidget(QLabel("Zakres:"))

        self.period_input = QComboBox()

        for name, days in (
            ("Ostatnie 7 dni", 7),
            ("Ostatnie 30 dni", 30),
            ("Ostatnie 90 dni", 90),
            ("Ostatnie 365 dni", 365),
            ("Wszystkie pomiary", None)
        ):
            self.period_input.addItem(name, days)

        self.period_input.setCurrentIndex(1)

        filters.addWidget(self.period_input, 1)
        layout.addLayout(filters)

        self.figure = Figure(
            facecolor="white",
            layout="constrained"
        )

        self.canvas = FigureCanvasQTAgg(self.figure)

        self.toolbar = PolishNavigationToolbar(
            self.canvas, self
        )

        layout.addWidget(self.toolbar)
        self.canvas.setMinimumHeight(300)
        layout.addWidget(self.canvas, 1)

        stats = QHBoxLayout()

        self.minimum_label = QLabel()
        self.average_label = QLabel()
        self.maximum_label = QLabel()

        for label in (
            self.minimum_label,
            self.average_label,
            self.maximum_label
        ):
            label.setMinimumHeight(85)

            label.setStyleSheet("""
                QLabel {
                    background-color: white;
                    border: 2px solid #b8d0c8;
                    border-radius: 10px;
                    padding: 12px;
                    font-size: 20px;
                    font-weight: bold;
                    color: #246b60;
                }
            """)

            from PySide6.QtCore import Qt

            label.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            stats.addWidget(label, 1)

        layout.addLayout(stats)

        self.info = QLabel()
        layout.addWidget(self.info)

        buttons = QHBoxLayout()

        refresh = QPushButton("Odśwież")
        refresh.clicked.connect(self.reload)

        back = QPushButton("Powrót")
        back.clicked.connect(self.accept)

        buttons.addWidget(refresh)
        buttons.addWidget(back)

        layout.addLayout(buttons)

        self.kind_input.currentIndexChanged.connect(
            self.change_kind
        )

        self.unit_input.currentIndexChanged.connect(
            self.reload
        )

        self.period_input.currentIndexChanged.connect(
            self.reload
        )

        self.change_kind()

    def change_kind(self):

        kind = self.kind_input.currentData()

        self.unit_input.blockSignals(True)
        self.unit_input.clear()

        for unit in MEASUREMENT_UNITS[kind]:
            self.unit_input.addItem(unit)

        self.unit_input.blockSignals(False)

        self.reload()

    @staticmethod
    def format_number(value):
        return f"{value:.2f}".rstrip("0").rstrip(
            "."
        ).replace(".", ",")

    def reload(self):

        kind = self.kind_input.currentData()
        unit = self.unit_input.currentText()
        days = self.period_input.currentData()

        try:
            rows = get_measurements(kind)

            now = datetime.now().astimezone()

            cutoff = (
                now - timedelta(days=days)
                if days is not None else None
            )

            points = []

            for row in rows:

                if row["unit"] != unit:
                    continue

                measured = datetime.fromisoformat(
                    row["measured_at"]
                ).astimezone()

                if cutoff is not None and measured < cutoff:
                    continue

                points.append((measured, row))

            points.sort(
                key=lambda point: (
                    point[0], point[1]["id"]
                )
            )

        except (sqlite3.Error, ValueError, OverflowError) as error:

            QMessageBox.warning(
                self,
                "Błąd odczytu",
                str(error)
            )

            return

        self.figure.clear()
        ax = self.figure.add_subplot(111)

        if not points:

            ax.text(
                0.5, 0.5,
                "Brak pomiarów w wybranym zakresie",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=14,
                color="#246b60"
            )

            ax.set_axis_off()

            self.minimum_label.setText("Minimum\nBrak danych")
            self.average_label.setText("Średnia\nBrak danych")
            self.maximum_label.setText("Maksimum\nBrak danych")

            self.info.setText("Liczba pomiarów: 0")

            self.canvas.draw_idle()
            self.toolbar.update()
            return

        dates = [point[0] for point in points]

        values = [
            point[1]["value"]
            for point in points
        ]

        pressure = kind == "blood_pressure"

        ax.plot(
            dates,
            values,
            color="#246b60",
            marker="o",
            linewidth=2,
            label="Skurczowe" if pressure else
            MEASUREMENT_NAMES[kind]
        )

        second = []

        if pressure:

            second = [
                point[1]["second_value"]
                for point in points
            ]

            ax.plot(
                dates,
                second,
                color="#a52532",
                marker="o",
                linewidth=2,
                label="Rozkurczowe"
            )

        ax.set_title(
            MEASUREMENT_NAMES[kind],
            fontsize=16,
            color="#246b60"
        )

        if days is not None:
            margin = timedelta(days=days * 0.02)

            ax.set_xlim(
                cutoff - margin,
                now + margin
            )

        elif dates[0] == dates[-1]:
            ax.set_xlim(
                dates[0] - timedelta(hours=12),
                dates[0] + timedelta(hours=12)
            )

        ax.set_ylabel(unit)
        ax.set_xlabel("Data i godzina")
        ax.grid(True, alpha=0.25)
        ax.legend()

        locator = AutoDateLocator(tz=dates[-1].tzinfo)

        ax.xaxis.set_major_locator(locator)

        ax.xaxis.set_major_formatter(
            ConciseDateFormatter(
                locator, tz=dates[-1].tzinfo
            )
        )

        def stat_text(function):

            result = self.format_number(
                function(values)
            )

            if pressure:
                result += " / " + self.format_number(
                    function(second)
                )

            return result + " " + unit

        self.minimum_label.setText(
            "Minimum\n" + stat_text(min)
        )

        self.average_label.setText(
            "Średnia\n" + stat_text(mean)
        )

        self.maximum_label.setText(
            "Maksimum\n" + stat_text(max)
        )

        self.info.setText(
            f"Liczba pomiarów: {len(points)}"
        )

        self.canvas.draw_idle()
        self.toolbar.update()
