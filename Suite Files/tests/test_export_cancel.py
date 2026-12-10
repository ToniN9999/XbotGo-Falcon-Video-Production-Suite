import tempfile
import subprocess
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import falcon_combined_export as combined
import falcon_full_match_export as full_match


class FakeStdout:
    def __init__(self, process):
        self.process = process

    def __iter__(self):
        count = 0
        while not self.process.terminated and count < 200:
            time.sleep(0.02)
            yield f"out_time_ms={count * 100000}\n"
            count += 1

    def close(self):
        pass


class FakeStderr:
    def readlines(self):
        return []

    def close(self):
        pass


class FakeProcess:
    def __init__(self, *args, **kwargs):
        self.terminated = False
        self.returncode = None
        self.stdout = FakeStdout(self)
        self.stderr = FakeStderr()

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.terminated = True
        self.returncode = -9

    def wait(self, timeout=None):
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


class FakeDiagnosticProcess:
    """Minimal Popen replacement that waits until the cancellation event fires."""
    def __init__(self, *args, **kwargs):
        self.returncode = None
        self.terminated = False

    def poll(self):
        return self.returncode

    def communicate(self, timeout=None):
        if self.terminated:
            return "", "terminated by test"
        time.sleep(min(timeout or 0.05, 0.05))
        raise subprocess.TimeoutExpired("fake-diagnostic", timeout)

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.terminated = True
        self.returncode = -9



class ExportCancellationTests(unittest.TestCase):
    def _run_cancelled(self, module, runner, exception_type, output):
        output.write_bytes(b"partial output")
        event = threading.Event()
        timer = threading.Timer(0.2, event.set)
        timer.start()
        module._CANCEL_CONTEXT.event = event
        try:
            with patch("subprocess.Popen", FakeProcess):
                with self.assertRaises(exception_type):
                    runner(output)
        finally:
            module._CANCEL_CONTEXT.event = None
            timer.cancel()
        self.assertFalse(output.exists())

    def test_combined_render_terminates_and_removes_partial_output(self):
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "combined.partial.mp4"
            self._run_cancelled(
                combined,
                lambda target: combined._execute(["fake-ffmpeg", str(target)], 10),
                combined.ExportCancelled,
                output,
            )

    def test_full_match_render_terminates_and_removes_partial_output(self):
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "full.partial.mp4"
            self._run_cancelled(
                full_match,
                lambda target: full_match._run_progress(["fake-ffmpeg", str(target)], 10, None, "test", 0, 1),
                full_match.FullMatchExportCancelled,
                output,
            )

    def test_full_match_diagnostic_process_is_interrupted_by_stop(self):
        event = threading.Event()
        timer = threading.Timer(0.15, event.set)
        timer.start()
        full_match._CANCEL_CONTEXT.event = event
        try:
            with patch("subprocess.Popen", FakeDiagnosticProcess):
                with self.assertRaises(full_match.FullMatchExportCancelled):
                    full_match._capture_cancellable(["fake-ffmpeg", "-version"], timeout=5)
        finally:
            full_match._CANCEL_CONTEXT.event = None
            timer.cancel()

    def test_nvdec_nvenc_smoke_test_propagates_stop(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source.mp4"
            source.write_bytes(b"test source placeholder")
            full_match._CANCEL_CONTEXT.event = threading.Event()
            with patch.object(full_match, "_capture_cancellable",
                              side_effect=full_match.FullMatchExportCancelled("stopped")):
                try:
                    with self.assertRaises(full_match.FullMatchExportCancelled):
                        full_match._nvdec_nvenc_smoke_test("fake-ffmpeg", source)
                finally:
                    full_match._CANCEL_CONTEXT.event = None


if __name__ == "__main__":
    unittest.main()