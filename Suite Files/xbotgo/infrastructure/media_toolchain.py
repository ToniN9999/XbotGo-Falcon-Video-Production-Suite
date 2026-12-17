"""Single resolver for bundled or system FFmpeg-family executables."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from xbotgo.core.errors import MediaToolError


class MediaToolchain:
    TOOL_NAMES = ("ffmpeg", "ffprobe", "ffplay")

    def __init__(self, application_directory: str | Path, bundled_directory: str | Path | None = None) -> None:
        app_dir = Path(application_directory).resolve()
        self.bundled_directory = (
            Path(bundled_directory).resolve()
            if bundled_directory is not None
            else app_dir / "tools" / "ffmpeg" / "bin"
        )

    @staticmethod
    def _platform_names(tool: str) -> tuple[str, ...]:
        if tool not in MediaToolchain.TOOL_NAMES:
            raise ValueError(f"Unsupported media tool: {tool}")
        return (f"{tool}.exe", tool) if __import__("os").name == "nt" else (tool,)

    def resolve(self, tool: str, *, required: bool = False) -> Path | None:
        for name in self._platform_names(tool):
            candidate = self.bundled_directory / name
            if candidate.is_file():
                return candidate
        for name in self._platform_names(tool):
            found = shutil.which(name)
            if found:
                return Path(found).resolve()
        if required:
            raise MediaToolError(
                f"{tool} was not found. Install FFmpeg or place its bin folder in "
                f"{self.bundled_directory}."
            )
        return None

    def require(self, tool: str) -> Path:
        resolved = self.resolve(tool, required=True)
        assert resolved is not None
        return resolved

    def version(self, tool: str, *, timeout: float = 8.0) -> str | None:
        executable = self.resolve(tool)
        if executable is None:
            return None
        try:
            completed = subprocess.run(
                [str(executable), "-version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise MediaToolError(f"Could not query {tool} version: {exc}") from exc
        first_line = (completed.stdout or completed.stderr).splitlines()
        if completed.returncode != 0 or not first_line:
            raise MediaToolError(f"{tool} did not return a valid version response.")
        return first_line[0].strip()
