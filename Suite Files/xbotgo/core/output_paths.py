"""Shared, safe destination naming for match production outputs."""
from __future__ import annotations

import re
from pathlib import Path


_INVALID_WINDOWS_FILENAME_CHARS = re.compile(r'[<>:"/\\\\|?*\\x00-\\x1f]')
_WHITESPACE = re.compile(r"\\s+")


def safe_match_name(value: str | None, fallback: str = "Match") -> str:
    """Return a filesystem-safe match label, falling back when the entry is blank."""
    candidate = str(value or "").strip() or str(fallback or "Match").strip()
    candidate = _INVALID_WINDOWS_FILENAME_CHARS.sub("-", candidate)
    candidate = _WHITESPACE.sub(" ", candidate).strip(" .")
    if not candidate:
        candidate = _INVALID_WINDOWS_FILENAME_CHARS.sub("-", str(fallback or "Match"))
        candidate = _WHITESPACE.sub(" ", candidate).strip(" .")
    # Keep generated names manageable on Windows and common network shares.
    return candidate[:120].rstrip(" .") or "Match"


def match_output_path(
    source_video: str | Path,
    prefix: str,
    match_name: str | None = None,
) -> Path:
    """Place an output in the match folder and format it as '<prefix> - <name>.mp4'."""
    source = Path(source_video).expanduser().resolve()
    match_root = (
        source.parent.parent
        if source.parent.name.casefold() == "raw files"
        else source.parent
    )
    name = safe_match_name(match_name, source.stem)
    return match_root / f"{prefix} - {name}.mp4"
