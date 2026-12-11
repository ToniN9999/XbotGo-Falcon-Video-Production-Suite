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
        stub._log_event = lambda level, message: stub.log_messages.append((level, message))

        def refresh_workflow():
            stub.workflow_refresh_calls += 1

        stub._workflow_refresh = refresh_workflow
        return stub

    def test_success_dialog_lists_recording_count_and_destination(self):
        with tempfile.TemporaryDirectory() as td:
            recording = Path(td) / "Falcon Match.mp4"
            recording.write_bytes(b"video")
            stub = self._suite_stub()
            with patch.object(football_suite.messagebox, "showinfo") as showinfo:
                football_suite.Suite._on_download_complete(stub, td, [str(recording)])
            self.assertEqual(stub.video.value, str(recording))
            self.assertEqual(stub.full_video.value, str(recording))
            self.assertEqual(stub.workflow_refresh_calls, 1)
            args, _ = showinfo.call_args
            self.assertEqual(args[0], "Download complete")
            self.assertIn("1 recording(s)", args[1])
            self.assertIn(recording.name, args[1])
            self.assertIn(td, args[1])

    def test_partial_download_uses_warning_dialog_and_error_count(self):
        with tempfile.TemporaryDirectory() as td:
            recording = Path(td) / "Completed.mp4"
            recording.write_bytes(b"video")
            stub = self._suite_stub()
            with patch.object(football_suite.messagebox, "showwarning") as showwarning:
                football_suite.Suite._on_download_complete(stub, td, [str(recording)], errors=2)
            self.assertEqual(stub.workflow_refresh_calls, 1)
            args, _ = showwarning.call_args
            self.assertEqual(args[0], "Download finished with errors")
            self.assertIn("2 recording(s) reported errors", args[1])


if __name__ == "__main__":
    unittest.main()
