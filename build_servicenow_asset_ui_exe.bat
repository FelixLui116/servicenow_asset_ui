@echo off
cd /d "%~dp0"

py -3 -m py_compile servicenow_asset_ui.py || goto :error
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name ServiceNowAssetHelper servicenow_asset_ui.py || goto :error

if exist "servicenow_asset_ui.settings.json" (
    copy /Y "servicenow_asset_ui.settings.json" "dist\servicenow_asset_ui.settings.json" >nul
)

echo.
if exist "servicenow_private_config.json" (
    copy /Y "servicenow_private_config.json" "dist\servicenow_private_config.json" >nul
)
echo Build complete:
echo %~dp0dist\ServiceNowAssetHelper.exe
goto :eof

:error
echo.
echo Build failed.
exit /b 1
