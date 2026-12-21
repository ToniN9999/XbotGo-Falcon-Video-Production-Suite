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

CURRENT_SCHEMA_VERSION = 4

DEFAULT_CONFIG: dict[str, Any] = {
    "schema_version": CURRENT_SCHEMA_VERSION,
    "ui_theme": "Light",
    "preview": {
        "always_fullscreen": False,
        "mini_player_pop_out": False,
    },
    "recording_destination": str(Path.home() / "Videos" / "Football Recordings"),
    "team_name": "",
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
        "profiles": {
            "home": {"intro_1": ""},
            "away": {"intro_1": ""},
        },
        "audio_mode": "none",
        "music_file": "",
        "music_volume": 0.35,
        "export_mode": "youtube_optimised",
        "youtube_bitrate_kbps": 27700,
        "preset": "veryfast",
        "crf": 18,
        "thumbnail_time_seconds": 1.1,
    },
    "workflow": {
        "after_combined": "combined_only",
        "venue": "home",
        "match_name": "",
        "opponent_name": "",
        "match_destination": "",
    },
    "thumbnail": {"frame_time_seconds": 1.1},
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
    """Keep Highlight and Full Match intros separate while sharing Squad Intro/Outro."""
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

        # V4.5.1 kept the Full Match intro beside the Combined Highlights assets.
        # Preserve it as its own Full Match field; never overwrite Highlight Intro.
        legacy_full_intro = str(combined_profile.pop("full_match_intro", "") or "").strip()
        full_intro = str(full_profile.get("intro_1", "") or "").strip() or legacy_full_intro
        full_profiles[venue] = {"intro_1": full_intro}

        # The Full Match workflow uses the General Squad Intro and Outro.
        # Bring across older Full Match-only paths only when General is blank.
        for key in ("intro_2", "outro"):
            existing_general = str(combined_profile.get(key, "") or "").strip()
            legacy_full_value = str(full_profile.get(key, "") or "").strip()
            if legacy_full_value and not existing_general:
                combined_profile[key] = legacy_full_value

        combined_profiles[venue] = combined_profile

    # Older configurations held one Full Match graphics set. Associate its
    # Full Match Intro with the currently selected venue before retiring flat keys.
    legacy_full_intro = str(full_match.get("intro_1", "") or "").strip()
    active_profile = full_profiles.get(active_venue, {})
    if legacy_full_intro and not str(active_profile.get("intro_1", "") or "").strip():
        active_profile["intro_1"] = legacy_full_intro
    full_profiles[active_venue] = active_profile

    # Legacy flat Squad Intro and Outro assets become the shared General assets
    # for both venues when no venue-specific General value exists.
    for key in ("intro_2", "outro"):
        legacy_value = str(full_match.get(key, "") or "").strip()
        if legacy_value:
            for venue in ("home", "away"):
                profile = combined_profiles.get(venue, {})
                if not isinstance(profile, dict):
                    profile = {}
                if not str(profile.get(key, "") or "").strip():
                    profile[key] = legacy_value
                combined_profiles[venue] = profile
        full_match.pop(key, None)
    full_match.pop("intro_1", None)

    # Import any remaining V3 shared Combined Highlights paths into both
    # venue profiles, but do not overwrite a venue-specific path.
    for key in ("intro_1", "intro_2", "outro"):
        legacy_value = str(combined.get(key, "") or "").strip()
        if legacy_value:
            for venue in ("home", "away"):
                profile = combined_profiles.get(venue, {})
                if not isinstance(profile, dict):
                    profile = {}
                if not str(profile.get(key, "") or "").strip():
                    profile[key] = legacy_value
                combined_profiles[venue] = profile
        combined.pop(key, None)

    combined["profiles"] = combined_profiles
    full_match["profiles"] = {
        venue: {"intro_1": str(full_profiles.get(venue, {}).get("intro_1", "") or "").strip()}
        for venue in ("home", "away")
    }
    # V4.6.2 derives output paths from the source folder and shared Match Name.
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

    def _restore_full_match_profiles_from_backup(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Recover Full Match intros from the automatic pre-schema-3 backup.

        V4.6.1's schema-3 migration collapsed Full Match Intro into Highlight Intro.
        The pre-v3 backup contains the original V4.6.0 per-venue profiles.
        """
        backup_paths = sorted(
            self.path.parent.glob(f"{self.path.name}.pre-v3-*.bak"),
            key=lambda item: item.name,
            reverse=True,
        )
        for backup_path in backup_paths:
            try:
                backup = json.loads(backup_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(backup, dict):
                continue

            backup_full_match = backup.get("full_match", {})
            if not isinstance(backup_full_match, dict):
                backup_full_match = {}
            backup_workflow = backup.get("workflow", {})
            if not isinstance(backup_workflow, dict):
                backup_workflow = {}
            backup_active_venue = str(backup_workflow.get("venue", "home") or "home").casefold()
            if backup_active_venue not in {"home", "away"}:
                backup_active_venue = "home"
            legacy_flat_full_intro = str(backup_full_match.get("intro_1", "") or "").strip()
            backup_full_profiles = backup_full_match.get("profiles", {})
            if not isinstance(backup_full_profiles, dict):
                backup_full_profiles = {}
            backup_combined = backup.get("combined_highlights", {})
            if not isinstance(backup_combined, dict):
                backup_combined = {}
            backup_combined_profiles = backup_combined.get("profiles", {})
            if not isinstance(backup_combined_profiles, dict):
                backup_combined_profiles = {}

            current = copy.deepcopy(raw)
            current_full_match = current.get("full_match", {})
            if not isinstance(current_full_match, dict):
                current_full_match = {}
            current_full_profiles = current_full_match.get("profiles", {})
            if not isinstance(current_full_profiles, dict):
                current_full_profiles = {}
            current_combined = current.get("combined_highlights", {})
            if not isinstance(current_combined, dict):
                current_combined = {}
            current_combined_profiles = current_combined.get("profiles", {})
            if not isinstance(current_combined_profiles, dict):
                current_combined_profiles = {}

            recovered_any = False
            for venue in ("home", "away"):
                old_full = backup_full_profiles.get(venue, {})
                if not isinstance(old_full, dict):
                    old_full = {}
                old_general = backup_combined_profiles.get(venue, {})
                if not isinstance(old_general, dict):
                    old_general = {}

                current_full = current_full_profiles.get(venue, {})
                if not isinstance(current_full, dict):
                    current_full = {}
                current_full = dict(current_full)
                current_general = current_combined_profiles.get(venue, {})
                if not isinstance(current_general, dict):
                    current_general = {}
                current_general = dict(current_general)

                old_full_intro = str(
                    old_full.get("intro_1", "")
                    or old_general.get("full_match_intro", "")
                    or (
                        legacy_flat_full_intro
                        if venue == backup_active_venue
                        else ""
                    )
                    or ""
                ).strip()
                if old_full_intro and not str(current_full.get("intro_1", "") or "").strip():
                    current_full["intro_1"] = old_full_intro
                    recovered_any = True

                # If schema 3 copied the old Full Match intro into a previously
                # blank Highlight Intro field, restore that field to its old value.
                old_highlight_intro = str(old_general.get("intro_1", "") or "").strip()
                current_highlight_intro = str(current_general.get("intro_1", "") or "").strip()
                if (
                    old_full_intro
                    and current_highlight_intro == old_full_intro
                    and not old_highlight_intro
                ):
                    current_general["intro_1"] = ""
                    recovered_any = True

                for key in ("intro_2", "outro"):
                    old_shared = str(old_general.get(key, "") or "").strip()
                    old_full_shared = str(old_full.get(key, "") or "").strip()
                    current_shared = str(current_general.get(key, "") or "").strip()
                    if not current_shared and (old_shared or old_full_shared):
                        current_general[key] = old_shared or old_full_shared
                        recovered_any = True

                current_full_profiles[venue] = current_full
                current_combined_profiles[venue] = current_general

            if recovered_any:
                current_full_match["profiles"] = current_full_profiles
                current_combined["profiles"] = current_combined_profiles
                current["full_match"] = current_full_match
                current["combined_highlights"] = current_combined
                logging.getLogger("xbotgo.config").info(
                    "Restored Full Match graphics from configuration backup %s.",
                    backup_path.name,
                )
                return current

        return raw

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
            if stored_schema == 3:
                raw = self._restore_full_match_profiles_from_backup(raw)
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
