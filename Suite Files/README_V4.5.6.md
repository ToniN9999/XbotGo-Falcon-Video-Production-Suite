# XbotGO Football Match Production Suite — V4.5.6

V4.5.6 is a corrective maintenance revision for the V4.5 Highlight Generation interface. It restores the original XbotGO logo artwork after the broad colour-normalisation change in V4.5.5 altered details throughout the illustrations.

## Logo restoration

V4.5.5 replaced a wide range of saturated cyan/blue/green pixels with one flat RGB value. This affected more than the GO lettering: it changed detail in the football, camera, highlights and swoosh artwork.

V4.5.6 removes that processing entirely. The application now loads:

- `XbotGO_Wordmark.png`
- `XbotGO_About_Logo.png`

directly, with their original colours, gradients, highlights, shading and transparency. The source image files have not been modified.

**The logos are restored, not yet colour-matched.** The original artwork still contains slight colour differences between the two GO wordmarks. A proper match needs a targeted edit of the GO lettering only, ideally in the original logo artwork, rather than a broad filter over all cyan pixels.

## Other V4.5 features

The V4.5.5 changes remain in place:

- Persisted fullscreen and Mini Player preferences.
- Mini Player selected-clip playback boundaries and full-recording seek timeline.
- Separate current-stage and overall progress ETAs.
- Smoothed final-render ETA.
- Combined Highlights preflight that populates the planned clips table before generation/export.
- Automatic generation of missing clips followed by Combined Export.

## Validation

Windows CI validation is pending for this corrective revision. A regression test now confirms that branding images are loaded without altering their source pixel colours. The existing V4.5.x tests remain in place.

V4.5.5 previously passed 112 unit and Qt smoke tests on Windows. V4.5.6 must pass its own compile and test run before being handed back for local acceptance.

V4.6 remains reserved for Full Match tab development.
