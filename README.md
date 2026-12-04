# ServiceNow Asset Helper

Desktop asset-management helper, with Selenium, Playwright and Power Automate Desktop examples.

Start the Python UI with `run_servicenow_asset_ui.bat`. See `servicenow_automation_readme.md` for the automation examples. The UI requires Python and Playwright; the Selenium example additionally uses selenium and webdriver-manager.

## Local configuration

`servicenow_asset_ui.settings.json` contains UI settings and is intentionally excluded from Git. Configure your instance, workbook links, worksheet names and workflow preferences in the UI.

`servicenow_private_config.json` optionally supplies machine-specific values through `project_config.py`. It is intentionally excluded from Git because it can contain internal URLs, record identifiers, locations and personal contact details. Existing local values were retained during upload preparation. A fresh clone uses generic placeholders and empty location mappings; configure it for your own environment before running workflows.

For the JavaScript Edge check, set `SERVICENOW_TARGET_URL` or supply `check_edge_hardware_playwright_target` in the private configuration file. Keep both local JSON files beside the executable when using a packaged build.

Browser profiles, sign-in state, caches, generated builds, dependency folders, environment files and private key files are excluded by `.gitignore`.
