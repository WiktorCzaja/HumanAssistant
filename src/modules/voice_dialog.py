from PySide6.QtCore import Signal, QTimer
from PySide6.QtWidgets import (
    QDialog, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout,
    QLineEdit, QTextEdit
)

from modules.voice_engine import VoiceEngine
from modules.voice_worker import VoiceWorker
from modules.voice_commands import interpret_command


class VoiceDialog(QDialog):

    module_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.engine = VoiceEngine()
        self.worker = None
        self.pending_text = None
        self.pending_action = None
        self.selected_module = None

        self.setWindowTitle("Asystent głosowy")
        self.resize(760, 650)
        self.setMinimumSize(600, 550)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("Asystent głosowy")
        title.setStyleSheet(
            "font-size: 30px; font-weight: bold;"
        )
        layout.addWidget(title)

        self.status = QLabel("Jestem gotowy do pomocy.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.conversation = QTextEdit()
        self.conversation.setReadOnly(True)
        self.conversation.setPlainText(
            "Asystent: W czym mogę Ci pomóc?"
        )
        layout.addWidget(self.conversation)

        self.listen_button = QPushButton("Mów")
        self.listen_button.setMinimumHeight(80)
        self.listen_button.setStyleSheet(
            "font-size: 26px; font-weight: bold;"
        )
        self.listen_button.clicked.connect(self.listen)
        layout.addWidget(self.listen_button)

        row = QHBoxLayout()

        self.command_input = QLineEdit()
        self.command_input.setMaxLength(200)
        self.command_input.setPlaceholderText(
            "Wpisz polecenie..."
        )
        self.command_input.returnPressed.connect(
            self.submit_text
        )
        row.addWidget(self.command_input)

        self.send_button = QPushButton("Wykonaj")
        self.send_button.clicked.connect(self.submit_text)
        row.addWidget(self.send_button)

        layout.addLayout(row)

        examples = QLabel(
            "Przykładowe polecenia:\n"
            "Otwórz moje leki, Pokaż kalendarz, "
            "Moje zdrowie, Przypomnienia, "
            "Która godzina, Podaj datę, Pomoc."
        )
        examples.setWordWrap(True)
        layout.addWidget(examples)

        self.back_button = QPushButton("Powrót")
        self.back_button.clicked.connect(self.reject)
        layout.addWidget(self.back_button)

        self.finished.connect(self.cleanup)

        self.set_busy(True)
        self.status.setText(
            "Przygotowywanie asystenta..."
        )

        QTimer.singleShot(
            0, self.prepare_assistant
        )

    def prepare_assistant(self):
        if self.isVisible():
            self.start_worker("prepare")
        else:
            self.set_busy(False)

    def set_busy(self, busy):
        for widget in (
            self.listen_button,
            self.command_input,
            self.send_button,
            self.back_button
        ):
            widget.setEnabled(not busy)

    def append_message(self, author, text):
        cursor = self.conversation.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText("\n\n" + author + ": " + text)
        self.conversation.setTextCursor(cursor)
        self.conversation.ensureCursorVisible()

    def start_worker(self, action, text=""):
        if self.worker is not None:
            return

        self.set_busy(True)

        self.worker = VoiceWorker(
            self.engine, action, text, self
        )

        self.worker.status.connect(self.status.setText)
        self.worker.recognized.connect(self.receive_text)
        self.worker.failed.connect(self.show_error)
        self.worker.finished.connect(self.worker_finished)
        self.worker.start()

    def listen(self):
        self.start_worker("listen")

    def receive_text(self, text):
        self.pending_text = text

    def submit_text(self):
        if self.worker is not None:
            return

        text = self.command_input.text()
        self.command_input.clear()
        self.process_command(text)

    def process_command(self, text):
        self.append_message("Ty", text or "(brak mowy)")

        action, value = interpret_command(text)

        if action == "open":
            self.pending_action = ("open", value)
            reply = "Otwieram moduł: " + value

        elif action == "close":
            self.pending_action = ("close", None)
            reply = value

        else:
            reply = value

        self.append_message("Asystent", reply)
        self.start_worker("speak", reply)

    def show_error(self, message):
        self.append_message("Asystent", message)

    def worker_finished(self):
        worker = self.worker
        if worker is None:
            return

        worker.wait()
        worker.deleteLater()
        self.worker = None

        self.set_busy(False)

        if (
            self.engine.model is not None
            and self.engine.voice is not None
        ):
            self.status.setText(
                "Jestem gotowy do pomocy."
            )
        else:
            self.status.setText(
                "Modele nie są w pełni gotowe. "
                "Ponów próbę."
            )

        if self.pending_text is not None:
            text = self.pending_text
            self.pending_text = None
            self.process_command(text)
            return

        if self.pending_action is not None:
            action, value = self.pending_action
            self.pending_action = None

            if action == "open":
                self.selected_module = value
                self.accept()

            elif action == "close":
                self.accept()

    def reject(self):
        if self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)

    def cleanup(self, *args):
        if self.worker is None:
            self.engine.close()

        self.pending_text = None
        self.pending_action = None
        self.command_input.clear()
        self.conversation.clear()
