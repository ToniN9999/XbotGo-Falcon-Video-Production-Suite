from __future__ import annotations

import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt, QRect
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

    def test_visible_mini_player_is_not_repositioned_when_reopened_for_next_clip(self):
        host = QWidget()
        panel = VideoPreviewPanel(host)
        try:
            with patch.object(panel, "_show_mini_player_window", wraps=panel._show_mini_player_window) as placement:
                panel.open_mini_player()
                self.app.processEvents()
                self.assertTrue(panel._mini_dialog.isVisible())
                panel.open_mini_player()
                self.app.processEvents()
                self.assertEqual(placement.call_count, 1)
        finally:
            panel.stop()
            panel.close()
            host.close()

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
            self.assertEqual(dialog.accept_clip_button.text(), "Accept")
            self.assertEqual(dialog.reject_clip_button.text(), "Reject")
            button_sizes = [
                (button.width(), button.height())
                for button in (
                    dialog.previous_clip_button, dialog.play_pause_button,
                    dialog.next_clip_button, dialog.accept_clip_button,
                    dialog.reject_clip_button, dialog.mute_button,
                )
            ]
            self.assertEqual(len(set(button_sizes)), 1)
            self.assertFalse(dialog.previous_clip_button.isEnabled())
            self.assertFalse(dialog.next_clip_button.isEnabled())
            self.assertEqual(dialog.position_slider.orientation(), Qt.Orientation.Horizontal)
            self.assertEqual(dialog.time_label.text(), "00:00 / 00:00")
            self.assertEqual(dialog.mute_button.text(), "Mute")

            review_actions = []
            panel.set_clip_review_callbacks(
                lambda: review_actions.append("accepted"),
                lambda: review_actions.append("rejected"),
            )
            dialog.accept_clip_button.click()
            dialog.reject_clip_button.click()
            self.assertEqual(review_actions, ["accepted", "rejected"])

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


class MiniPlayerDisplayPlacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    class FakeScreen:
        def __init__(self, full_geometry: QRect, work_geometry: QRect):
            self._full = full_geometry
            self._work = work_geometry

        def geometry(self):
            return self._full

        def availableGeometry(self):
            return self._work

    class FakeWindowHandle:
        def __init__(self):
            self.screen = None

        def setScreen(self, screen):
            self.screen = screen

    class FakeDialog:
        def __init__(self):
            self.handle = MiniPlayerDisplayPlacementTests.FakeWindowHandle()
            self.geometry = None
            self.fullscreen = False
            self.maximized = False

        def hide(self):
            pass

        def create(self):
            pass

        def windowHandle(self):
            return self.handle

        def setGeometry(self, geometry):
            self.geometry = geometry

        def showFullScreen(self):
            self.fullscreen = True

        def showMaximized(self):
            self.maximized = True

        def resize(self, *_args):
            pass

        def move(self, *_args):
            pass

        def show(self):
            pass

    def test_display_two_maximised_uses_available_work_area_and_keeps_taskbar(self):
        panel = VideoPreviewPanel()
        screen_one = self.FakeScreen(QRect(0, 0, 1920, 1080), QRect(0, 0, 1920, 1040))
        screen_two = self.FakeScreen(QRect(1920, 0, 1920, 1080), QRect(1920, 0, 1920, 1040))
        panel._available_screens = lambda: [screen_one, screen_two]
        panel._mini_window_mode = "display_2_maximized"
        dialog = self.FakeDialog()
        try:
            panel._show_mini_player_window(dialog)
            self.assertIs(dialog.handle.screen, screen_two)
            self.assertEqual(dialog.geometry, screen_two.availableGeometry())
            self.assertTrue(dialog.maximized)
            self.assertFalse(dialog.fullscreen)
        finally:
            panel.close()

    def test_display_two_fullscreen_uses_full_screen_geometry(self):
        panel = VideoPreviewPanel()
        screen_one = self.FakeScreen(QRect(0, 0, 1920, 1080), QRect(0, 0, 1920, 1040))
        screen_two = self.FakeScreen(QRect(1920, 0, 1920, 1080), QRect(1920, 0, 1920, 1040))
        panel._available_screens = lambda: [screen_one, screen_two]
        panel._mini_window_mode = "display_2_fullscreen"
        dialog = self.FakeDialog()
        try:
            panel._show_mini_player_window(dialog)
            self.assertIs(dialog.handle.screen, screen_two)
            self.assertEqual(dialog.geometry, screen_two.geometry())
            self.assertTrue(dialog.fullscreen)
            self.assertFalse(dialog.maximized)
        finally:
            panel.close()


if __name__ == "__main__":
    unittest.main()
