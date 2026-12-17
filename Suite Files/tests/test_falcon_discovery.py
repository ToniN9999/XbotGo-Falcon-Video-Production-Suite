"""Focused unit tests for Falcon network identity checks (no camera required)."""
import ipaddress
import unittest
from unittest.mock import patch

import falcon_sync as fs


class FalconSignatureTests(unittest.TestCase):
    def test_rejects_generic_nginx_html_fallback(self):
        headers = {"Server": "nginx", "Content-Type": "text/html", "Content-Length": "2978"}
        with patch.object(fs, "request", return_value=(200, headers, b"<!doctype html><html><body>router UI</body></html>")):
            self.assertFalse(fs.is_falcon("192.168.1.254"))

    def test_accepts_non_html_falcon_match_lock_resource(self):
        headers = {"Server": "nginx", "Content-Type": "application/octet-stream", "Content-Length": "0"}
        with patch.object(fs, "request", return_value=(200, headers, b"")):
            self.assertTrue(fs.is_falcon("192.168.184.127"))

    def test_rejects_non_200_lock_resource(self):
        headers = {"Server": "nginx", "Content-Type": "text/plain", "Content-Length": "0"}
        with patch.object(fs, "request", return_value=(404, headers, b"")):
            self.assertFalse(fs.is_falcon("192.168.184.127"))

    def test_discovery_skips_generic_host_and_finds_real_signature(self):
        networks = {ipaddress.ip_network("192.168.1.0/30")}
        with patch.object(fs, "local_networks", return_value=networks), patch.object(
            fs, "is_falcon", side_effect=lambda ip, log=None: ip == "192.168.1.2"
        ):
            logs = []
            result = fs.find_camera({}, log=logs.append, days=5)
        self.assertEqual(result, "192.168.1.2")
        self.assertTrue(any("stopping discovery" in line for line in logs))

    def test_discovery_reports_progress_and_finishes_on_verified_camera(self):
        networks = {ipaddress.ip_network("192.168.1.0/30")}
        updates = []
        with patch.object(fs, "local_networks", return_value=networks), patch.object(
            fs, "is_falcon", side_effect=lambda ip, log=None: ip == "192.168.1.2"
        ):
            result = fs.find_camera({}, log=lambda _message: None,
                                    progress=lambda checked, total, complete=False: updates.append((checked, total, complete)))
        self.assertEqual(result, "192.168.1.2")
        self.assertTrue(updates)
        self.assertEqual(updates[-1][2], True)
        self.assertEqual(updates[-1][1], 2)

    def test_discovery_can_be_cancelled_while_network_probes_are_pending(self):
        import threading
        import time
        networks = {ipaddress.ip_network("192.168.1.0/30")}
        cancel = threading.Event()
        timer = threading.Timer(0.05, cancel.set)
        def slow_probe(ip, log=None):
            time.sleep(0.3)
            return False
        with patch.object(fs, "local_networks", return_value=networks), patch.object(
            fs, "is_falcon", side_effect=slow_probe
        ):
            timer.start()
            try:
                with self.assertRaises(fs.Cancelled):
                    fs.find_camera({}, log=lambda _message: None, cancel=cancel)
            finally:
                timer.cancel()
                timer.join(timeout=1)

    def test_discovery_stops_after_first_verified_falcon(self):
        import time
        networks = {ipaddress.ip_network("192.168.1.0/24")}
        checked = []
        def probe(ip, log=None):
            checked.append(ip)
            if ip.endswith(".1"):
                return True
            time.sleep(0.15)
            return False
        with patch.object(fs, "local_networks", return_value=networks), patch.object(fs, "is_falcon", side_effect=probe):
            result = fs.find_camera({}, log=lambda _message: None)
        self.assertEqual(result, "192.168.1.1")
        self.assertLess(len(checked), 254)

    def test_date_folder_scan_honours_stop_event(self):
        import threading
        cancel = threading.Event()
        cancel.set()
        with patch.object(fs, "request", return_value=(404, {}, b"")):
            with self.assertRaises(fs.Cancelled):
                fs.find_days("192.168.1.238", 5, log=lambda _message: None, cancel=cancel)

    def test_date_folder_scan_still_accepts_existing_403_folders(self):
        from datetime import date
        day = date.today().strftime("%Y%m%d")
        with patch.object(fs, "request", return_value=(403, {}, b"")):
            found = fs.find_days("192.168.1.238", 1, log=lambda _message: None)
        self.assertEqual(found, [day])

    def test_sidecar_discovery_uses_supplied_user_config_path(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as temporary:
            config_path = Path(temporary) / "football_suite_config.json"
            config_path.write_text(json.dumps({
                "download": {
                    "data_suffixes": [".mark"],
                    "try_directory_listing": False
                }
            }), encoding="utf-8")

            with patch.object(fs, "request", return_value=(404, {}, b"")) as request:
                found = fs.discover_recording_data(
                    "192.168.1.238",
                    "20261217",
                    "VID_20261217_101112_01_01",
                    config_path=config_path,
                )

        self.assertEqual(found, [])
        request.assert_called_once_with(
            "192.168.1.238",
            "HEAD",
            "/20261217/.data/VID_20261217_101112_01_01.mark",
        )

    def test_legacy_scan_cache_is_removed_and_not_recreated(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as temp_dir:
            cache = Path(temp_dir) / fs.LEGACY_STATE_NAME
            cache.write_text(json.dumps({"ip": "192.168.1.238", "days": {}}), encoding="utf-8")
            logs = []
            state = fs.load_state(temp_dir, log=logs.append)
            self.assertEqual(state, {"days": {}})
            self.assertFalse(cache.exists())
            state["ip"] = "192.168.1.238"
            fs.save_state(temp_dir, state)
            self.assertFalse(cache.exists())
            self.assertTrue(any("Removed obsolete per-match scan cache" in line for line in logs))


if __name__ == "__main__":
    unittest.main()