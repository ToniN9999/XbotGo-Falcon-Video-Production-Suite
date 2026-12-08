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
        self.assertTrue(any("continuing discovery" in line for line in logs))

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
