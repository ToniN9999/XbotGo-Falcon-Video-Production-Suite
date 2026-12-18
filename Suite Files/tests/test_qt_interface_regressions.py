import os
import unittest

# Allow this UI regression test to run on build agents without a desktop session.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QFrame
from football_suite_qt import PAGES, SuiteWindow, LIGHT, DARK, BRAND_WORDMARK_PATH, FULL_LOGO_PATH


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

    def test_both_migration_columns_use_the_same_compact_top_aligned_layout(self):
        self.assertEqual(len(self.window.migration_columns), 2)
        for column in self.window.migration_columns:
            with self.subTest(column=column):
                self.assertEqual(column.spacing(), 6)
                self.assertTrue(column.alignment() & Qt.AlignmentFlag.AlignTop)

    def test_workspace_header_button_matches_dashboard_action_buttons(self):
        button = self.window.workspace_button
        self.assertEqual(button.text(), "Open existing workspace")
        self.assertEqual(button.objectName(), "secondaryButton")
        self.assertFalse(button.icon().isNull())

    def test_sidebar_uses_matching_wordmark_and_bottom_logo(self):
        self.assertTrue(BRAND_WORDMARK_PATH.is_file())
        self.assertTrue(FULL_LOGO_PATH.is_file())
        self.assertFalse(self.window.brand_wordmark_label.pixmap().isNull())
        self.assertFalse(self.window.sidebar_footer_logo.pixmap().isNull())
        self.assertEqual(self.window.sidebar.width(), 248)
        self.assertEqual(self.window.sidebar_footer_logo.width(), 212)
        self.assertEqual(self.window.sidebar_footer_logo.height(), 166)

    def test_about_page_no_longer_contains_the_large_logo(self):
        about_page = self.window.page_surfaces["About"][2]
        self.assertIsNone(about_page.findChild(QLabel, "aboutLogo"))
        cards = about_page.findChildren(QFrame, "card")
        self.assertEqual(len(cards), 3)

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
