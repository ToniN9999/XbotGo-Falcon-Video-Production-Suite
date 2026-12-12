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


if __name__ == "__main__":
    unittest.main()
