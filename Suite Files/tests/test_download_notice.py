import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import football_suite


class StubVar:
    def __init__(self):
        self.value = None

    def set(self, value):
        self.value = value

    def get(self):
        return self.value or ""


class DownloadNoticeTests(unittest.TestCase):
    def _suite_stub(self):
        stub = SimpleNamespace()
        stub.video = StubVar()
        stub.full_video = StubVar()
        stub.video_base_name = StubVar()
        stub.video_base_name.set("Test Match")
        stub.full_video_base_name = StubVar()
        stub.status = StubVar()
        stub.clip_status = StubVar()
        stub.log_messages = []
        stub.workflow_refresh_calls = 0
        stub.completion_dialog_calls = []
        stub._log_event = lambda level, message: stub.log_messages.append((level, message))
        stub._show_download_completion = lambda message, success=True, warning=False: stub.completion_dialog_calls.append((message, success, warning))

        def refresh_workflow():
            stub.workflow_refresh_calls += 1

        stub._workflow_refresh = refresh_workflow
        return stub

    def test_success_dialog_lists_recording_count_and_destination(self):
        with tempfile.TemporaryDirectory() as td:
            recording = Path(td) / "Falcon Match.mp4"
            recording.write_bytes(b"video")
            stub = self._suite_stub()
            football_suite.Suite._on_download_complete(stub, td, [str(recording)])
            self.assertEqual(stub.video.value, str(recording))
            self.assertEqual(stub.full_video.value, str(recording))
            self.assertEqual(stub.workflow_refresh_calls, 1)
            self.assertEqual(len(stub.completion_dialog_calls), 1)
            message, success, warning = stub.completion_dialog_calls[0]
            self.assertTrue(success)
            self.assertFalse(warning)
            self.assertIn("1 recording(s)", message)
            self.assertIn(recording.name, message)
            self.assertIn(td, message)

    def test_partial_download_uses_warning_dialog_and_error_count(self):
        with tempfile.TemporaryDirectory() as td:
            recording = Path(td) / "Completed.mp4"
            recording.write_bytes(b"video")
            stub = self._suite_stub()
            football_suite.Suite._on_download_complete(stub, td, [str(recording)], errors=2)
            self.assertEqual(stub.workflow_refresh_calls, 1)
            self.assertEqual(len(stub.completion_dialog_calls), 1)
            message, success, warning = stub.completion_dialog_calls[0]
            self.assertFalse(success)
            self.assertTrue(warning)
            self.assertIn("2 recording(s) reported errors", message)


class DownloadDestinationPreviewTests(unittest.TestCase):
    def test_match_folder_edit_updates_both_visible_paths_and_downloader_target(self):
        with tempfile.TemporaryDirectory() as td:
            stub = SimpleNamespace()
            stub.match_name = StubVar()
            stub.match_name.set("Test")
            stub.dest = StubVar()
            stub.dest.set(td)
            stub.downloader_panel = SimpleNamespace(dest_var=StubVar())
            label_updates = []
            stub.folder_label = SimpleNamespace(
                configure=lambda **kwargs: label_updates.append(kwargs["text"])
            )

            football_suite.Suite._update_download_destination_display(stub)

            match_folder = Path(td) / "Test"
            raw_folder = match_folder / "Raw Files"
            self.assertEqual(
                label_updates[-1],
                f"Match folder: {match_folder}\\nDownload location: {raw_folder}",
            )
            self.assertEqual(stub.downloader_panel.dest_var.get(), str(raw_folder))


if __name__ == "__main__":
    unittest.main()
