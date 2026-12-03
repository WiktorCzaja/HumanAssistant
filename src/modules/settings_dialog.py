import os
import sys

from PySide6.QtCore import QTimer, QCoreApplication, QSettings
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QMessageBox
)

from modules.backup_key_store import KEY_FILENAME
from modules.backup_setup_dialog import BackupSetupDialog


class SettingsDialog(QDialog):

    def __init__(self, manager, parent=None):

        super().__init__(parent)

        self.manager = manager

        self.setWindowTitle("Ustawienia")

        from PySide6.QtWidgets import QWidget, QScrollArea
        from modules.accessibility import load_preferences

        prefs = load_preferences()
        scale = prefs["text_scale"] / 100

        outer = QVBoxLayout(self)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)

        layout = QVBoxLayout(content)
        layout.setSpacing(16)

        title = QLabel("Ustawienia")
        title.setStyleSheet(
            "font-size: 28px; font-weight: bold;"
        )
        layout.addWidget(title)

        layout.addWidget(
            QLabel("Kopie zapasowe")
        )

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.setup_button = QPushButton(
            "Włącz automatyczne kopie"
        )
        self.setup_button.clicked.connect(self.setup_backup)
        layout.addWidget(self.setup_button)

        self.backup_button = QPushButton(
            "Wykonaj kopię teraz"
        )
        self.backup_button.clicked.connect(self.manual_backup)
        layout.addWidget(self.backup_button)

        self.restore_button = QPushButton(
            "Przywróć dane z kopii"
        )
        self.restore_button.setEnabled(False)
        self.restore_button.clicked.connect(self.restore_backup)
        layout.addWidget(self.restore_button)

        self.export_button = QPushButton(
            "Zapisz dodatkową kopię"
        )
        self.export_button.clicked.connect(self.export_copy)
        layout.addWidget(self.export_button)

        self.last_backup = QLabel(
            "Ostatnia kopia: brak potwierdzonego wyniku."
        )
        self.last_backup.setWordWrap(True)
        layout.addWidget(self.last_backup)

        warning = QLabel(
            "Przechowuj dodatkową kopię poza komputerem. "
            "Sam kod odzyskiwania nie zastępuje kopii danych."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        accessibility = QPushButton("Dostępność")
        accessibility.clicked.connect(self.open_accessibility)
        layout.addWidget(accessibility)

        sounds = QPushButton("Dźwięki przypomnień")
        sounds.clicked.connect(self.open_sounds)
        layout.addWidget(sounds)

        from PySide6.QtWidgets import QCheckBox
        from modules.autostart import supported, is_enabled

        self.autostart = QCheckBox(
            "Uruchamiaj program po zalogowaniu do Windows"
        )

        self.autostart.setEnabled(supported())

        try:
            self.autostart.setChecked(is_enabled())
        except OSError:
            self.autostart.setEnabled(False)

        self.autostart.toggled.connect(self.change_autostart)
        layout.addWidget(self.autostart)

        about = QPushButton("O programie")
        about.clicked.connect(self.open_about)
        layout.addWidget(about)

        layout.addStretch()

        close = QPushButton("Powrót")
        close.clicked.connect(self.reject)
        layout.addWidget(close)

        self.manager.completed.connect(self.backup_completed)

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

        self.finished.connect(self.cleanup)

        for button in content.findChildren(QPushButton):
            button.setMinimumHeight(
                max(round(48 * scale), button.sizeHint().height())
            )

        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
        self.resize(720, 900)
        QTimer.singleShot(0, self, lambda: fit_window(self))

        self.refresh()

    def refresh(self):

        directory = self.manager.directory

        configured = os.path.lexists(
            directory / KEY_FILENAME
        )

        existing = any(directory.glob("*.hab"))
        busy = self.manager.worker is not None
        supported = sys.platform == "win32"

        self.setup_button.setEnabled(
            supported and not configured
            and not existing and not busy
        )

        self.backup_button.setEnabled(
            supported and configured
            and self.manager.running and not busy
        )

        self.restore_button.setEnabled(
            supported and not busy
        )

        self.export_button.setEnabled(
            supported and configured and existing and not busy
        )

        if not supported:
            text = "Automatyczne kopie wymagają systemu Windows."

        elif busy:
            text = "Trwa wykonywanie kopii zapasowej."

        elif configured:
            text = "Magazyn klucza istnieje. Kopie skonfigurowane."

        elif existing:
            text = "Wymagane odzyskanie klucza kopii."

        else:
            text = "Automatyczne kopie nie są skonfigurowane."

        self.status.setText(text)

        from datetime import datetime

        store = QSettings("HumanAssistant", "HumanAssistant")
        stamp = store.value("backup/last_success", "", type=str)

        try:
            date = datetime.fromisoformat(stamp).astimezone()
            label = date.strftime("%d.%m.%Y, godz. %H:%M")
        except (ValueError, TypeError):
            label = "brak potwierdzonego wyniku"

        self.last_backup.setText(
            "Ostatnia wykonana kopia: " + label
        )


    def setup_backup(self):

        self.refresh()

        if not self.setup_button.isEnabled():
            return

        dialog = BackupSetupDialog(
            self.manager.directory, self
        )

        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.manager.request_backup(force=True)
        finally:
            dialog.deleteLater()
            self.refresh()

    def manual_backup(self):

        self.refresh()

        if not self.backup_button.isEnabled():
            return

        self.manager.request_backup(force=True)
        self.refresh()

    def restore_backup(self):

        self.refresh()

        if not self.restore_button.isEnabled():
            return

        answer = QMessageBox.question(
            self,
            "Przywracanie danych",
            "Program zostanie zamknięty i uruchomiony "
            "w trybie przywracania danych. Kontynuować?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.manager.stop()
        self.accept()

        QTimer.singleShot(
            0, lambda: QCoreApplication.exit(73)
        )

    def backup_completed(self, result):

        self.refresh()

    def cleanup(self, result=0):

        self.timer.stop()

        try:
            self.manager.completed.disconnect(
                self.backup_completed
            )
        except (RuntimeError, TypeError):
            pass

    def open_accessibility(self):
        from modules.accessibility_dialog import AccessibilityDialog
        dialog = AccessibilityDialog(self)
        try:
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
        finally:
            dialog.deleteLater()
        if accepted:
            from modules.accessibility import load_preferences
            parent = self.parentWidget()
            if parent is not None and hasattr(parent, 'apply_accessibility'):
                parent.apply_accessibility()
            scale = load_preferences()['text_scale'] / 100
            for button in self.findChildren(QPushButton):
                if button.window() is self:
                    button.ensurePolished()
                    button.setMinimumHeight(max(round(48 * scale),
                                                button.sizeHint().height()))

    def open_sounds(self):
        from modules.sound_dialog import SoundDialog
        dialog = SoundDialog(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def export_copy(self):
        from PySide6.QtWidgets import QFileDialog, QApplication
        from PySide6.QtCore import Qt
        from modules.backup_export import export_backup

        self.refresh()

        if not self.export_button.isEnabled():
            return

        directory = QFileDialog.getExistingDirectory(
            self, "Wybierz miejsce zapisania kopii"
        )

        if not directory:
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        try:
            target = export_backup(
                self.manager.directory, directory
            )
        except FileExistsError:
            QMessageBox.warning(
                self, "Kopia zapasowa",
                "Taka kopia już istnieje w wybranym katalogu."
            )
        except Exception:
            QMessageBox.warning(
                self, "Kopia zapasowa",
                "Nie udało się zapisać poprawnej kopii. "
                "Sprawdź dostępność kopii i dysku docelowego."
            )
        else:
            QMessageBox.information(
                self, "Kopia zapasowa",
                "Zaszyfrowana kopia została zapisana:\\n"
                + str(target)
            )
        finally:
            QApplication.restoreOverrideCursor()
            self.refresh()

    def change_autostart(self, enabled):
        from modules.autostart import set_enabled, is_enabled

        try:
            set_enabled(enabled)

            if is_enabled() != enabled:
                raise OSError("Nie potwierdzono ustawienia.")

        except Exception:
            self.autostart.blockSignals(True)
            try:
                self.autostart.setChecked(is_enabled())
            except OSError:
                self.autostart.setEnabled(False)
            finally:
                self.autostart.blockSignals(False)

            QMessageBox.warning(
                self, "Autostart",
                "Nie udało się zmienić ustawienia autostartu."
            )

    def open_about(self):
        from modules.about_dialog import AboutDialog
        dialog = AboutDialog(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
