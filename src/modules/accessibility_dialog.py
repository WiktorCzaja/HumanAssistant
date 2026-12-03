from PySide6.QtWidgets import (
    QDialog, QLabel, QPushButton, QVBoxLayout,
    QComboBox, QCheckBox, QSpinBox, QMessageBox
)
from modules.accessibility import (
    DEFAULTS, load_preferences, save_preferences
)


class AccessibilityDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dostępność")
        self.setMinimumSize(320, 240)
        self.resize(650, 700)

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
        layout.setSpacing(12)

        self.scale = QComboBox()

        for value in (100, 115, 130, 150):
            self.scale.addItem(f"{value}%", value)

        layout.addWidget(QLabel("Wielkość tekstu"))
        layout.addWidget(self.scale)

        self.contrast = QCheckBox("Wysoki kontrast")
        self.buttons = QCheckBox("Powiększone przyciski")

        layout.addWidget(self.contrast)
        layout.addWidget(self.buttons)

        self.volume = QSpinBox()
        self.volume.setRange(0, 100)
        self.volume.setSuffix("%")
        layout.addWidget(QLabel("Głośność asystenta"))
        layout.addWidget(self.volume)

        self.speed = QSpinBox()
        self.speed.setRange(75, 125)
        self.speed.setSuffix("%")
        layout.addWidget(QLabel("Szybkość wypowiedzi"))
        layout.addWidget(self.speed)

        for text, action in (
            ("Zapisz ustawienia", self.save),
            ("Przywróć domyślne", self.reset),
            ("Anuluj", self.reject),
        ):
            button = QPushButton(text)
            button.clicked.connect(action)
            layout.addWidget(button)

        self.populate(load_preferences())

    def populate(self, values):
        self.scale.setCurrentIndex(
            self.scale.findData(values["text_scale"])
        )
        self.contrast.setChecked(values["high_contrast"])
        self.buttons.setChecked(values["large_buttons"])
        self.volume.setValue(values["voice_volume"])
        self.speed.setValue(values["voice_speed"])

    def reset(self):
        self.populate(DEFAULTS)

    def save(self):
        try:
            save_preferences({
                "text_scale": self.scale.currentData(),
                "high_contrast": self.contrast.isChecked(),
                "large_buttons": self.buttons.isChecked(),
                "voice_volume": self.volume.value(),
                "voice_speed": self.speed.value(),
            })
        except OSError:
            QMessageBox.warning(
                self, "Ustawienia",
                "Nie udało się zapisać preferencji."
            )
            return

        self.accept()
