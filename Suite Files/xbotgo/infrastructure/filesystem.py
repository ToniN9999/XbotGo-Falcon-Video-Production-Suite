"""Shared output path and filename rules."""
from __future__ import annotations

import re
from pathlib import Path

from xbotgo.core.errors import ValidationError

_INVALID_WINDOWS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


def safe_filename(value: str, *, fallback: str = "Untitled") -> str:
    """Return a Windows-safe filename component without a directory path."""
    cleaned = _INVALID_WINDOWS_CHARS.sub("_", str(value or ""))
    cleaned = cleaned.strip().rstrip(". ")
    if cleaned in ("", ".", ".."):
        cleaned = fallback
    if cleaned.split(".", 1)[0].upper() in _RESERVED_WINDOWS_NAMES:
        cleaned = f"_{cleaned}"
    return cleaned


def match_root_for_source(source: str | Path) -> Path:
    path = Path(source).expanduser().resolve()
    if path.parent.name.casefold() == "raw files":
        return path.parent.parent
    return path.parent


def clips_output_directory(source: str | Path, configured_folder: str | Path = "Highlights Clips") -> Path:
    source_path = Path(source).expanduser().resolve()
    configured = Path(configured_folder).expanduser()
    if configured.is_absolute():
        return configured.resolve()
    base = source_path.parent.resolve()
    destination = (base / configured).resolve()
    try:
        destination.relative_to(base)
    except ValueError as exc:
        raise ValidationError("The relative clips folder cannot escape the recording folder.") from exc
    return destination


def combined_output_paths(source: str | Path, match_name: str) -> tuple[Path, Path]:
    root = match_root_for_source(source)
    stem = safe_filename(match_name)
    video = root / f"Highlights - {stem}.mp4"
    return video, video.with_suffix(".jpg")


def full_match_output_paths(source: str | Path, match_name: str) -> tuple[Path, Path]:
    root = match_root_for_source(source)
    stem = safe_filename(match_name)
    video = root / f"Full Match - {stem}.mp4"
    return video, video.with_suffix(".jpg")
