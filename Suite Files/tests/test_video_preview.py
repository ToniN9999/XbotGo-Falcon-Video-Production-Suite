from __future__ import annotations

import unittest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from xbotgo.ui.pages.video_preview import (
    MULTIMEDIA_AVAILABLE,
    VideoPreviewPanel,
)


@unittest.skipUnless(MULTIMEDIA_AVAILABLE, "Qt Multimedia is not available")
class MiniPlayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_mini_player_exposes_source_controls_and_controls_shared_audio(self):
        panel = VideoPreviewPanel()
        try:
            panel.open_mini_player()
            self.app.processEvents()
            dialog = panel._mini_dialog
            self.assertIsNotNone(dialog)
            self.assertEqual(dialog.windowTitle(), "XbotGO Mini Player")
            self.assertEqual(dialog.play_pause_button.text(), "Play")
            self.assertEqual(dialog.position_slider.orientation(), Qt.Orientation.Horizontal)
            self.assertEqual(dialog.time_label.text(), "00:00 / 00:00")
            self.assertEqual(dialog.mute_button.text(), "Mute")

            dialog.volume_slider.setValue(35)
            self.assertAlmostEqual(panel.audio_output.volume(), 0.35, places=2)
            dialog.mute_button.click()
            self.assertTrue(panel.audio_output.isMuted())
            self.assertEqual(dialog.mute_button.text(), "Unmute")
            dialog.mute_button.click()
            self.assertFalse(panel.audio_output.isMuted())
            self.assertEqual(dialog.mute_button.text(), "Mute")

            dialog.close()
            self.app.processEvents()
            self.assertIsNone(panel._mini_dialog)
        finally:
            panel.stop()
            panel.close()


if __name__ == "__main__":
    unittest.main()
