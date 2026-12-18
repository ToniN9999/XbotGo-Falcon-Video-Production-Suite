"""Versioned, atomic configuration management with legacy-key preservation."""
from __future__ import annotations

import copy
import json
import logging
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from xbotgo.core.errors import ConfigurationError

CURRENT_SCHEMA_VERSION = 3

DEFAULT_CONFIG: dict[str, Any] = {
    "schema_version": CURRENT_SCHEMA_VERSION,
    "ui_theme": "Light",
    "preview": {
        "always_fullscreen": False,
        "mini_player_pop_out": False,
    },
    "recording_destination": str(Path.home() / "Videos" / "Football Recordings"),
    "download": {
        "days_back": 7,
        "data_suffixes": [".cover", ".mark", ".track", ".vdata", "_common_debug_file.tar.gz"],
        "try_directory_listing": True,
    },
    "download_gui": {
        "dest": "",
        "days": 7,
        "ip": "",
        "rescan": False,
        "lang": "en",
    },
    "highlights": {
        "before_seconds": 10,
        "after_seconds": 3,
        "highlight_merge_gap_seconds": 8,
        "output_folder": "Highlights Clips",
        "marker_types": ["click"],
        "include_start_marker": False,
        "require_track_file": True,
        "track_max_match_delta_seconds": 0.15,
        "overwrite": False,
        "encoding": "accurate",
        "accurate_video_codec": "libx264",
        "accurate_preset": "veryfast",
        "accurate_crf": 18,
        "audio_codec": "aac",
        "audio_bitrate": "192k",
        "write_manifest": True,
    },
    "combined_highlights": {
        "profiles": {
            "home": {"intro_1": "", "intro_2": "", "outro": ""},
            "away": {"intro_1": "", "intro_2": "", "outro": ""},
        },
        "music_file": "",
        "music_enabled": False,
        "music_volume": 0.35,
        "music_fade_out": 5,
        "original_audio_enabled": True,
        "transition": "Cross dissolve",
        "transition_seconds": 0.5,
        "delete_clips_after_export": False,
        "preset": "veryfast",
        "crf": 18,
        "thumbnail_time_seconds": 1.1,
        "video_bitrate_kbps": 27500,
        "use_gpu_encoding": False,
    },
    "full_match": {
        "source_video": "",
        "output_video": "",
        "audio_mode": "none",
        "music_file": "",
        "music_volume": 0.35,
        "export_mode": "youtube_optimised",
        "youtube_bitrate_kbps": 27700,
        "preset": "veryfast",
        "crf": 18,
        "thumbnail_time_seconds": 1.1,
    },
    "workflow": {"after_combined": "combined_only", "venue": "home", "match_name": ""},
}


