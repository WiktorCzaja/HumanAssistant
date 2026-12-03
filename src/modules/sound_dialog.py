from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QCheckBox,
    QSpinBox, QPushButton, QMessageBox
)
from modules.sound_preferences import (
    load_sound_preferences, save_sound_preferences
)


class SoundDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dźwięki przypomnień")
        self.setMinimumSize(320, 240)
        self.resize(600, 550)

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
        enabled, volume = load_sound_preferences()

        self.enabled = QCheckBox("Włącz dźwięki przypomnień")
        self.enabled.setChecked(enabled)
        layout.addWidget(self.enabled)

        layout.addWidget(QLabel("Głośność"))

        self.volume = QSpinBox()
        self.volume.setRange(0, 100)
        self.volume.setSuffix("%")
        self.volume.setValue(volume)
        layout.addWidget(self.volume)

        self.sound = QSoundEffect(self)
        path = Path(__file__).resolve().parent.parent
        path = path / "assets" / "sounds" / "reminder.wav"
        self.sound.setSource(QUrl.fromLocalFile(str(path)))

        for text, action in (
            ("Odsłuchaj dźwięk", self.preview),
            ("Zapisz ustawienia", self.save),
            ("Przywróć domyślne", self.reset),
            ("Anuluj", self.reject),
        ):
            button = QPushButton(text)
            button.clicked.connect(action)
            layout.addWidget(button)

        self.finished.connect(self.sound.stop)

    def preview(self):
        self.sound.stop()

        if self.enabled.isChecked() and self.volume.value() > 0:
            self.sound.setVolume(self.volume.value() / 100)
            self.sound.play()

    def reset(self):
        self.sound.stop()
        self.enabled.setChecked(True)
        self.volume.setValue(70)

    def save(self):
        try:
            save_sound_preferences(
                self.enabled.isChecked(),
                self.volume.value()
            )
        except OSError:
            QMessageBox.warning(
                self, "Błąd",
                "Nie udało się zapisać ustawień."
            )
            return

        self.accept()
