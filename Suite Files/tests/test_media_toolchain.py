from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from xbotgo.infrastructure.media_toolchain import MediaToolchain


class MediaToolchainTests(unittest.TestCase):
    def test_bundled_tools_are_preferred_over_path_lookup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            suite = Path(temporary)
            bundle = suite / "tools" / "ffmpeg" / "bin"
            bundle.mkdir(parents=True)
            executable_name = "ffmpeg.exe" if __import__("os").name == "nt" else "ffmpeg"
            bundled = bundle / executable_name
            bundled.write_bytes(b"test stub")

            toolchain = MediaToolchain(suite)
            self.assertEqual(toolchain.resolve("ffmpeg"), bundled.resolve())


if __name__ == "__main__":
    unittest.main()
