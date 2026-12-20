# XbotGO Football Match Production Suite — V4.5.7

V4.5.7 replaces runtime recolouring with a reproducible, static branding palette update. The GO lettering in the bottom full logo is the master cyan reference. Its hue is applied throughout the rest of the branding artwork, not just to the wordmark lettering.

## Master colour source

The master is sampled from the GO lettering in `XbotGO_About_Logo.png`. The current source measures **180.71° HSV**. The preparation tool derives this hue from the image itself rather than hardcoding a sampled RGB value.

## Assets updated

The common master hue is applied to cyan/teal accents in:

- `XbotGO_Wordmark.png`
- `XbotGO_About_Logo.png`
- `XbotGO_About_Logo_Light.png`
- `XbotGO_Sidebar_Logo.png`
- `XbotGO_App_Icon_1024.png`
- `XbotGO_App_Icon_512.png`
- `XbotGO_App_Icon_256.png`
- `XbotGO_App_Icon.ico`

This includes the GO lettering and the visible cyan/teal details in the football, camera, swooshes, outlines, highlights and other accent artwork. Deep navy shadows and low-value pixels are intentionally left unchanged.

## Image quality preservation

The processing changes hue only within the selected cyan/teal range. Per-pixel saturation, brightness/value and transparency are retained. Dark navy/near-black shadows are excluded from the transform. This keeps the original gradients, glow, shading, highlights, shadows and anti-aliased edges instead of replacing the accents with one flat RGB colour.

The PNG and ICO files are updated in `Suite Files/assets/branding`. The application loads them directly; there is no runtime pixel recolouring.

## Reproducibility

`Suite Files/tools/brand_palette.py` contains the Pillow-based palette preparation process. The dedicated `.github/workflows/normalise-branding.yml` workflow runs it on changes to that tool and commits the generated image files to `v4-development`. The Windows V4 test workflow checks the processing functions with unit tests.

## Other V4.5 functionality

The V4.5.6/V4.5.5 feature set is retained:

- Saved fullscreen and Mini Player preferences.
- Mini Player selected-clip boundaries with a full-recording seek timeline.
- Separate current-stage and overall progress ETAs with smoothed final-render estimates.
- Combined Highlights preflight that populates the planned clips table before generation/export.
- Automatic generation of missing clips followed by Combined Export.

## Validation

**Windows CI passed:** Python compilation succeeded and all **117 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1.

The branding workflow successfully processed all eight PNG/ICO assets using the bottom logo's measured master hue. New tests cover master-hue extraction, hue normalisation, preservation of saturation/value/alpha, and exact preservation of pixels outside the selected accent range.

V4.6 remains reserved for Full Match tab development.
