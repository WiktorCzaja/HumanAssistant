from modules.accessibility import accessible_status_color, load_preferences, accessible_table_style
import sqlite3
from datetime import date
from PySide6.QtGui import QColor, QTextCharFormat

from PySide6.QtCore import QDate, QLocale, Qt, QTimer

from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMessageBox,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QCalendarWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView
)

from modules.calendar_repository import (
    get_calendar_medications,
    get_calendar_events,
    get_calendar_day_flags,
    get_calendar_medication_history
)


from modules.general_reminder_form import GeneralReminderForm
from modules.general_reminder_repository import (
    add_general_reminder,
    get_general_reminder,
    update_general_reminder,
    delete_general_reminder
)


class CalendarDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Kalendarz")
        screen = self.screen().availableGeometry()
        self.resize(min(1100, screen.width() - 40), min(950, screen.height() - 80))
        self.setMinimumSize(320, 240)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from modules.window_manager import fit_window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setSpacing(12)

        heading = QLabel("Kalendarz")
        heading.setObjectName("title")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)

        self.calendar = QCalendarWidget()

        self.calendar.setLocale(
            QLocale(
                QLocale.Language.Polish,
                QLocale.Country.Poland
            )
        )

        self.calendar.setFirstDayOfWeek(
            Qt.DayOfWeek.Monday
        )

        self.calendar.setGridVisible(True)

        self.calendar.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )

        self.calendar.setMinimumHeight(300)

        self.calendar.setStyleSheet("""
            QCalendarWidget QToolButton {
                color: white;
                background-color: #246b60;
                font-size: 20px;
                padding: 6px;
            }

            QCalendarWidget QWidget#qt_calendar_navigationbar {
                background-color: #246b60;
            }

            QCalendarWidget QAbstractItemView {
                selection-background-color: #246b60;
                selection-color: white;
                font-size: 18px;
            }
        """)

        if load_preferences()["high_contrast"]:
            from PySide6.QtGui import QPalette

            palette = self.calendar.palette()
            palette.setColor(QPalette.ColorRole.Base, QColor("#151515"))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#333333"))
            palette.setColor(QPalette.ColorRole.Text, QColor("white"))
            self.calendar.setPalette(palette)

            for day in Qt.DayOfWeek:
                fmt = QTextCharFormat()
                fmt.setForeground(QColor("white"))
                fmt.setBackground(QColor("#333333"))
                self.calendar.setWeekdayTextFormat(day, fmt)

        layout.addWidget(self.calendar)

        self.marked_dates = []

        legend = QHBoxLayout()

        for label, color in [
            ("Leki / historia", "#d5efdc"),
            ("Wydarzenia", "#d5e5fa"),
            ("Leki i wydarzenia", "#e5d9f5"),
            ("Zaległe", "#f8d7da")
        ]:
            item = QLabel(label)
            item.setAlignment(Qt.AlignmentFlag.AlignCenter)
            item.setStyleSheet(
                f"background-color: {color};"
                "color: #20352f;"
                "padding: 8px;"
                "border-radius: 6px;"
                "font-weight: bold;"
                "font-size: 15px;"
            )
            legend.addWidget(item)

        layout.addLayout(legend)

        self.day_label = QLabel()
        self.day_label.setStyleSheet(
            "font-size: 24px;"
            "font-weight: bold;"
            f"color: {accessible_status_color(chr(35) + chr(50) + chr(52) + chr(54) + chr(98) + chr(54) + chr(48))};"
        )

        layout.addWidget(self.day_label)

        self.table = QTableWidget(0, 4)

        self.table.setHorizontalHeaderLabels([
            "Godzina",
            "Rodzaj",
            "Nazwa",
            "Status"
        ])

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(accessible_table_style(""))

        self.table.verticalHeader().setVisible(False)

        self.table.setMinimumHeight(180)
        layout.addWidget(self.table, 1)

        self.info = QLabel()
        layout.addWidget(self.info)

        buttons = QHBoxLayout()

        add_button = QPushButton("Dodaj wydarzenie")
        add_button.clicked.connect(self.add_event)

        edit_button = QPushButton("Edytuj wydarzenie")
        delete_button = QPushButton("Usuń wydarzenie")

        edit_button.clicked.connect(self.edit_event)
        delete_button.clicked.connect(self.delete_event)

        self.table.cellDoubleClicked.connect(
            lambda row, column: self.edit_event()
        )

        today_button = QPushButton("Dzisiaj")
        refresh_button = QPushButton("Odśwież")
        close_button = QPushButton("Powrót")

        today_button.clicked.connect(self.go_today)
        refresh_button.clicked.connect(self.reload)
        close_button.clicked.connect(self.accept)

        buttons.addWidget(add_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(delete_button)
        layout.addLayout(buttons)

        buttons = QHBoxLayout()
        buttons.addWidget(today_button)
        buttons.addWidget(refresh_button)
        buttons.addWidget(close_button)

        layout.addLayout(buttons)

        self.calendar.selectionChanged.connect(
            self.reload
        )

        self.calendar.currentPageChanged.connect(
            lambda year, month: self.refresh_calendar_colors()
        )

        manager = getattr(
            parent, "general_reminder_manager", None
        )

        if manager is not None:
            manager.changed.connect(self.reload)

        self.reload()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(30000)

        self.refresh_timer.timeout.connect(
            self.auto_refresh
        )

        self.finished.connect(
            self.refresh_timer.stop
        )

        self.refresh_timer.start()

    def auto_refresh(self):

        if not self.isVisible():
            return

        if QApplication.activeModalWidget() is not self:
            return

        try:
            self.reload()

        except (sqlite3.Error, ValueError):
            import logging
            logging.exception(
                "Blad odswiezania kalendarza"
            )

    def refresh_calendar_colors(self):

        for day in self.marked_dates:
            self.calendar.setDateTextFormat(
                day, QTextCharFormat()
            )

        self.marked_dates.clear()

        year = self.calendar.yearShown()
        month = self.calendar.monthShown()

        first = QDate(year, month, 1)

        for number in range(1, first.daysInMonth() + 1):

            day = QDate(year, month, number)

            flags = get_calendar_day_flags(
                day.toString("yyyy-MM-dd")
            )

            if day < QDate.currentDate():
                flags["medications"] = bool(
                    get_calendar_medication_history(
                        day.toString("yyyy-MM-dd")
                    )
                )

            color = None

            if flags["overdue"]:
                color = "#f8d7da"
            elif flags["medications"] and flags["events"]:
                color = "#e5d9f5"
            elif flags["events"]:
                color = "#d5e5fa"
            elif flags["medications"]:
                color = "#d5efdc"

            if color:
                fmt = QTextCharFormat()
                fmt.setBackground(QColor(color))
                fmt.setForeground(QColor("#20352f"))

                self.calendar.setDateTextFormat(
                    day, fmt
                )

                self.marked_dates.append(day)

    def add_event(self):

        dialog = GeneralReminderForm(self)

        dialog.date_input.setDate(
            self.calendar.selectedDate()
        )

        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:

                values = dialog.get_values()

                add_general_reminder(**values)

                self.calendar.setSelectedDate(
                    QDate.fromString(
                        values["scheduled_date"],
                        "yyyy-MM-dd"
                    )
                )

                self.reload()

        except (sqlite3.Error, ValueError) as error:

            QMessageBox.warning(
                self,
                "Błąd zapisu",
                str(error)
            )

        finally:
            dialog.deleteLater()

    def selected_event_id(self):

        row = self.table.currentRow()

        if row >= 0:
            item = self.table.item(row, 0)

            if item is not None:
                event_id = item.data(
                    Qt.ItemDataRole.UserRole
                )

                if event_id is not None:
                    return event_id

        QMessageBox.information(
            self,
            "Wybierz wydarzenie",
            "Zaznacz wydarzenie, a nie lek."
        )

        return None

    def edit_event(self):

        event_id = self.selected_event_id()

        if event_id is None:
            return

        dialog = None

        try:
            event = get_general_reminder(event_id)

            if event is None:
                self.reload()
                return

            dialog = GeneralReminderForm(self, event)

            if dialog.exec() == QDialog.DialogCode.Accepted:

                values = dialog.get_values()

                current = get_general_reminder(event_id)

                if current != event:
                    QMessageBox.warning(
                        self,
                        "Zmiana wydarzenia",
                        "Wydarzenie zmieniło się podczas edycji. "
                        "Otwórz je ponownie."
                    )
                    self.reload()
                    return

                if update_general_reminder(event_id, **values):
                    self.calendar.setSelectedDate(
                        QDate.fromString(
                            values["scheduled_date"],
                            "yyyy-MM-dd"
                        )
                    )

                self.reload()

        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self, "Błąd edycji", str(error)
            )

        finally:
            if dialog is not None:
                dialog.deleteLater()

    def delete_event(self):

        event_id = self.selected_event_id()

        if event_id is None:
            return

        try:
            event = get_general_reminder(event_id)

            if event is None:
                self.reload()
                return

            answer = QMessageBox.question(
                self,
                "Usuwanie wydarzenia",
                "Czy na pewno usunąć wydarzenie?\\n\\n"
                + event["title"],
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if answer == QMessageBox.StandardButton.Yes:

                if get_general_reminder(event_id) != event:
                    QMessageBox.warning(
                        self,
                        "Zmiana wydarzenia",
                        "Wydarzenie zmieniło się. Spróbuj ponownie."
                    )
                else:
                    delete_general_reminder(event_id)

                self.reload()

        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self, "Błąd usuwania", str(error)
            )

    def go_today(self):

        self.calendar.setSelectedDate(
            QDate.currentDate()
        )

        self.reload()

    def reload(self):

        self.refresh_calendar_colors()

        selected = self.calendar.selectedDate()

        selected_date = selected.toString(
            "yyyy-MM-dd"
        )

        self.day_label.setText(
            "Wybrany dzień: " +
            selected.toString("dd.MM.yyyy")
        )

        day = date.fromisoformat(selected_date)

        medications = (
            get_calendar_medications(selected_date)
            if day >= date.today()
            else []
        )

        events = get_calendar_events(selected_date)

        rows = []

        history = get_calendar_medication_history(
            selected_date
        )

        history_keys = {
            (entry["medication_id"], entry["scheduled_time"])
            for entry in history
        }

        for entry in history:

            status = (
                "Anulowano potwierdzenie"
                if entry["cancelled_at"]
                else "Przyjęty"
            )

            rows.append((
                entry["scheduled_time"],
                "Lek (historia)",
                f"{entry['medication_name']} {entry['strength']}",
                status,
                None
            ))

        for med in medications:

            key = (
                med["medication_id"],
                med["scheduled_time"]
            )

            if key in history_keys:
                continue

            strength = (
                med["strength"] + " " +
                med["strength_unit"]
            ).strip()

            status = "Zaplanowany"

            if med["confirmed_at"]:
                status = (
                    "Anulowano potwierdzenie"
                    if med["cancelled_at"]
                    else "Przyjęty"
                )

            rows.append((
                med["scheduled_time"],
                "Lek",
                f"{med['name']} {strength}",
                status,
                None
            ))

        statuses = {
            "pending": "Oczekujące",
            "shown": "Wyświetlone",
            "snoozed": "Odroczone",
            "dismissed": "Zamknięte",
            "completed": "Wykonane"
        }

        for event in events:

            rows.append((
                event["scheduled_time"],
                event["category"],
                event["title"],
                statuses.get(
                    event["status"],
                    event["status"]
                ),
                event["id"]
            ))

        rows.sort(key=lambda row: row[0])

        selected_id = None

        current = self.table.currentRow()

        if current >= 0:
            item = self.table.item(current, 0)

            if item is not None:
                selected_id = item.data(
                    Qt.ItemDataRole.UserRole
                )

        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(rows))

        for row_index, row in enumerate(rows):

            for column, value in enumerate(row[:4]):

                item = QTableWidgetItem(str(value))

                if column == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        row[4]
                    )

                if column == 3:

                    colors = {
                        "Przyjęty": "#247344",
                        "Wykonane": "#247344",
                        "Zaplanowany": "#946200",
                        "Oczekujące": "#946200",
                        "Odroczone": "#205ca8",
                        "Wyświetlone": "#246b60",
                        "Anulowano potwierdzenie": "#a52532",
                        "Zamknięte": "#666666"
                    }

                    item.setForeground(
                        QColor(accessible_status_color(colors.get(value, "#20352f")))
                    )

                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)

                if column in (0, 3):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                self.table.setItem(
                    row_index, column, item
                )

        self.table.resizeRowsToContents()

        if selected_id is not None:

            for index in range(self.table.rowCount()):

                item = self.table.item(index, 0)

                if item.data(Qt.ItemDataRole.UserRole) == selected_id:
                    self.table.setCurrentCell(index, 0)
                    self.table.selectRow(index)
                    break

        self.info.setText(
            f"Zaplanowane dawki: {len(medications)}"
            f" | Zapisy historii: {len(history)}"
            f" | Wydarzenia: {len(events)}"
        )

        if day < date.today():
            self.info.setText(
                f"Wydarzenia: {len(events)}"
                f" | Zapisy historii leków: {len(history)}"
            )
