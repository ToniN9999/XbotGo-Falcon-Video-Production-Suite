# XbotGO Football Match Production Suite — V4.6.3

V4.6.3 corrects the General settings layout, aligns Destination Match Name fields, and improves Full Match export logging.

## Settings → General
General contains exactly two top-level cards: **Application Colour** and **Intro & Outro**.

The Intro & Outro card contains exactly two sub-cards:
- **Home Match:** Highlight Intro, Full Match Intro, Squad Intro and Outro.
- **Away Match:** Highlight Intro, Full Match Intro, Squad Intro and Outro.

The Full Match Intro is directly below the Highlight Intro in each venue sub-card. Full Match generation uses the selected venue's Full Match Intro, followed by its Squad Intro, the complete Falcon source recording, and its Outro.

The separate Full Match Intro Profiles card has been removed from Settings → Full Match. Full Match export quality, audio and thumbnail settings remain on that tab.

## Destination layout
The Match Name input expands to the Destination card's right inner margin on both Highlight Generation and Full Match Generation. Its right inset matches the Source Recording path input's left inset.

## Full Match logging
The exporter log adapter accepts both legacy one-argument messages and level/message callbacks. Unexpected export exceptions are recorded with traceback and source/output/profile context; a concise error is also forwarded to the application task log.

## Export engine
The existing `falcon_full_match_export.py` pipeline is retained. No change has been made to its NVDEC/NVENC segmented export, single-pass fallback, graphics preparation, stream-copy assembly or quality settings.

## Validation status
The release includes targeted regression tests for the exporter log callback and Destination input sizing. Automated tests and real Falcon HEVC/NVENC acceptance must pass before this release is considered production-verified.