def _merge_defaults(defaults: dict[str, Any], existing: dict[str, Any]) -> dict[str, Any]:
    """Apply defaults recursively without discarding unknown legacy settings."""
    merged = copy.deepcopy(defaults)
    for key, value in existing.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _merge_defaults(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _migrate_legacy_profiles(raw: dict[str, Any]) -> dict[str, Any]:
    """Move graphics into their owning export section and remove obsolete duplicates."""
    data = copy.deepcopy(raw)
    workflow = data.get("workflow", {})
    active_venue = str(
        workflow.get("venue", "home") if isinstance(workflow, dict) else "home"
    ).casefold()
    if active_venue not in {"home", "away"}:
        active_venue = "home"

    combined = data.get("combined_highlights", {})
    if not isinstance(combined, dict):
        combined = {}
    combined_profiles = combined.get("profiles", {})
    if not isinstance(combined_profiles, dict):
        combined_profiles = {}
    combined_profiles = copy.deepcopy(combined_profiles)

    full_match = data.get("full_match", {})
    if not isinstance(full_match, dict):
        full_match = {}
    full_profiles = full_match.get("profiles", {})
    if not isinstance(full_profiles, dict):
        full_profiles = {}
    full_profiles = copy.deepcopy(full_profiles)

    for venue in ("home", "away"):
        combined_profile = combined_profiles.get(venue, {})
        if not isinstance(combined_profile, dict):
            combined_profile = {}
        combined_profile = copy.deepcopy(combined_profile)

        full_profile = full_profiles.get(venue, {})
        if not isinstance(full_profile, dict):
            full_profile = {}
        full_profile = copy.deepcopy(full_profile)

        # V4.5.1 stored Full Match Intro alongside Combined Highlights graphics.
        full_match_intro = str(combined_profile.pop("full_match_intro", "") or "").strip()
        if full_match_intro:
            full_profile["intro_1"] = full_match_intro

        combined_profiles[venue] = combined_profile
        full_profiles[venue] = full_profile

    # Older configurations held one Full Match graphics set. Associate it with
    # the currently selected venue before removing the ambiguous flat keys.
    legacy_full_match = {
        key: str(full_match.get(key, "") or "").strip()
        for key in ("intro_1", "intro_2", "outro")
    }
    active_profile = full_profiles.get(active_venue, {})
    for key, value in legacy_full_match.items():
        if value and not str(active_profile.get(key, "") or "").strip():
            active_profile[key] = value
    full_profiles[active_venue] = active_profile
    for key in ("intro_1", "intro_2", "outro"):
        full_match.pop(key, None)

    # Import any remaining V3 shared Combined Highlights paths into both
    # venue profiles, but do not overwrite a venue-specific path.
    for key in ("intro_1", "intro_2", "outro"):
        legacy_value = str(combined.get(key, "") or "").strip()
        if legacy_value:
            for venue in ("home", "away"):
                profile = combined_profiles.get(venue, {})
                if not str(profile.get(key, "") or "").strip():
                    profile[key] = legacy_value
                combined_profiles[venue] = profile
        combined.pop(key, None)

    # V4.6 stored a second Full Match graphics profile. V4.6.1 uses the
    # General tab's Home/Away graphics for both production outputs. Migrate
    # Full Match paths only where the shared General profile is still empty.
    for venue in ("home", "away"):
        combined_profile = combined_profiles.get(venue, {})
        if not isinstance(combined_profile, dict):
            combined_profile = {}
        full_profile = full_profiles.get(venue, {})
        if not isinstance(full_profile, dict):
            full_profile = {}
        for key in ("intro_1", "intro_2", "outro"):
            existing_shared = str(combined_profile.get(key, "") or "").strip()
            legacy_full_match = str(full_profile.get(key, "") or "").strip()
            if legacy_full_match and not existing_shared:
                combined_profile[key] = legacy_full_match
        combined_profiles[venue] = combined_profile

    combined["profiles"] = combined_profiles
    full_match.pop("profiles", None)
    # V4.6.1 derives output paths from the source folder and shared Match Name.
    full_match.pop("output_video", None)
    data["combined_highlights"] = combined
    data["full_match"] = full_match
    return data


class ConfigManager:
    """Owns the user config file located beside the Suite Files directory.

    Loading never rewrites a user's file. Saving is atomic and creates a
    timestamped backup when an older schema is being migrated.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser().resolve()
        self._data: dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        self._loaded_schema = CURRENT_SCHEMA_VERSION
        self._migration_pending = False
        self._preserve_invalid_file = False
        self.warnings: list[str] = []

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            self._data = copy.deepcopy(DEFAULT_CONFIG)
            self._loaded_schema = CURRENT_SCHEMA_VERSION
            self._migration_pending = False
            self._preserve_invalid_file = False
            return self.snapshot()

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            message = f"Could not read configuration; defaults are active and the original file was left untouched: {exc}"
            self.warnings.append(message)
            logging.getLogger("xbotgo").warning(message)
            self._data = copy.deepcopy(DEFAULT_CONFIG)
            self._loaded_schema = CURRENT_SCHEMA_VERSION
            self._migration_pending = False
            self._preserve_invalid_file = True
            return self.snapshot()

        if not isinstance(raw, dict):
            message = "Configuration root is not a JSON object; defaults are active and the original file was left untouched."
            self.warnings.append(message)
            logging.getLogger("xbotgo").warning(message)
            self._data = copy.deepcopy(DEFAULT_CONFIG)
            self._loaded_schema = CURRENT_SCHEMA_VERSION
            self._migration_pending = False
            self._preserve_invalid_file = True
            return self.snapshot()

        try:
            stored_schema = int(raw.get("schema_version", 0))
        except (TypeError, ValueError) as exc:
            raise ConfigurationError("The configuration schema_version must be an integer.") from exc
        if stored_schema > CURRENT_SCHEMA_VERSION:
            raise ConfigurationError(
                f"Configuration schema {stored_schema} is newer than this application supports "
                f"(maximum {CURRENT_SCHEMA_VERSION})."
            )
        if stored_schema < 0:
            raise ConfigurationError("Configuration schema_version cannot be negative.")

        self._loaded_schema = stored_schema
        self._migration_pending = stored_schema < CURRENT_SCHEMA_VERSION
        if self._migration_pending:
            raw = _migrate_legacy_profiles(raw)
            raw["schema_version"] = CURRENT_SCHEMA_VERSION
        self._data = _merge_defaults(DEFAULT_CONFIG, raw)
        if self._data.get("ui_theme") not in ("Light", "Dark"):
            self._data["ui_theme"] = "Light"
            self.warnings.append("Invalid ui_theme value was reset to Light.")
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)

    def get(self, key: str, default: Any = None) -> Any:
        return copy.deepcopy(self._data.get(key, default))

    def section(self, name: str) -> dict[str, Any]:
        value = self._data.get(name, {})
        return copy.deepcopy(value) if isinstance(value, dict) else {}

    def set_value(self, key: str, value: Any, *, save: bool = True) -> None:
        self._data[key] = copy.deepcopy(value)
        if save:
            self.save()

    def update_section(self, name: str, values: dict[str, Any], *, save: bool = True) -> None:
        current = self._data.get(name, {})
        if not isinstance(current, dict):
            current = {}
        self._data[name] = _merge_defaults(current, values)
        if save:
            self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.is_file() and (self._migration_pending or self._preserve_invalid_file):
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            reason = "invalid" if self._preserve_invalid_file else f"pre-v{CURRENT_SCHEMA_VERSION}"
            backup = self.path.with_name(f"{self.path.name}.{reason}-{stamp}.bak")
            # Fail the save rather than overwrite the only copy if backup creation fails.
            shutil.copy2(self.path, backup)

        payload = copy.deepcopy(self._data)
        payload["schema_version"] = CURRENT_SCHEMA_VERSION
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{self.path.name}.", suffix=".tmp", dir=str(self.path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, self.path)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        self._data = payload
        self._loaded_schema = CURRENT_SCHEMA_VERSION
        self._migration_pending = False
        self._preserve_invalid_file = False
