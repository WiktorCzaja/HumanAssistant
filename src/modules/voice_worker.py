from PySide6.QtCore import QThread, Signal


class VoiceWorker(QThread):

    recognized = Signal(str)
    spoken = Signal()
    status = Signal(str)
    failed = Signal(str)

    def __init__(
        self, engine, action,
        text="", parent=None
    ):
        super().__init__(parent)

        if action not in ("prepare", "listen", "speak"):
            raise ValueError("Nieznana operacja.")

        self.engine = engine
        self.action = action
        self.text = text

    def run(self):
        try:
            if self.action == "prepare":
                self.status.emit(
                    "Przygotowywanie asystenta..."
                )
                self.engine.prepare()

            elif self.action == "listen":
                self.status.emit(
                    "Przygotowywanie mikrofonu..."
                )

                self.engine.load_model()

                text = self.engine.listen(
                    15,
                    on_ready=lambda: self.status.emit(
                        "Słucham. Mów teraz."
                    )
                )

                self.recognized.emit(text)

            elif self.action == "speak":
                self.status.emit(
                    "Asystent odpowiada..."
                )

                self.engine.speak(self.text)
                self.spoken.emit()

        except Exception:
            if self.action == "prepare":
                self.failed.emit(
                    "Nie udało się przygotować modeli. "
                    "Możesz ponowić próbę."
                )

            elif self.action == "listen":
                self.failed.emit(
                    "Nie udało się rozpoznać mowy."
                )
            else:
                self.failed.emit(
                    "Nie udało się odtworzyć głosu."
                )

        finally:
            self.text = ""
