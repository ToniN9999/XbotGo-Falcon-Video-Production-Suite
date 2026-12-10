import json
import tempfile
import unittest
from pathlib import Path

import falcon_highlights as highlights


class MarkerEditorTests(unittest.TestCase):
    def test_edits_are_saved_separately_from_original_mark_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video = root / 'match.mp4'
            video.write_bytes(b'not a real video; this test only checks marker sidecars')
            data = root / '.data'
            data.mkdir()
            mark = data / 'match.mark'
            original = [{"type": "click", "time": 12.5}, {"type": "click", "time": 42.0}]
            mark.write_text(json.dumps(original), encoding='utf-8')
            config = root / 'config.json'
            config.write_text(json.dumps({"highlights": {"marker_types": ["click"]}}), encoding='utf-8')

            cfg, events, sidecars, edits_path = highlights.load_marker_events(video, config)
            self.assertEqual([x['time_seconds'] for x in events], [12.5, 42.0])
            events[0]['time_seconds'] = 14.25
            events.append({"marker_index": 3, "type": "click", "time_seconds": 77.0})
            highlights.save_marker_events(edits_path, events)

            cfg2, edited, _, _ = highlights.load_marker_events(video, config)
            self.assertEqual([x['time_seconds'] for x in edited], [14.25, 42.0, 77.0])
            self.assertEqual(json.loads(mark.read_text(encoding='utf-8')), original)

    def test_empty_edited_list_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video = root / 'match.mp4'
            data = root / '.data'
            data.mkdir()
            (data / 'match.mark').write_text('[{"type":"click","time":1}]', encoding='utf-8')
            config = root / 'config.json'
            config.write_text(json.dumps({"highlights": {"marker_types": ["click"]}}), encoding='utf-8')
            edits_path = highlights.marker_edits_path(video)
            edits_path.write_text('[]', encoding='utf-8')
            with self.assertRaises(highlights.FalconHighlightsError):
                highlights.load_marker_events(video, config)

    def test_legacy_custom_marker_type_config_is_normalised_to_click(self):
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / 'config.json'
            config.write_text(json.dumps({"highlights": {"marker_types": ["goal", "foul"]}}), encoding='utf-8')
            cfg = highlights.load_config(config)
            self.assertEqual(cfg["marker_types"], ["click"])



if __name__ == '__main__':
    unittest.main()