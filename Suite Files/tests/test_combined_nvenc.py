import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import falcon_combined_export as combined


class CombinedNvencTests(unittest.TestCase):
    def test_smoke_test_uses_real_input_and_requested_output_profile(self):
        captured = {}

        def fake_run(cmd):
            captured["cmd"] = list(cmd)
            Path(cmd[-1]).write_bytes(b"fake mp4 output" * 20)
            return ""

        with patch.object(combined, "_run", side_effect=fake_run):
            combined._nvenc_smoke_test(
                Path("sample-highlight.mp4"), 3840, 2160, Fraction(30, 1),
                27500, 30000, 55000,
            )

        cmd = captured["cmd"]
        self.assertIn("sample-highlight.mp4", cmd)
        self.assertIn("h264_nvenc", cmd)
        self.assertIn("3840:2160", " ".join(cmd))
        self.assertIn("-cq", cmd)
        self.assertIn("18", cmd)
        self.assertIn("27500k", cmd)
        self.assertIn("30000k", cmd)
        self.assertIn("55000k", cmd)
        self.assertIn("yuv420p", cmd)
        self.assertIn("30/1", cmd)

    def test_failed_nvenc_preflight_falls_back_to_cpu_with_warning(self):
        messages = []
        with patch.object(combined, "_nvenc_smoke_test", side_effect=combined.ExportError("driver/API mismatch")):
            encoder = combined._select_video_encoder(
                Path("sample-highlight.mp4"), 3840, 2160, Fraction(30, 1),
                {"use_gpu_encoding": True}, 27500, 30000, 55000, status=messages.append,
            )
        self.assertEqual(encoder, "libx264")
        self.assertTrue(messages and messages[0].startswith("WARNING:"))

    def test_cancellation_during_preflight_is_not_treated_as_gpu_failure(self):
        with patch.object(combined, "_nvenc_smoke_test", side_effect=combined.ExportCancelled("stopped")):
            with self.assertRaises(combined.ExportCancelled):
                combined._select_video_encoder(
                    Path("sample-highlight.mp4"), 3840, 2160, Fraction(30, 1),
                    {"use_gpu_encoding": True}, 27500, 30000, 55000,
                )

    def test_cpu_encoder_arguments_remain_unchanged(self):
        self.assertEqual(
            combined._video_encoder_args("libx264", "veryfast", 27500, 30000, 55000),
            ["-c:v", "libx264", "-preset", "veryfast", "-b:v", "27500k",
             "-maxrate", "30000k", "-bufsize", "55000k"],
        )

    def test_nvenc_encoder_uses_same_bitrate_limits_and_yuv420p_handled_by_output(self):
        args = combined._video_encoder_args("h264_nvenc", "veryfast", 27500, 30000, 55000)
        self.assertEqual(args[0:6], ["-c:v", "h264_nvenc", "-preset", "slow", "-rc", "vbr"])
        self.assertIn("-cq", args)
        self.assertIn("18", args)
        self.assertIn("27500k", args)
        self.assertIn("30000k", args)
        self.assertIn("55000k", args)

    def test_gpu_option_can_be_disabled(self):
        messages = []
        with patch.object(combined, "_nvenc_smoke_test") as smoke:
            encoder = combined._select_video_encoder(
                Path("sample-highlight.mp4"), 3840, 2160, Fraction(30, 1),
                {"use_gpu_encoding": False}, 27500, 30000, 55000, status=messages.append,
            )
        self.assertEqual(encoder, "libx264")
        smoke.assert_not_called()

    def test_passed_preflight_selects_nvenc(self):
        messages = []
        with patch.object(combined, "_nvenc_smoke_test"):
            encoder = combined._select_video_encoder(
                Path("sample-highlight.mp4"), 3840, 2160, Fraction(30, 1),
                {"use_gpu_encoding": True}, 27500, 30000, 55000, status=messages.append,
            )
        self.assertEqual(encoder, "h264_nvenc")
        self.assertIn("passed", messages[0].lower())

    def test_nvenc_render_retry_command_restores_exact_cpu_preset(self):
        nvenc = ["ffmpeg", "-filter_complex", "graph", "-c:v", "h264_nvenc",
                 "-preset", "slow", "-rc", "vbr", "-cq", "18",
                 "-b:v", "27500k", "-maxrate", "30000k", "-bufsize", "55000k",
                 "-profile:v", "high", "-pix_fmt", "yuv420p", "output.mp4"]
        cpu = combined._cpu_fallback_command(nvenc, "veryfast")
        self.assertEqual(cpu, ["ffmpeg", "-filter_complex", "graph", "-c:v", "libx264",
                               "-preset", "veryfast", "-b:v", "27500k", "-maxrate", "30000k",
                               "-bufsize", "55000k", "-pix_fmt", "yuv420p", "output.mp4"])

    def test_gpu_is_off_by_default_for_existing_exports(self):
        messages = []
        with patch.object(combined, "_nvenc_smoke_test") as smoke:
            encoder = combined._select_video_encoder(
                Path("sample-highlight.mp4"), 3840, 2160, Fraction(30, 1),
                {}, 27500, 30000, 55000, status=messages.append,
            )
        self.assertEqual(encoder, "libx264")
        smoke.assert_not_called()


if __name__ == "__main__":
    unittest.main()