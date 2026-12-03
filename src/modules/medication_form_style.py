
import re
from pathlib import Path
from modules.accessibility import load_preferences


def medication_form_style(original):
    prefs = load_preferences()
    scale = prefs["text_scale"] / 100
    contrast = prefs["high_contrast"]

    style = re.sub(
        r"font-size:\s*(\d+)px",
        lambda m: f"font-size: {round(int(m[1]) * scale)}px",
        original
    )

    folder = Path(__file__).resolve().parent.parent / "assets/icons"
    mode = "contrast" if contrast else "normal"

    up = (folder / f"arrow_up_{mode}.svg").as_posix()
    down = (folder / f"arrow_down_{mode}.svg").as_posix()

    width = round(36 * scale)
    height = round(24 * scale)
    icon = round(16 * scale)

    background = "#292929" if contrast else "#dceee8"
    border = "#ffffff" if contrast else "#b8d0c8"

    style += f"""
        QTimeEdit {{
            padding-right: {width + 8}px;
            min-height: {height * 2}px;
        }}

        QTimeEdit::up-button,
        QTimeEdit::down-button {{
            subcontrol-origin: border;
            width: {width}px;
            height: {height}px;
            background: {background};
            border: 1px solid {border};
        }}

        QTimeEdit::up-button {{
            subcontrol-position: top right;
        }}

        QTimeEdit::down-button {{
            subcontrol-position: bottom right;
        }}

        QTimeEdit::up-arrow {{
            image: url("{up}");
            width: {icon}px;
            height: {icon}px;
        }}

        QTimeEdit::down-arrow,
        QComboBox::down-arrow {{
            image: url("{down}");
            width: {icon}px;
            height: {icon}px;
        }}

        QComboBox {{
            padding-right: {width + 8}px;
        }}

        QComboBox::drop-down {{
            subcontrol-origin: border;
            subcontrol-position: top right;
            width: {width}px;
            background: {background};
            border-left: 1px solid {border};
        }}
    """

    if contrast:
        style += """
            QWidget {
                background-color: #000000;
                color: #ffffff;
            }

            QLineEdit, QComboBox, QTimeEdit,
            QTextEdit, QPushButton, QAbstractItemView {
                background-color: #151515;
                color: #ffffff;
                border: 2px solid #ffffff;
                selection-background-color: #ffff00;
                selection-color: #000000;
            }

            QPushButton:hover {
                background-color: #333333;
            }

            QPushButton:focus, QLineEdit:focus,
            QComboBox:focus, QTimeEdit:focus,
            QTextEdit:focus {
                border: 3px solid #ffff00;
            }

            QCheckBox::indicator {
                border: 2px solid white;
                background-color: black;
            }

            QCheckBox::indicator:checked {
                background-color: #ffff00;
                border: 4px solid white;
            }
        """

    from modules.checkbox_style import checkbox_style
    style += checkbox_style()
    return style
