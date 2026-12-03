
from PySide6.QtCore import QSettings


def load_sound_preferences():
    store = QSettings("HumanAssistant", "HumanAssistant")

    try:
        enabled = store.value(
            "sound/enabled", True, type=bool
        )
        volume = store.value(
            "sound/volume", 70, type=int
        )
    except (ValueError, TypeError):
        enabled, volume = True, 70

    return enabled, max(0, min(100, volume))


def save_sound_preferences(enabled, volume):
    store = QSettings("HumanAssistant", "HumanAssistant")
    store.setValue("sound/enabled", bool(enabled))
    store.setValue("sound/volume", max(0, min(100, int(volume))))
    store.sync()

    if store.status() != QSettings.Status.NoError:
        raise OSError("Nie udalo sie zapisac ustawien dzwieku.")


def play_reminder(sound):
    enabled, volume = load_sound_preferences()

    if enabled and volume > 0:
        sound.setVolume(volume / 100)
        sound.play()
