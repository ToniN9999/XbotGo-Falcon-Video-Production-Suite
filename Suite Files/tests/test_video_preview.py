from __future__ import annotations

import unittest

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QWidget

from xbotgo.ui.pages.video_preview import (
    MULTIMEDIA_AVAILABLE,
    VideoPreviewPanel,
)


@unittest.skipUnless(MULTIMEDIA_AVAILABLE, "Qt Multimedia is not available")
class MiniPlayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    class FakePlayer:
        def __init__(self, position: int = 26000, duration: int = 180000):
            self.position_value = position
            self.duration_value = duration
            self.paused = False
            self.set_positions = []

        def position(self):
            return self.position_value

        def duration(self):
            return self.duration_value

        def pause(self):
            self.paused = True

        def setPosition(self, position):
            self.position_value = int(position)
            self.set_positions.append(int(position))

    def test_mini_player_stops_at_selected_clip_end_but_keeps_full_video_timeline(self):
        panel = VideoPreviewPanel()
        fake_player = self.FakePlayer(position=25500, duration=180000)
        panel.player = fake_player
        panel._mini_player_mode = True
        panel._mini_clip_limit_enabled = True
        panel._clip_start_ms = 12000
        panel._clip_end_ms = 25000
        panel.position_slider.setRange(0, 180000)

        try:
            panel._position_changed(25500)

            self.assertTrue(fake_player.paused)
            self.assertEqual(fake_player.position(), 25000)
            self.assertEqual(panel.position_slider.maximum(), 180000)
            self.assertEqual(panel.position_slider.value(), 25000)
            self.assertEqual(panel.time_label.text(), "00:25 / 03:00")

            # Manually seeking on the full source timeline permits unrestricted
            # playback so the user can locate a new marker outside this clip.
            panel._seek_main_position(42000)
            self.assertFalse(panel._mini_clip_limit_enabled)
            self.assertEqual(fake_player.position(), 42000)
        finally:
            panel.close()

    def test_mini_player_exposes_source_controls_and_controls_shared_audio(self):
        host = QWidget()
        host.colors = {"window": "#123456"}
        panel = VideoPreviewPanel(host)
        try:
            panel.open_mini_player()
            self.app.processEvents()
            dialog = panel._mini_dialog
            self.assertIsNotNone(dialog)
            self.assertEqual(dialog.windowTitle(), "XbotGO Mini Player")
            self.assertEqual(dialog.objectName(), "miniPlayerDialog")
            self.assertIn("background-color: #123456;", dialog.styleSheet())
            self.assertEqual(
                dialog.palette().color(QPalette.ColorRole.Window).name(),
                "#123456",
            )
            self.assertEqual(dialog.play_pause_button.text(), "Play")
            self.assertEqual(dialog.previous_clip_button.text(), "Previous")
            self.assertEqual(dialog.next_clip_button.text(), "Next")
            self.assertFalse(dialog.previous_clip_button.isEnabled())
            self.assertFalse(dialog.next_clip_button.isEnabled())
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
            host.close()


if __name__ == "__main__":
    unittest.main()
