# XbotGO Football Match Production Suite — V4.3.4

V4.3.4 is a Camera Download usability and logging refinement release for the native Qt application.

## Run the V4 application

Double-click `Football Match Production Suite.bat` in the application root. The launcher identifies the version it starts.

On a fresh Python environment, install dependencies from the application root:

```powershell
py -m pip install -r ".\Suite Files\requirements.txt"
```

## Camera Download

- All action buttons, including Search, Download, Resume, Stop and Open folder, are sized to the same 30px height as Browse. Sizing is applied after the application theme stylesheet.
- A setup note explains that the Falcon must be connected to a power source before switching it on so it can connect to the local Wi-Fi network.
- Six recording rows are visible by default. Additional rows scroll inside the Falcon recordings table.
- Recording and Match share the remaining column width; fixed metadata columns retain their set widths.

## Logs

- The log formatter uses fixed-width level and logger-name fields so the pipe separators and message column line up.
- The Logs viewer also pads existing log entries for consistent alignment.
- Newest entries remain at the top, with automatic refresh while the Logs tab is selected.

## Version identity

The Python package version, `VERSION.txt`, and Windows launcher are all set to V4.3.4.

## Validation

Automated regression checks cover the six-row table, equal Camera Download button heights, Falcon power/Wi-Fi guidance, log polling and fixed-width log formatting. A visual check on the target Windows PC is still required. No long camera transfer is needed to validate these UI changes.

V3.0.3 remains untouched as the production fallback.
