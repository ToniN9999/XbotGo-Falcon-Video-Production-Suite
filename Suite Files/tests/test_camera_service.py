from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

import falcon_sync
from xbotgo.core.cancellation import CancellationToken
from xbotgo.core.errors import TaskCancelled
from xbotgo.core.models import CameraConnection, CameraSearchResult, DownloadBatchResult, Recording
from xbotgo.services.camera_service import CameraService


class FakeReport:
    def __init__(self, retry: bool = True) -> None:
        self.events = []
        self.logs = []
        self.retry = retry

    def progress(self, fraction, stage, message="", **kwargs) -> None:
        self.events.append((fraction, stage, message))

    def log(self, level, message) -> None:
        self.logs.append((level, message))

    def ask_user(self, title, message, default_answer=False) -> bool:
        self.logs.append(("PROMPT", title + ": " + message))
        return self.retry


class FakeFalconEngine:
    Cancelled = falcon_sync.Cancelled

    def __init__(self) -> None:
        self.searched_ip = None
        self.config_path = None
        self.download_calls = []
        self.scan_day_calls = 0
        day = (dt.date.today() - dt.timedelta(days=1)).strftime("%Y%m%d")
        self.recording = {
            "day": day,
            "file": f"VID_{day}_101112_01_01.mp4",
            "size": 6,
            "duration": 125.0,
            "match_id": 42,
            "data_files": ["VID_20261217_101112_01_01.mark", "VID_20261217_101112_01_01.track"],
        }

    @staticmethod
    def human(value):
        return f"{value} B"

    def find_camera(self, state, forced_ip=None, log=None, days=5, progress=None, cancel=None):
        self.searched_ip = forced_ip
        if progress:
            progress(1, 1, True)
        return forced_ip or "192.168.1.238"

    def find_days(self, ip, days, only_date=None, log=None, cancel=None):
        return [self.recording["day"]]

    def scan_day(self, ip, day, progress=None, cancel=None, method_callback=None,
                 diagnostic_callback=None, config_path=None):
        self.config_path = config_path
        self.scan_day_calls += 1
        if progress:
            progress(day, 1.0)
        return [dict(self.recording)]

    def match_info(self, ip, match_id, cache):
        return {"MatchInfo": {"MatchName": "Magpies v United"}}

    def download(self, ip, remote_path, dest_path, progress=None, cancel=None, log=None, reconnect_prompt=None):
        self.download_calls.append(remote_path)
        if reconnect_prompt and remote_path.endswith(".mark"):
            if not reconnect_prompt("simulated interruption", 1):
                raise self.Cancelled()
        target = Path(dest_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"123456")
        if progress:
            progress(6, 6, 1_000_000)
        return "scaricato"


class CameraServiceTests(unittest.TestCase):
    def _service(self, temporary: str):
        engine = FakeFalconEngine()
        service = CameraService(Path(temporary) / "football_suite_config.json", engine=engine)
        return service, engine

    def test_search_returns_typed_recording_and_uses_canonical_config_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            service, engine = self._service(temporary)
            report = FakeReport()
            result = service.search_recordings(
                destination=Path(temporary) / "Raw Files",
                days_back=14,
                preferred_ip="192.168.1.238",
                rescan=True,
                cancel=CancellationToken(),
                report=report,
            )

            self.assertIsInstance(result, CameraSearchResult)
            self.assertEqual(result.camera, CameraConnection("192.168.1.238"))
            self.assertEqual(len(result.recordings), 1)
            recording = result.recordings[0]
            self.assertIsInstance(recording, Recording)
            self.assertEqual(recording.match_name, "Magpies v United")
            expected_time = dt.datetime.strptime(engine.recording["day"] + "101112", "%Y%m%d%H%M%S")
            self.assertEqual(recording.recorded_at, expected_time)
            self.assertEqual(recording.sidecar_files, tuple(engine.recording["data_files"]))
            self.assertEqual(engine.config_path, str(service.config_path))
            self.assertEqual(engine.searched_ip, "192.168.1.238")

    def test_historical_scan_is_cached_until_rescan_is_requested(self):
        with tempfile.TemporaryDirectory() as temporary:
            service, engine = self._service(temporary)
            destination = Path(temporary) / "Raw Files"

            for _ in range(2):
                service.search_recordings(
                    destination=destination,
                    days_back=2,
                    rescan=False,
                    cancel=CancellationToken(),
                    report=FakeReport(),
                )
            self.assertEqual(engine.scan_day_calls, 1)

            service.search_recordings(
                destination=destination,
                days_back=2,
                rescan=True,
                cancel=CancellationToken(),
                report=FakeReport(),
            )
            self.assertEqual(engine.scan_day_calls, 2)

    def test_download_transfers_video_and_all_sidecar_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            service, engine = self._service(temporary)
            report = FakeReport()
            searched = service.search_recordings(
                destination=Path(temporary) / "Raw Files",
                days_back=1,
                cancel=CancellationToken(),
                report=report,
            )
            destination = Path(temporary) / "Raw Files"

            result = service.download_recordings(
                camera=searched.camera,
                recordings=searched.recordings,
                destination=destination,
                cancel=CancellationToken(),
                report=report,
            )

            self.assertIsInstance(result, DownloadBatchResult)
            self.assertEqual(result.succeeded_count, 1)
            self.assertEqual(result.failed_count, 0)
            self.assertTrue((destination / engine.recording["file"]).is_file())
            for sidecar in engine.recording["data_files"]:
                self.assertTrue((destination / ".data" / sidecar).is_file())
            self.assertEqual(len(engine.download_calls), 3)

    def test_declining_reconnect_prompt_stops_the_download(self):
        with tempfile.TemporaryDirectory() as temporary:
            service, engine = self._service(temporary)
            report = FakeReport(retry=False)
            searched = service.search_recordings(
                destination=Path(temporary) / "Raw Files",
                days_back=1,
                cancel=CancellationToken(),
                report=report,
            )

            with self.assertRaises(TaskCancelled):
                service.download_recordings(
                    camera=searched.camera,
                    recordings=searched.recordings,
                    destination=Path(temporary) / "Raw Files",
                    cancel=CancellationToken(),
                    report=report,
                )

            self.assertTrue(any(level == "PROMPT" for level, _ in report.logs))


if __name__ == "__main__":
    unittest.main()
