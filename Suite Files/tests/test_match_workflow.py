import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from match_workflow import (
    MatchWorkflowPage,
    MatchWorkflowSettingsCard,
    STAGES,
    WORKFLOW_DEFAULTS,
    normalise_workflow_preferences,
)


class MatchWorkflowPreferenceTests(unittest.TestCase):
    def test_defaults_are_added_without_removing_other_configuration(self):
        original = {"ui_theme": "Dark", "highlights": {"before_seconds": 8}}
        updated = normalise_workflow_preferences(original)
        self.assertEqual(updated["ui_theme"], "Dark")
        self.assertEqual(updated["highlights"], {"before_seconds": 8})
        self.assertEqual(updated["match_workflow"], WORKFLOW_DEFAULTS)
        self.assertNotIn("match_workflow", original)

    def test_invalid_saved_values_fall_back_independently(self):
        updated = normalise_workflow_preferences({
            "match_workflow": {
                "camera_selection": "not-valid",
                "highlight_creation": "review",
                "highlight_review_layout": "individual",
                "combined_highlights": "ask",
                "full_match": "not-valid",
            }
        })
        values = updated["match_workflow"]
        self.assertEqual(values["camera_selection"], WORKFLOW_DEFAULTS["camera_selection"])
        self.assertEqual(values["highlight_creation"], "review")
        self.assertEqual(values["highlight_review_layout"], "individual")
        self.assertEqual(values["combined_highlights"], "ask")
        self.assertEqual(values["full_match"], WORKFLOW_DEFAULTS["full_match"])

    def test_each_workflow_setting_has_two_independent_choices(self):
        from match_workflow import WORKFLOW_CHOICES
        self.assertEqual(set(WORKFLOW_CHOICES), set(WORKFLOW_DEFAULTS))
        for choices in WORKFLOW_CHOICES.values():
            self.assertEqual(len(choices), 2)


class MatchWorkflowUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_stage_navigation_contains_four_consolidated_stages(self):
        page = MatchWorkflowPage()
        self.assertEqual(len(page.stage_buttons), len(STAGES))
        for key, _title, _description in STAGES:
            page.select_stage(key)
            self.assertEqual(page.selected_stage, key)
            self.assertTrue(page.stage_buttons[key].isChecked())
        page.deleteLater()

    def test_match_setup_exposes_match_name_and_home_away(self):
        page = MatchWorkflowPage()
        self.assertIsNotNone(page.match_name)
        self.assertEqual(set(page.venue_buttons), {"Home", "Away"})
        page.venue_buttons["Away"].click()
        self.assertEqual(page.selected_venue, "Away")
        self.assertTrue(page.venue_buttons["Away"].isChecked())
        self.assertFalse(page.venue_buttons["Home"].isChecked())
        page.deleteLater()

    def test_settings_card_presents_all_five_independent_controls(self):
        saved = []
        card = MatchWorkflowSettingsCard(
            {"match_workflow": WORKFLOW_DEFAULTS},
            saved.append,
        )
        self.assertEqual(set(card.controls), set(WORKFLOW_DEFAULTS))
        card.controls["highlight_review_layout"].setCurrentIndex(0)
        self.assertTrue(saved)
        self.assertEqual(saved[-1]["highlight_review_layout"], "individual")
        self.assertEqual(saved[-1]["camera_selection"], WORKFLOW_DEFAULTS["camera_selection"])
        card.deleteLater()


if __name__ == "__main__":
    unittest.main()
