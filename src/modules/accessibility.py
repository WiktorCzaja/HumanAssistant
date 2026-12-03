from PySide6.QtCore import QSettings


DEFAULTS = {
    "text_scale": 100,
    "high_contrast": False,
    "large_buttons": False,
    "voice_volume": 100,
    "voice_speed": 100,
}


def settings():
    return QSettings(
        "HumanAssistant", "HumanAssistant"
    )


def validate(name, value):
    default = DEFAULTS[name]

    if isinstance(default, bool):
        return value if isinstance(value, bool) else default

    try:
        value = int(value)
    except (ValueError, TypeError):
        return default

    if name == "text_scale":
        return value if value in (100, 115, 130, 150) else default

    if name == "voice_volume":
        return max(0, min(100, value))

    if name == "voice_speed":
        return max(75, min(125, value))

    return default


def load_preferences():
    store = settings()
    result = {}

    for name, default in DEFAULTS.items():
        try:
            value = store.value(
                "accessibility/" + name,
                default,
                type=type(default)
            )
        except (ValueError, TypeError):
            value = default

        result[name] = validate(name, value)

    return result


def save_preferences(values):
    store = settings()

    for name, default in DEFAULTS.items():
        value = validate(
            name, values.get(name, default)
        )
        store.setValue(
            "accessibility/" + name, value
        )

    store.sync()

    if store.status() != QSettings.Status.NoError:
        raise OSError("Nie udalo sie zapisac ustawien.")


def reset_preferences():
    save_preferences(DEFAULTS)


def accessible_table_style(original):
    import re

    prefs = load_preferences()
    scale = prefs["text_scale"] / 100

    style = re.sub(
        r"font-size:\s*(\d+)px",
        lambda m: f"font-size: {round(int(m[1]) * scale)}px",
        original
    )

    if prefs["high_contrast"]:
        style += """
            QTableWidget {
                background-color: #151515;
                alternate-background-color: #292929;
                color: white;
                gridline-color: #888888;
                selection-background-color: #ffff00;
                selection-color: black;
            }
            QHeaderView::section {
                background-color: #333333;
                color: white;
                border: 1px solid #aaaaaa;
            }
        """

    return style


def accessible_status_color(color):
    if not load_preferences()["high_contrast"]:
        return color

    return {
        "#247344": "#90ee90",
        "#946200": "#ffdd66",
        "#205ca8": "#90caff",
        "#246b60": "#80e5d5",
        "#a52532": "#ff9999",
        "#666666": "#cccccc",
        "#20352f": "#ffffff",
    }.get(color, color)
