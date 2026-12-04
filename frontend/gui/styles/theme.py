"""Application theme palettes and global stylesheet generation.

Defines four switchable themes (Light, Dark Sidebar, Emerald, Night) with a
single central palette each. ``build_qss`` renders the global QSS from a
palette, and ``apply_theme`` applies it to the QApplication and persists the
choice with QSettings. ``theme_signal`` lets components restyle live when the
theme changes.
"""

from PyQt6.QtCore import QObject, pyqtSignal, QSettings

_SETTINGS = QSettings("SDG4", "ExamResults")
_THEME_KEY = "theme"
_DEFAULT_THEME = "Light"
_CURRENT_THEME = _DEFAULT_THEME

LIGHT = {
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "primary_pressed": "#1E40AF",
    "bg": "#F5F7FB",
    "card": "#FFFFFF",
    "text": "#172033",
    "muted": "#64748B",
    "border": "#E5EAF2",
    "sidebar_bg": "#FFFFFF",
    "sidebar_text": "#64748B",
    "sidebar_hover_bg": "#F1F5F9",
    "sidebar_hover_text": "#172033",
    "sidebar_active_bg": "#2563EB",
    "sidebar_active_text": "#FFFFFF",
    "brand_panel_bg": "#F5F7FB",
    "brand_text": "#172033",
    "brand_muted": "#64748B",
    "tint_bg": "#DBEAFE",
    "tint_text": "#1E3A8A",
    "danger": "#DC2626",
    "success": "#16A34A",
}


def _derive(base, overrides):
    merged = dict(base)
    merged.update(overrides)
    return merged


DARK_SIDEBAR = _derive(LIGHT, {
    "sidebar_bg": "#0F172A",
    "sidebar_text": "#94A3B8",
    "sidebar_hover_bg": "#1E293B",
    "sidebar_hover_text": "#F1F5F9",
    "brand_panel_bg": "#0F172A",
    "brand_text": "#F8FAFC",
    "brand_muted": "#94A3B8",
})

EMERALD = _derive(LIGHT, {
    "primary": "#0F766E",
    "primary_hover": "#115E59",
    "bg": "#F3F8F7",
    "brand_panel_bg": "#E6F4F1",
    "sidebar_hover_bg": "#E6F4F1",
    "sidebar_hover_text": "#134E4A",
    "tint_bg": "#CCFBF1",
    "tint_text": "#134E4A",
})

NIGHT = _derive(LIGHT, {
    "primary": "#3B82F6",
    "bg": "#0B1220",
    "card": "#111827",
    "text": "#E5E7EB",
    "muted": "#94A3B8",
    "border": "#1F2937",
    "sidebar_bg": "#0F172A",
    "sidebar_text": "#94A3B8",
    "sidebar_hover_bg": "#1E293B",
    "sidebar_hover_text": "#F1F5F9",
    "brand_panel_bg": "#0B1220",
    "brand_text": "#F1F5F9",
    "brand_muted": "#94A3B8",
    "tint_bg": "#1E3A8A",
    "tint_text": "#DBEAFE",
})

PALETTES: dict[str, dict[str, str]] = {
    "Light": LIGHT,
    "Dark Sidebar": DARK_SIDEBAR,
    "Emerald": EMERALD,
    "Night": NIGHT,
}

THEME_ORDER = ["Light", "Dark Sidebar", "Emerald", "Night"]


class ThemeSignal(QObject):
    changed = pyqtSignal(str)


theme_signal = ThemeSignal()


def palette(name=None):
    if name is None:
        name = _CURRENT_THEME
    return PALETTES.get(name, PALETTES[_DEFAULT_THEME])


def input_palette(name=None):
    """Return contrasting colors for form controls in every theme."""
    name = _CURRENT_THEME if name is None else name
    p = palette(name)
    if name in ("Dark Sidebar", "Night"):
        return {
            "background": "#FFFFFF",
            "text": "#172033",
            "placeholder": "#64748B",
            "border": "#CBD5E1",
            "disabled": "#E5E7EB",
            "disabled_text": "#64748B",
        }
    return {
        "background": "#FFFFFF",
        "text": p["text"],
        "placeholder": p["muted"],
        "border": p["border"],
        "disabled": "#F1F5F9",
        "disabled_text": p["muted"],
    }


