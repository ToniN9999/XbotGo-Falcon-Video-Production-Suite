# XbotGO Football Match Production Suite — V4.3.5

V4.3.5 is a small Camera Download presentation refinement for the native Qt application.

## Run the V4 application

Double-click `Football Match Production Suite.bat` in the application root. The launcher identifies the exact application version it starts.

On a fresh Python environment, install dependencies from the application root:

```powershell
py -m pip install -r ".\Suite Files\requirements.txt"
```

## Camera Download presentation

- All Camera Download action buttons are synchronised to the rendered height of the Browse button after the page is shown and laid out.
- The Falcon power and Wi-Fi setup instruction uses the same 10pt text size as the status guidance below the progress bars.
- Existing six-row table, column widths and scrolling behaviour are unchanged.

## Version identity

The Python package version, `VERSION.txt`, Camera Download milestone and Windows launcher are all set to V4.3.5.

## Validation

The Windows CI workflow checks Python compilation and the Qt smoke tests. The Camera Download UI test now shows the window and processes the Qt layout before asserting that all action buttons match Browse. A visual check on the target Windows PC is still required.

V3.0.3 remains untouched as the stable production fallback.
