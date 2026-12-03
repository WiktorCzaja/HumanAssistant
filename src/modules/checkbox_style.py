from pathlib import Path
from modules.accessibility import load_preferences


def checkbox_style():
    prefs = load_preferences()
    size = round(24 * prefs['text_scale'] / 100)
    contrast = prefs['high_contrast']
    border = '#ffffff' if contrast else '#246b60'
    bg = '#000000' if contrast else '#ffffff'
    selected = '#ffff00' if contrast else '#246b60'
    focus = '#ffff00' if contrast else '#246b60'
    icon = (Path(__file__).resolve().parent.parent / 'assets' / 'icons' / ('check_contrast.svg' if contrast else 'check_normal.svg')).as_posix()
    disabled = (Path(__file__).resolve().parent.parent / 'assets' / 'icons' / 'check_disabled.svg').as_posix()
    return f"""
    QCheckBox {{ spacing: 8px; min-height: {size+8}px; border: 2px solid transparent; }}
    QCheckBox:focus {{ border: 2px solid {focus}; }}
    QCheckBox::indicator {{ width: {size}px; height: {size}px; border: 2px solid {border}; border-radius: 3px; background-color: {bg}; image: none; }}
    QCheckBox::indicator:unchecked {{ background-color: {bg}; border: 2px solid {border}; image: none; }}
    QCheckBox::indicator:checked {{ background-color: {selected}; border: 2px solid {border}; image: url("{icon}"); }}
    QCheckBox::indicator:disabled {{ background-color: #bcbcbc; border: 2px solid #777777; }}
    QCheckBox::indicator:unchecked:disabled {{ image: none; background-color: #bcbcbc; border: 2px solid #777777; }}
    QCheckBox::indicator:checked:disabled {{ image: url("{disabled}"); background-color: #bcbcbc; border: 2px solid #777777; }}
    """