def build_qss(name=_DEFAULT_THEME) -> str:
    """Render the global stylesheet from the given theme palette."""
    p = palette(name)
    ip = input_palette(name)
    return f"""
* {{
    font-family: "Segoe UI";
    font-size: 14px;
    color: {p['text']};
}}
QWidget#root {{
    background: {p['bg']};
}}
QMainWindow {{
    background: {p['bg']};
}}
QLabel#pageTitle {{
    font-size: 22px;
    font-weight: 700;
    color: {p['text']};
}}
QLabel#muted {{
    color: {p['muted']};
}}
QPushButton {{
    background: {p['primary']};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: {p['primary_hover']};
}}
QPushButton:pressed {{
    background: {p['primary_pressed']};
}}
QPushButton#secondary {{
    background: {p['bg']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 600;
}}
QPushButton#danger {{
    background: {p['danger']};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 600;
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit,
QTextEdit, QPlainTextEdit {{
    background: {ip['background']};
    border: 1px solid {ip['border']};
    border-radius: 8px;
    padding: 8px;
    color: {ip['text']};
    selection-background-color: {p['primary']};
    selection-color: white;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QDateEdit:focus, QDateTimeEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 2px solid {p['primary']};
}}
QLineEdit::placeholder, QTextEdit::placeholder, QPlainTextEdit::placeholder {{
    color: {ip['placeholder']};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled,
QDoubleSpinBox:disabled, QDateEdit:disabled, QDateTimeEdit:disabled,
QTextEdit:disabled, QPlainTextEdit:disabled {{
    background: {ip['disabled']};
    color: {ip['disabled_text']};
    border: 1px solid {ip['border']};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background: {ip['background']};
    color: {ip['text']};
    border: 1px solid {ip['border']};
    selection-background-color: {p['primary']};
    selection-color: white;
    outline: none;
}}
QFrame#card {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 12px;
}}
QTableWidget {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    gridline-color: {p['border']};
}}
QHeaderView::section {{
    background: {p['bg']};
    border: none;
    border-bottom: 1px solid {p['border']};
    padding: 9px;
    font-weight: 700;
    font-size: 13px;
    color: {p['muted']};
}}
QTableWidget::item {{
    padding: 7px;
    border: none;
}}
QTableWidget::item:selected {{
    background: {p['tint_bg']};
    color: {p['tint_text']};
}}
QDialog {{
    background: {p['bg']};
    color: {p['text']};
}}
QMessageBox {{
    background: {p['card']};
}}
QMessageBox QLabel {{
    color: {p['text']};
    background: transparent;
}}
QCheckBox, QRadioButton {{
    color: {p['text']};
    spacing: 6px;
}}
QGroupBox {{
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 8px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: {p['muted']};
}}
QTabWidget::pane {{
    border: 1px solid {p['border']};
    background: {p['bg']};
}}
QTabBar::tab {{
    background: {p['bg']};
    color: {p['muted']};
    border: 1px solid {p['border']};
    padding: 8px 14px;
    margin-right: 2px;
}}
QTabBar::tab:hover {{
    background: {p['sidebar_hover_bg']};
    color: {p['sidebar_hover_text']};
}}
QTabBar::tab:selected {{
    background: {p['card']};
    color: {p['text']};
}}
QTabBar::tab:selected:hover {{
    background: {p['card']};
    color: {p['text']};
}}
QMenu {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 24px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background: {p['primary']};
    color: white;
}}
QMenu::separator {{
    height: 1px;
    background: {p['border']};
    margin: 4px 8px;
}}
QToolTip {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
}}
QCalendarWidget QWidget {{
    background: {p['card']};
    color: {p['text']};
}}
QCalendarWidget QAbstractItemView {{
    background: {p['card']};
    color: {p['text']};
    selection-background-color: {p['primary']};
    selection-color: white;
    outline: none;
}}
QCalendarWidget QToolButton {{
    background: transparent;
    color: {p['text']};
    border: none;
    padding: 4px;
}}
QCalendarWidget QToolButton:hover {{
    background: {p['sidebar_hover_bg']};
}}
QCalendarWidget QSpinBox {{
    background: {ip['background']};
    color: {ip['text']};
    border: 1px solid {ip['border']};
}}
QCalendarWidget QHeaderView::section {{
    background: {p['bg']};
    color: {p['muted']};
    border: none;
    padding: 4px;
}}
QScrollBar:vertical {{
    background: {p['bg']};
    width: 12px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {p['border']};
    border-radius: 6px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {p['muted']};
}}
QScrollBar:horizontal {{
    background: {p['bg']};
    height: 12px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: {p['border']};
    border-radius: 6px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {p['muted']};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0;
    width: 0;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}
"""


THEME_QSS = build_qss(_DEFAULT_THEME)


def apply_theme(app, name=_DEFAULT_THEME):
    """Apply the theme to ``app``, persist it, and notify components."""
    if name not in PALETTES:
        name = _DEFAULT_THEME
    global _CURRENT_THEME
    _CURRENT_THEME = name
    app.setStyleSheet(build_qss(name))
    _SETTINGS.setValue(_THEME_KEY, name)
    theme_signal.changed.emit(name)
    return name


def load_theme(app):
    """Load the persisted theme (default Light) and apply it to ``app``."""
    name = _SETTINGS.value(_THEME_KEY, _DEFAULT_THEME)
    if not isinstance(name, str) or name not in PALETTES:
        name = _DEFAULT_THEME
    return apply_theme(app, name)
