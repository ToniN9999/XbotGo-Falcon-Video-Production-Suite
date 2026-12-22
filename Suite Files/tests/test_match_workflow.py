"""Tests for Match Workflow preferences and stage-completion interactions."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from match_workflow import (
    MatchWorkflowSettingsCard,
    StageCompletionDialog,
    STAGES,
    WORKFLOW_CHOICES,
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
                "auto_advance": "unexpected",
                "auto_advance_delay_seconds": "30",
            }
        })
        values = updated["match_workflow"]
        self.assertEqual(values["camera_selection"], WORKFLOW_DEFAULTS["camera_selection"])
        self.assertEqual(values["highlight_creation"], "review")
        self.assertEqual(values["highlight_review_layout"], "individual")
        self.assertEqual(values["combined_highlights"], "ask")
        self.assertEqual(values["full_match"], WORKFLOW_DEFAULTS["full_match"])
        self.assertEqual(values["auto_advance"], "off")
        self.assertEqual(values["auto_advance_delay_seconds"], "10")

    def test_each_workflow_setting_has_two_independent_choices(self):
        self.assertEqual(set(WORKFLOW_CHOICES), set(WORKFLOW_DEFAULTS))
        for choices in WORKFLOW_CHOICES.values():
            self.assertEqual(len(choices), 2)

    def test_stage_order_matches_the_match_setup_process_guide(self):
        self.assertEqual(
            [stage[1] for stage in STAGES],
            ["Match Setup", "Camera Download", "Highlight Generation", "Full Match"],
        )


class MatchWorkflowUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_settings_card_presents_all_seven_independent_controls(self):
        saved = []
        card = MatchWorkflowSettingsCard({"match_workflow": WORKFLOW_DEFAULTS}, saved.append)
        self.assertEqual(set(card.controls), set(WORKFLOW_DEFAULTS))
        card.controls["highlight_review_layout"].setCurrentIndex(0)
        self.assertTrue(saved)
        self.assertEqual(saved[-1]["highlight_review_layout"], "individual")
        self.assertEqual(saved[-1]["camera_selection"], WORKFLOW_DEFAULTS["camera_selection"])
        self.assertEqual(saved[-1]["auto_advance"], "off")
        self.assertEqual(saved[-1]["auto_advance_delay_seconds"], "10")
        card.deleteLater()

    def test_completion_dialog_has_two_actions_and_no_countdown_by_default(self):
        dialog = StageCompletionDialog(
            None,
            "Camera Download Complete",
            "The recording is ready.",
            "Back to Match Setup",
            "Continue to Highlight Generation",
        )
        self.assertEqual(dialog.previous_button.text(), "Back to Match Setup")
        self.assertEqual(dialog.next_button.text(), "Continue to Highlight Generation")
        self.assertFalse(dialog.countdown_label.isVisible())
        self.assertFalse(dialog._timer.isActive())
        QTimer.singleShot(0, dialog.previous_button.click)
        self.assertEqual(dialog.exec(), StageCompletionDialog.PREVIOUS)
        self.assertFalse(dialog._timer.isActive())

    def test_previous_action_cancels_auto_advance_countdown(self):
        dialog = StageCompletionDialog(
            None,
            "Combined Highlights Complete",
            "The combined video is ready.",
            "Back to Camera Download",
            "Continue to Full Match",
            auto_advance=True,
            delay_seconds=5,
        )
        self.assertIn("(5)", dialog.next_button.text())
        self.assertTrue(dialog._timer.isActive())
        QTimer.singleShot(0, dialog.previous_button.click)
        self.assertEqual(dialog.exec(), StageCompletionDialog.PREVIOUS)
        self.assertFalse(dialog._timer.isActive())

    def test_countdown_automatically_selects_the_next_stage(self):
        dialog = StageCompletionDialog(
            None,
            "Full Match Complete",
            "The full match is ready.",
            "Back to Highlight Generation",
            "Finish and Return to Match Setup",
            auto_advance=True,
            delay_seconds=1,
        )
        dialog.show()
        QTest.qWait(1200)
        self.assertEqual(dialog.result(), StageCompletionDialog.NEXT)
        self.assertFalse(dialog._timer.isActive())


if __name__ == "__main__":
    unittest.main()
