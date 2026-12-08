# Falcon Highlights

Create short MP4 clips around XbotGo Falcon marker events.

## Requirements

- Python 3.9 or newer
- FFmpeg and `ffprobe` installed and available on Windows PATH

## Folder layout

The MP4 and its sidecars should follow Falcon Sync's layout:

```text
20261128/
  VID_20261128_093318_01_01.mp4
  .data/
    VID_20261128_093318_01_01.mark
    VID_20261128_093318_01_01.track
    VID_20261128_093318_01_01.vdata
```

## Run

Open PowerShell in the folder containing `falcon_highlights.py` and run:

```powershell
py falcon_highlights.py "C:\path\to\VID_20261128_093318_01_01.mp4"
```

The program creates a `highlights` folder beside the source MP4.

Check the plan without creating clips:

```powershell
py falcon_highlights.py "C:\path\to\VID_20261128_093318_01_01.mp4" --dry-run
```

If sidecars are stored somewhere else:

```powershell
py falcon_highlights.py "C:\path\to\recording.mp4" --data-dir "C:\path\to\.data"
```

## Configuration

Edit `falcon_highlights_config.json`:

- `before_seconds` / `after_seconds`: duration before and after each marker.
- `marker_types`: event types to clip. The supplied example uses `click`.
- `include_start_marker`: normally false because `start` is not a highlight.
- `encoding`: `accurate` is the default and re-encodes with the configured H.264/AAC settings for frame-accurate boundaries. Set to `copy` for faster, lossless stream copying, but clip boundaries may snap to nearby keyframes.
- `output_folder`: name of the folder created beside the MP4.
- `track_max_match_delta_seconds`: maximum allowed difference between a marker time and its nearest tracking frame.
- `track_header_pattern`: regular expression for the `.track` frame-header line. If a firmware update changes the line format, update this pattern. It must provide named groups `time`, `fps` and `frame`.
- `mark_time_field` / `mark_type_field`: JSON field names used by the `.mark` file.
- `mark_time_multiplier`: use `1.0` for seconds or `0.001` if a future firmware stores marker times in milliseconds.
- `track_time_format`: Python time format used for the time in each `.track` frame header.

The program writes a JSON manifest containing marker times, matched tracking frame numbers, clip windows and output filenames.

## Notes

- The MP4's actual duration from `ffprobe` is authoritative. `.vdata` is a fallback if `ffprobe` cannot read the video.
- The program checks the marker against `.track` and will stop with a clear error if the timing relationship changes beyond the configured tolerance.
- Stream-copy mode may align clip boundaries to nearby keyframes. Use `encoding: "accurate"` when exact frame boundaries matter; this is slower and re-encodes the clips.
- The program never changes or deletes the source MP4 or Falcon sidecar files.
