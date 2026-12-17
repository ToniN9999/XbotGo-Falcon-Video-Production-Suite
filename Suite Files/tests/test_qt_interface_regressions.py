import os
import unittest

# Allow this UI regression test to run on build agents without a desktop session.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from football_suite_qt import PAGES, SuiteWindow, LIGHT, DARK, LIGHT_LOGO_PATH, FULL_LOGO_PATH


class QtInterfaceRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.window = SuiteWindow()

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.window.deleteLater()
        cls.app.processEvents()

    def test_every_navigation_page_is_registered_by_name(self):
        expected = {title for title, _description, _icon in PAGES}
        self.assertEqual(set(self.window.page_widgets), expected)

    def test_about_and_logs_navigation_select_the_correct_page(self):
        for title in ("About", "Logs", "Settings", "Match Workflow"):
            with self.subTest(page=title):
                self.window.navigate(title)
                self.assertIs(
                    self.window.stack.currentWidget(),
                    self.window.page_widgets[title],
                )
                self.assertEqual(self.window.header_title.text(), title)

    def test_workspace_header_button_matches_dashboard_action_buttons(self):
        button = self.window.workspace_button
        self.assertEqual(button.text(), "Open existing workspace")
        self.assertEqual(button.objectName(), "secondaryButton")
        self.assertFalse(button.icon().isNull())

    def test_about_logo_uses_the_correct_asset_for_each_theme(self):
        self.window.theme_name = "Light"
        self.assertEqual(
            self.window._about_logo_path(),
            LIGHT_LOGO_PATH if LIGHT_LOGO_PATH.is_file() else FULL_LOGO_PATH,
        )
        self.window.theme_name = "Dark"
        self.assertEqual(self.window._about_logo_path(), FULL_LOGO_PATH)

    def test_labels_do_not_paint_over_card_surfaces(self):
        stylesheet = self.window.styleSheet()
        self.assertIn("QMainWindow { background-color:", stylesheet)
        self.assertIn("QWidget { background: transparent;", stylesheet)
        self.assertIn("QWidget#appRoot", stylesheet)
        self.assertIn("QWidget#contentWrap", stylesheet)
        self.assertIn("QWidget#pageSurface", stylesheet)
        self.assertIn("QScrollArea#pageScroll QWidget#qt_scrollarea_viewport", stylesheet)

    def test_light_and_dark_surfaces_receive_their_theme_background(self):
        for theme, colors in (("Light", LIGHT), ("Dark", DARK)):
            with self.subTest(theme=theme):
                self.window.colors = colors
                self.window._apply_theme()
                widgets = [
                    self.window.app_root,
                    self.window.content_wrap,
                    self.window.stack,
                ]
                for scroll, viewport, page in self.window.page_surfaces.values():
                    widgets.extend((scroll, viewport, page))
                for widget in widgets:
                    self.assertEqual(
                        widget.palette().color(widget.backgroundRole()).name(),
                        colors["window"],
                    )
                stylesheet = self.window.styleSheet()
                self.assertIn(f"background-color: {colors['window']};", stylesheet)
                self.assertIn("QWidget#appRoot", stylesheet)


if __name__ == "__main__":
    unittest.main()
