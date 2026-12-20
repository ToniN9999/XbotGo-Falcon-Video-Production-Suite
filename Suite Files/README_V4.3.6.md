# XbotGO Football Match Production Suite — V4.3.6

V4.3.6 corrects the compact Camera Download button styling.

## Run the V4 application

Double-click `Football Match Production Suite.bat` in the application root. The launcher identifies the exact application version it starts.

On a fresh Python environment, install dependencies from the application root:

```powershell
py -m pip install -r ".\Suite Files\requirements.txt"
```

## Camera Download button sizing

All Camera Download controls marked as compact (Browse, Search recordings, Download missing, Download selected, Resume selected, Stop and Open folder) use one shared style rule:
- Vertical padding: 5px
- Minimum height: 26px
- Maximum height: 30px

The selector explicitly targets both `primaryButton` and `secondaryButton` variants so the compact rule has sufficient specificity to override the general button styling. No runtime height copying is used.

The Falcon startup instruction remains at 10pt. The six-row recording table and aligned log formatting are unchanged.

## Version identity

The Python package version, `VERSION.txt`, Camera Download milestone and Windows launcher are all V4.3.6.

## Validation

The Windows CI workflow compiles Python files and runs the unit and Qt smoke tests. The Qt regression test shows the window before checking the actual button geometry and checks that the high-specificity compact selectors are present. A visual check on the target Windows PC is still required.

V3.0.3 remains untouched as the production fallback.
