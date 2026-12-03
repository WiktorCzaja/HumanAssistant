from math import ceil

from PySide6.QtCore import QTimer, Qt

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QMessageBox
)

from modules.care_profile_repository import get_profiles
from modules.care_reports import CareReportsDialog
from modules.care_profiles import CareProfilesDialog
from modules.care_tasks import CareTasksDialog
from modules.care_schedule_dialog import CareScheduleDialog
from modules.care_history_dialog import CareHistoryDialog
from modules.care_entries_dialog import CareEntriesDialog


class CareMenuDialog(QDialog):

    def __init__(self, session, parent=None):

        super().__init__(parent)

        self.session = session
        self.buttons = {}
        self._cleaned_up = False

        self.setWindowTitle("Pomoc opiekuna")
        self.resize(1100, 800)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Pomoc opiekuna")
        title.setObjectName("title")

        layout.addWidget(title)

        session_layout = QHBoxLayout()

        self.session_label = QLabel("Sejf odblokowany")
        self.session_label.setStyleSheet(
            "color: #246b60; font-weight: bold;"
        )

        self.timer_label = QLabel("05:00")

        session_layout.addWidget(self.session_label)
        session_layout.addStretch()

        session_layout.addWidget(
            QLabel("Automatyczna blokada za:")
        )

        session_layout.addWidget(self.timer_label)

        layout.addLayout(session_layout)

        layout.addWidget(QLabel("Wybrany podopieczny"))

        self.profile_input = QComboBox()
        self.profile_input.setMinimumHeight(55)

        layout.addWidget(self.profile_input)

        grid = QGridLayout()
        grid.setSpacing(16)

        sections = [
            ("profiles", "Profile podopiecznych"),
            ("schedule", "Harmonogram opieki"),
            ("tasks", "Czynności opiekuńcze"),
            ("history", "Historia opieki"),
            ("contacts", "Kontakty"),
            ("notes", "Notatki opiekuna"),
            ("reports", "Raporty opieki"),
            ("archive", "Archiwum")
        ]

        for index, (name, label) in enumerate(sections):

            button = QPushButton(label)
            button.setMinimumHeight(85)

            button.clicked.connect(
                lambda checked=False, section=name:
                    self.open_section(section)
            )

            self.buttons[name] = button

            grid.addWidget(
                button,
                index // 2,
                index % 2
            )

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        layout.addLayout(grid, 1)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        controls = QHBoxLayout()

        self.lock_button = QPushButton("Zablokuj sejf")
        self.back_button = QPushButton("Powrót")

        for button in (
            self.lock_button,
            self.back_button
        ):
            button.setMinimumHeight(60)
            controls.addWidget(button)

        layout.addLayout(controls)

        self.lock_button.clicked.connect(
            lambda: self.session.lock()
        )

        self.back_button.clicked.connect(self.reject)

        self.profile_input.currentIndexChanged.connect(
            self.update_buttons
        )

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.update_timer)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.session.set_activity_root(self)

        if self.session.is_unlocked():

            self.reload_profiles()
            self.update_timer()

            if self.session.is_unlocked():
                self.timer.start()

        else:

            self.on_locked("Sejf jest zablokowany.")

    def selected_profile_id(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return None

        return self.profile_input.currentData()

    def reload_profiles(self):

        previous = self.profile_input.currentData()

        self.profile_input.clear()

        try:

            profiles = get_profiles(
                self.session.get_master_key()
            )

            self.session.get_master_key()

            for profile in profiles:

                self.profile_input.addItem(
                    profile["name"],
                    profile["id"]
                )

            index = self.profile_input.findData(previous)

            if index >= 0:
                self.profile_input.setCurrentIndex(index)

            if profiles:

                self.status_label.setText(
                    f"Aktywne profile: {len(profiles)}"
                )

            else:

                self.status_label.setText(
                    "Utwórz pierwszy profil podopiecznego."
                )

        except Exception:

            self.profile_input.clear()

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się pobrać profili."
                )

        self.update_buttons()

    def update_buttons(self, *args):

        unlocked = self.session.is_unlocked()

        selected = (
            unlocked and
            self.profile_input.currentData() is not None
        )

        self.profile_input.setEnabled(
            unlocked and self.profile_input.count() > 0
        )

        for name, button in self.buttons.items():

            if name in ("profiles", "archive"):

                button.setEnabled(unlocked)

            else:

                button.setEnabled(selected)

    def update_timer(self):

        self.session.check_timeout()

        seconds = ceil(
            self.session.remaining_seconds()
        )

        self.timer_label.setText(
            f"{seconds // 60:02d}:{seconds % 60:02d}"
        )

    def open_section(self, section):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        profile_id = self.selected_profile_id()

        if section in ("profiles", "archive"):

            dialog = CareProfilesDialog(
                self.session, self
            )

            try:

                if self.session.is_unlocked():

                    if section == "archive":
                        dialog.filter_input.setCurrentIndex(1)

                    dialog.exec()

            finally:

                dialog.cleanup()
                dialog.deleteLater()

                if self.session.is_unlocked():
                    self.session.set_activity_root(self)

            if self.session.is_unlocked():
                self.reload_profiles()

            return

        if section == "tasks":

            if profile_id is None:
                return

            dialog = CareTasksDialog(
                self.session,
                profile_id,
                self
            )

            try:

                if self.session.is_unlocked():
                    dialog.exec()

            finally:

                dialog.cleanup()
                dialog.deleteLater()

                if self.session.is_unlocked():
                    self.session.set_activity_root(self)

            return

        if section == "schedule":

            profile_id = self.selected_profile_id()

            if profile_id is None:
                return

            dialog = CareScheduleDialog(
                self.session,
                profile_id,
                parent=self
            )

            try:

                if self.session.is_unlocked():
                    dialog.exec()

            finally:

                dialog.cleanup()
                dialog.deleteLater()

                if self.session.is_unlocked():
                    self.session.set_activity_root(self)

            return

        if section == "history":

            if profile_id is None:
                return

            dialog = CareHistoryDialog(
                self.session,
                profile_id,
                parent=self
            )

            try:

                if self.session.is_unlocked():
                    dialog.exec()

            finally:

                dialog.cleanup()
                dialog.deleteLater()

                if self.session.is_unlocked():
                    self.session.set_activity_root(self)

            return

        if section in ("contacts", "notes"):

            if profile_id is None:
                return

            kind = (
                "contact" if section == "contacts"
                else "note"
            )

            dialog = CareEntriesDialog(
                self.session,
                profile_id,
                kind,
                parent=self
            )

            try:

                if self.session.is_unlocked():
                    dialog.exec()

            finally:

                dialog.cleanup()
                dialog.deleteLater()

                if self.session.is_unlocked():
                    self.session.set_activity_root(self)

            return

        if section == "reports":

            if profile_id is None:
                return

            dialog = CareReportsDialog(
                self.session,
                profile_id,
                self
            )

            try:

                if self.session.is_unlocked():
                    dialog.exec()

            finally:

                dialog.cleanup()
                dialog.deleteLater()

                if self.session.is_unlocked():
                    self.session.set_activity_root(self)

            return

        QMessageBox.information(
            self,
            "Pomoc opiekuna",
            "Ta sekcja jest w przygotowaniu."
        )

    def on_locked(self, reason):

        self.timer.stop()

        self.profile_input.clear()
        self.profile_input.setEnabled(False)

        for button in self.buttons.values():
            button.setEnabled(False)

        self.lock_button.setEnabled(False)

        self.session_label.setText("Sejf zablokowany")

        self.session_label.setStyleSheet(
            "color: #a52532; font-weight: bold;"
        )

        self.timer_label.setText("00:00")
        self.status_label.setText(reason)

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True

        self.timer.stop()

        self.profile_input.clear()

        self.session.set_activity_root(None)

        try:

            self.session.locked.disconnect(
                self.on_locked
            )

        except (RuntimeError, TypeError):
            pass

        self.session.lock()
