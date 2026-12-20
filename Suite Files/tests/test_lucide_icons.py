import unittest

from lucide_icons import LUCIDE_ICONS, icon_for_label, icon_svg


class LucideIconTests(unittest.TestCase):
    def test_all_navigation_icons_are_available_as_svg(self):
        expected = {
            "workflow",
            "download",
            "scissors",
            "file-video",
            "scan-search",
            "settings",
            "scroll-text",
            "info",
        }
        self.assertTrue(expected.issubset(LUCIDE_ICONS))
        for name in expected:
            with self.subTest(icon=name):
                svg = icon_svg(name)
                self.assertIn("<svg", svg)
                self.assertIn('viewBox="0 0 24 24"', svg)
                self.assertIn('stroke-width="2.0"', svg)
                self.assertIn('stroke-linecap="round"', svg)
                self.assertIn('stroke-linejoin="round"', svg)

    def test_navigation_and_action_label_mappings(self):
        cases = {
            "Match Workflow": "workflow",
            "Browse…": "folder-open",
            "Camera Download": "download",
            "Create Combined Highlights": "film",
            "Create highlight clips": "scissors",
            "Export Full Match": "file-video",
            "Preview selected frame": "circle-play",
            "Play selected preview": "circle-play",
            "Clear display": "trash-2",
            "Open video": "play",
            "Open output folder": "folder-open",
            "Save Full Match settings": "save",
            "Stop Full Match": "circle-stop",
            "Select all": "list-checks",
            "Clear display": "trash-2",
            "Open log file": "file-text",
        }
        for label, expected_icon in cases.items():
            with self.subTest(label=label):
                self.assertEqual(icon_for_label(label), expected_icon)

    def test_unknown_icon_is_not_silently_substituted(self):
        self.assertEqual(icon_svg("not-a-lucide-icon"), "")

    def test_unknown_action_label_has_no_icon(self):
        self.assertIsNone(icon_for_label("Unmapped action"))

if __name__ == "__main__":
    unittest.main()
