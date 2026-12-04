@echo off
cd /d "%~dp0"
set "SCRIPT=%~dp0servicenow_asset_ui.py"
set "PYW=%LocalAppData%\Programs\Python\Python312\pythonw.exe"

if exist "%PYW%" (
    start "" "%PYW%" "%SCRIPT%"
) else (
    start "" py -3 "%SCRIPT%"
)
