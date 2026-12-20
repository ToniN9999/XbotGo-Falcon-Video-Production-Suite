# XbotGO Football Match Production Suite — V4.5.8

V4.5.8 is a visual refinement to the static XbotGO branding assets. V4.5.7 aligned the accent hue but retained all of the original saturation differences; visual review showed that this was not producing a sufficiently consistent cyan palette.

## Master colour source

The bottom full logo's GO lettering remains the master. The preparation tool now samples both the median hue and median saturation from that region rather than taking hue alone.

## Updated palette treatment

The master hue and saturation are applied to visible cyan/teal accent pixels throughout all eight PNG/ICO files in `Suite Files/assets/branding`:

- Top wordmark and bottom full logo.
- Light-background logo and horizontal sidebar logo.
- Football, camera, swooshes, outlines and other cyan/teal details.
- Application icon PNG and ICO variants.

Each selected pixel retains its original brightness/value and alpha. This maintains shading, glows, highlights and transparent edges while giving the cyan accents a more consistent base colour. Low-value navy shadows and pixels outside the cyan/teal range remain unchanged.

The updated image files are committed to the branding folder. The application continues to load these assets directly; no runtime image recolouring is used.

## Reproducibility

`Suite Files/tools/brand_palette.py` extracts the bottom-logo master hue and saturation and applies them to the branding assets. The dedicated GitHub workflow regenerates and commits the artwork when the palette tool changes. The Windows V4 workflow runs the palette tests.

## Other V4.5 functionality

The existing V4.5.7 feature set is retained, including persisted preview preferences, Mini Player clip boundaries, separate progress ETAs, smoothed final-render timing and Combined Highlights preflight/table population.

## Validation

**Windows CI passed:** Python compilation succeeded and all **117 unit and Qt smoke tests passed** on Windows Server 2025 with Python 3.12 and PySide6 6.12.1.

The tests verify master hue and saturation matching, while preserving each selected pixel's brightness/value and alpha and leaving deep shadows and non-cyan pixels unchanged. The branding preparation workflow successfully regenerated all eight PNG/ICO assets from the bottom-logo master palette.
