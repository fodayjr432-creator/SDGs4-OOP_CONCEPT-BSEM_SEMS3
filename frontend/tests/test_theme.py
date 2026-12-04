import inspect
import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from gui.styles import theme
from gui.styles.theme import (
    NIGHT,
    PALETTES,
    THEME_ORDER,
    build_qss,
    input_palette,
    palette,
)
from gui.components.stat_card import StatCard
from gui.pages import results_page
from gui.pages.results_page import ResultDialog


def luminance(hex_color):
    rgb = [
        int(hex_color[index:index + 2], 16) / 255.0
        for index in (1, 3, 5)
    ]
    linear = [
        value / 12.92 if value <= 0.04045
        else ((value + 0.055) / 1.055) ** 2.4
        for value in rgb
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(first, second):
    lighter = max(luminance(first), luminance(second))
    darker = min(luminance(first), luminance(second))
    return (lighter + 0.05) / (darker + 0.05)


class ThemePaletteTests(unittest.TestCase):
    def test_night_palette_matches_design_spec(self):
        self.assertEqual(NIGHT["bg"], "#0B1220")
        self.assertEqual(NIGHT["card"], "#111827")
        self.assertEqual(NIGHT["text"], "#E5E7EB")
        self.assertEqual(NIGHT["muted"], "#94A3B8")
        self.assertEqual(NIGHT["border"], "#1F2937")
        self.assertEqual(NIGHT["primary"], "#3B82F6")

    def test_night_text_is_readable(self):
        self.assertGreaterEqual(contrast_ratio(NIGHT["text"], NIGHT["bg"]), 7.0)
        self.assertGreaterEqual(contrast_ratio(NIGHT["text"], NIGHT["card"]), 7.0)
        self.assertGreaterEqual(contrast_ratio(NIGHT["muted"], NIGHT["bg"]), 4.5)
        self.assertGreaterEqual(contrast_ratio(NIGHT["muted"], NIGHT["card"]), 4.5)

    def test_input_palette_uses_white_inputs_in_every_theme(self):
        for name in THEME_ORDER:
            ip = input_palette(name)
            with self.subTest(theme=name):
                self.assertEqual(ip["background"], "#FFFFFF")
                self.assertGreaterEqual(
                    contrast_ratio(ip["text"], ip["background"]), 7.0
                )
                self.assertGreaterEqual(
                    contrast_ratio(ip["placeholder"], ip["background"]), 3.0
                )
                self.assertGreaterEqual(
                    contrast_ratio(ip["disabled_text"], ip["disabled"]), 3.0
                )

    def test_build_qss_styles_dialogs_tabs_and_pickers(self):
        for name in THEME_ORDER:
            qss = build_qss(name)
            with self.subTest(theme=name):
                self.assertIn("QDialog", qss)
                self.assertIn("QMessageBox", qss)
                self.assertIn("QTabBar::tab", qss)
                self.assertIn("QCalendarWidget", qss)
                self.assertIn("QMenu", qss)

    def test_all_four_themes_are_preserved(self):
        self.assertEqual(
            set(PALETTES), {"Light", "Dark Sidebar", "Emerald", "Night"}
        )
        self.assertEqual(THEME_ORDER, ["Light", "Dark Sidebar", "Emerald", "Night"])


class ThemeRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._original_theme = theme._CURRENT_THEME

    def tearDown(self):
        theme._CURRENT_THEME = self._original_theme

    def test_stat_card_restyles_on_theme_change(self):
        card = StatCard("Total Students", "0", "users")
        theme._CURRENT_THEME = "Night"
        card._refresh_styles()
        self.assertIn(NIGHT["card"], card.styleSheet())
        card.deleteLater()

    def test_result_dialog_uses_palette_not_hardcoded_colours(self):
        state = SimpleNamespace(load_records=lambda: [], programmes=[], examinations=[])
        theme._CURRENT_THEME = "Night"
        dialog = ResultDialog(state)
        group_style = dialog.student_group.styleSheet()
        self.assertIn(NIGHT["text"], group_style)
        self.assertNotIn("#172033", group_style)
        self.assertIn(NIGHT["muted"], dialog.student_name.styleSheet())
        self.assertIn(NIGHT["primary"], dialog.grade_preview.styleSheet())
        dialog.deleteLater()

    def test_student_portal_heading_is_not_hardcoded(self):
        source = inspect.getsource(
            __import__("gui.pages.student_portal_page", fromlist=["x"])
        )
        self.assertNotIn("#172033", source)

    def test_results_page_has_no_hardcoded_dark_text(self):
        source = inspect.getsource(results_page)
        self.assertNotIn("#172033", source)
        self.assertNotIn("#64748B", source)


if __name__ == "__main__":
    unittest.main()