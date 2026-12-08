"""Regression tests for the integrated Falcon download retry/resume flow."""
import os
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import falcon_sync as fs


class _Response:
    def __init__(self, status, body, disconnect_after_first_chunk=False):
        self.status = status
        self.body = body
        self.disconnect_after_first_chunk = disconnect_after_first_chunk
        self.read_count = 0

    def read(self, amount=None):
        if self.disconnect_after_first_chunk:
            if self.read_count == 0:
                self.read_count += 1
                return self.body[:fs.CHUNK]
            raise ConnectionResetError("simulated Falcon power loss")
        if self.read_count:
            return b""
        self.read_count += 1
        return self.body


class _Connection:
    get_count = 0
    payload = b""
    range_headers = []

    def __init__(self, *args, **kwargs):
        self.range_header = "bytes=0-"

    def request(self, method, path, headers=None):
        self.range_header = (headers or {}).get("Range", "bytes=0-")
        type(self).range_headers.append(self.range_header)

    def getresponse(self):
        type(self).get_count += 1
        start = int(self.range_header.split("=", 1)[1].split("-", 1)[0])
        if type(self).get_count == 1:
            return _Response(200, type(self).payload, disconnect_after_first_chunk=True)
        return _Response(206, type(self).payload[start:])

    def close(self):
        pass


class FalconDownloadReconnectTests(unittest.TestCase):
    def setUp(self):
        self.payload = (b"A" * fs.CHUNK) + (b"B" * fs.CHUNK)
        _Connection.payload = self.payload
        _Connection.get_count = 0
        _Connection.range_headers = []
        self.head_calls = 0
        self.logs = []
        self.prompts = []

        def request(ip, method, path, headers=None, retries=3):
            if method != "HEAD":
                raise AssertionError(f"Unexpected request method: {method}")
            self.head_calls += 1
            if self.head_calls == 1:
                raise ConnectionResetError("simulated Falcon power loss before transfer")
            return 200, {"Content-Length": str(len(self.payload))}, b""

        self.request_patch = patch.object(fs, "request", side_effect=request)
        self.connection_patch = patch.object(fs.http.client, "HTTPConnection", _Connection)
        self.request_patch.start()
        self.connection_patch.start()
        fs._local.conn = None
        fs._local.ip = None

    def tearDown(self):
        self.request_patch.stop()
        self.connection_patch.stop()
        fs._local.conn = None
        fs._local.ip = None

    def test_reprompts_and_resumes_partial_file_after_camera_returns(self):
        def prompt(reason, attempt):
            self.prompts.append((reason, attempt))
            return True

        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "recording.mp4"
            fs.download("192.168.1.238", "/20261205/recording.mp4", str(target),
                        progress=lambda *args: None, cancel=threading.Event(),
                        log=self.logs.append, reconnect_prompt=prompt)
            self.assertEqual(target.read_bytes(), self.payload)

        self.assertEqual(self.head_calls, 2)
        self.assertEqual(_Connection.get_count, 2)
        self.assertEqual(len(self.prompts), 2)
        self.assertEqual(_Connection.range_headers, ["bytes=0-", "bytes=1048576-"])
        self.assertTrue(any("connection restored" in line.lower() for line in self.logs))

    def test_cancel_choice_stops_before_get_request(self):
        def prompt(reason, attempt):
            self.prompts.append((reason, attempt))
            return False

        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "recording.mp4"
            with self.assertRaises(fs.Cancelled):
                fs.download("192.168.1.238", "/20261205/recording.mp4", str(target),
                            progress=lambda *args: None, cancel=threading.Event(),
                            log=self.logs.append, reconnect_prompt=prompt)
        self.assertEqual(_Connection.get_count, 0)
        self.assertEqual(len(self.prompts), 1)


if __name__ == "__main__":
    unittest.main()
