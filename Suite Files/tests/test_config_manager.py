from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from xbotgo.core.errors import ConfigurationError
from xbotgo.infrastructure.config_manager import ConfigManager


class ConfigManagerTests(unittest.TestCase):
    def test_legacy_config_is_merged_without_being_rewritten_on_load(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            original = {
                "ui_theme": "Dark",
                "full_match": {"source_video": "D:/Matches/source.mp4", "custom_engine_key": 17},
                "user_extension": {"keep": True},
            }
            original_text = json.dumps(original)
            path.write_text(original_text, encoding="utf-8")

            manager = ConfigManager(path)
            result = manager.load()

            self.assertEqual(result["ui_theme"], "Dark")
            self.assertEqual(result["full_match"]["source_video"], "D:/Matches/source.mp4")
            self.assertEqual(result["full_match"]["custom_engine_key"], 17)
            self.assertEqual(result["user_extension"], {"keep": True})
            self.assertIn("highlights", result)
            self.assertEqual(path.read_text(encoding="utf-8"), original_text)

    def test_save_preserves_unknown_keys_and_backs_up_legacy_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            path.write_text(json.dumps({"ui_theme": "Dark", "custom": "keep"}), encoding="utf-8")

            manager = ConfigManager(path)
            manager.load()
            manager.set_value("ui_theme", "Light")

            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["schema_version"], 4)
            self.assertEqual(saved["ui_theme"], "Light")
            self.assertEqual(saved["custom"], "keep")
            self.assertTrue(list(Path(temporary).glob("*.bak")))

    def test_v4_5_1_full_match_intro_is_kept_separate_from_highlight_intro(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            legacy = {
                "schema_version": 1,
                "workflow": {"venue": "away"},
                "combined_highlights": {
                    "profiles": {
                        "home": {
                            "intro_1": "home-highlights.mp4",
                            "intro_2": "home-squad.mp4",
                            "outro": "home-outro.mp4",
                            "full_match_intro": "home-full-match.mp4",
                        },
                        "away": {
                            "intro_1": "away-highlights.mp4",
                            "intro_2": "away-squad.mp4",
                            "outro": "away-outro.mp4",
                            "full_match_intro": "away-full-match.mp4",
                        },
                    },
                    "intro_1": "",
                    "intro_2": "",
                    "outro": "",
                },
                "full_match": {
                    "intro_1": "away-full-match.mp4",
                    "intro_2": "legacy-squad.mp4",
                    "outro": "legacy-outro.mp4",
                },
            }
            path.write_text(json.dumps(legacy), encoding="utf-8")

            manager = ConfigManager(path)
            result = manager.load()
            manager.save()
            saved = json.loads(path.read_text(encoding="utf-8"))

            self.assertEqual(
                result["combined_highlights"]["profiles"]["home"]["intro_1"],
                "home-highlights.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["away"]["intro_1"],
                "away-highlights.mp4",
            )
            self.assertEqual(
                result["full_match"]["profiles"]["home"]["intro_1"],
                "home-full-match.mp4",
            )
            self.assertEqual(
                result["full_match"]["profiles"]["away"]["intro_1"],
                "away-full-match.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["away"]["intro_2"],
                "away-squad.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["away"]["outro"],
                "away-outro.mp4",
            )
            self.assertNotIn(
                "full_match_intro",
                result["combined_highlights"]["profiles"]["away"],
            )
            self.assertEqual(saved["schema_version"], 4)
            self.assertEqual(
                saved["full_match"]["profiles"]["home"]["intro_1"],
                "home-full-match.mp4",
            )

    def test_v4_6_full_match_profiles_keep_their_own_intro(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            legacy = {
                "schema_version": 2,
                "workflow": {"venue": "home", "match_name": "Waterbeach v Ely"},
                "combined_highlights": {
                    "profiles": {
                        "home": {"intro_1": "", "intro_2": "shared-squad.mp4", "outro": ""},
                        "away": {"intro_1": "away-highlight.mp4", "intro_2": "", "outro": ""},
                    }
                },
                "full_match": {
                    "output_video": "C:/old/Full_Match.mp4",
                    "profiles": {
                        "home": {
                            "intro_1": "home-full-intro.mp4",
                            "intro_2": "home-squad.mp4",
                            "outro": "home-full-outro.mp4",
                        },
                        "away": {
                            "intro_1": "away-full-intro.mp4",
                            "intro_2": "away-squad.mp4",
                            "outro": "away-full-outro.mp4",
                        },
                    }
                },
            }
            path.write_text(json.dumps(legacy), encoding="utf-8")

            manager = ConfigManager(path)
            result = manager.load()
            manager.save()
            saved = json.loads(path.read_text(encoding="utf-8"))

            self.assertEqual(result["workflow"]["match_name"], "Waterbeach v Ely")
            self.assertEqual(
                result["combined_highlights"]["profiles"]["home"]["intro_1"],
                "",
            )
            self.assertEqual(
                result["full_match"]["profiles"]["home"]["intro_1"],
                "home-full-intro.mp4",
            )
            self.assertEqual(
                result["full_match"]["profiles"]["away"]["intro_1"],
                "away-full-intro.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["home"]["intro_2"],
                "shared-squad.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["home"]["outro"],
                "home-full-outro.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["away"]["intro_2"],
                "away-squad.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["away"]["outro"],
                "away-full-outro.mp4",
            )
            self.assertNotIn("output_video", result["full_match"])
            self.assertNotIn("output_video", saved["full_match"])
            self.assertEqual(saved["schema_version"], 4)

    def test_schema_3_migration_recovers_full_match_intros_from_pre_v3_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            current = {
                "schema_version": 3,
                "workflow": {"venue": "home", "match_name": "Waterbeach v Ely"},
                "combined_highlights": {
                    "profiles": {
                        "home": {
                            "intro_1": "home-full-intro.mp4",
                            "intro_2": "home-squad.mp4",
                            "outro": "home-outro.mp4",
                        },
                        "away": {
                            "intro_1": "away-highlight.mp4",
                            "intro_2": "away-squad.mp4",
                            "outro": "away-outro.mp4",
                        },
                    }
                },
                "full_match": {"source_video": "D:/Matches/source.mp4"},
            }
            backup = {
                "schema_version": 2,
                "combined_highlights": {
                    "profiles": {
                        "home": {"intro_1": "", "intro_2": "home-squad.mp4", "outro": "home-outro.mp4"},
                        "away": {"intro_1": "away-highlight.mp4", "intro_2": "away-squad.mp4", "outro": "away-outro.mp4"},
                    }
                },
                "full_match": {
                    "profiles": {
                        "home": {"intro_1": "home-full-intro.mp4", "intro_2": "home-squad.mp4", "outro": "home-outro.mp4"},
                        "away": {"intro_1": "away-full-intro.mp4", "intro_2": "away-squad.mp4", "outro": "away-outro.mp4"},
                    }
                },
            }
            path.write_text(json.dumps(current), encoding="utf-8")
            backup_path = path.with_name(f"{path.name}.pre-v3-20261218-090000.bak")
            backup_path.write_text(json.dumps(backup), encoding="utf-8")

            manager = ConfigManager(path)
            result = manager.load()
            manager.save()
            saved = json.loads(path.read_text(encoding="utf-8"))

            self.assertEqual(
                result["full_match"]["profiles"]["home"]["intro_1"],
                "home-full-intro.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["home"]["intro_1"],
                "",
            )
            self.assertEqual(
                result["full_match"]["profiles"]["away"]["intro_1"],
                "away-full-intro.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["away"]["intro_1"],
                "away-highlight.mp4",
            )
            self.assertEqual(saved["schema_version"], 4)
            self.assertEqual(
                saved["full_match"]["profiles"]["home"]["intro_1"],
                "home-full-intro.mp4",
            )

    def test_schema_3_migration_recovers_legacy_flat_intro_from_pre_v3_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            current = {
                "schema_version": 3,
                "workflow": {"venue": "away"},
                "combined_highlights": {
                    "profiles": {
                        "home": {"intro_1": "home-highlight-intro.mp4", "intro_2": "", "outro": ""},
                        "away": {"intro_1": "away-full-match-intro.mp4", "intro_2": "", "outro": ""},
                    }
                },
                "full_match": {"source_video": "D:/Matches/source.mp4"},
            }
            backup = {
                "schema_version": 1,
                "workflow": {"venue": "away"},
                "combined_highlights": {
                    "profiles": {
                        "home": {"intro_1": "home-highlight-intro.mp4"},
                        "away": {"intro_1": ""},
                    }
                },
                "full_match": {
                    "intro_1": "away-full-match-intro.mp4",
                    "intro_2": "",
                    "outro": "",
                },
            }
            path.write_text(json.dumps(current), encoding="utf-8")
            backup_path = path.with_name(f"{path.name}.pre-v3-20261218-090001.bak")
            backup_path.write_text(json.dumps(backup), encoding="utf-8")

            manager = ConfigManager(path)
            result = manager.load()

            self.assertEqual(
                result["full_match"]["profiles"]["away"]["intro_1"],
                "away-full-match-intro.mp4",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["away"]["intro_1"],
                "",
            )
            self.assertEqual(
                result["combined_highlights"]["profiles"]["home"]["intro_1"],
                "home-highlight-intro.mp4",
            )

    def test_malformed_file_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            path.write_text("{invalid json", encoding="utf-8")
            manager = ConfigManager(path)

            loaded = manager.load()

            self.assertEqual(loaded["ui_theme"], "Light")
            self.assertEqual(path.read_text(encoding="utf-8"), "{invalid json")
            self.assertTrue(manager.warnings)

    def test_saving_after_malformed_config_keeps_a_recovery_copy(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "football_suite_config.json"
            malformed = "{not valid json"
            path.write_text(malformed, encoding="utf-8")

            manager = ConfigManager(path)
            manager.load()
            manager.set_value("ui_theme", "Dark")

            backups = list(Path(temporary).glob("*.invalid-*.bak"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), malformed)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["ui_theme"], "Dark")

    def test_default_recording_destination_matches_existing_application(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manager = ConfigManager(Path(temporary) / "new-config.json")
            loaded = manager.load()
            self.assertEqual(
                loaded["recording_destination"],
                str(Path.home() / "Videos" / "Football Recordings"),
            )

    def test_future_schema_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.json"
            path.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")
            with self.assertRaises(ConfigurationError):
                ConfigManager(path).load()


if __name__ == "__main__":
    unittest.main()
