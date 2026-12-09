# ServiceNow Asset Helper

Desktop asset-management helper, with Selenium, Playwright and Power Automate Desktop examples.

Start the Python UI with `run_servicenow_asset_ui.bat`. See `servicenow_automation_readme.md` for the automation examples. The UI requires Python and Playwright; the Selenium example additionally uses selenium and webdriver-manager.

## Local configuration

`servicenow_asset_ui.settings.json` contains UI settings and is intentionally excluded from Git. Configure your instance, workbook links, worksheet names and workflow preferences in the UI.

`servicenow_private_config.json` optionally supplies machine-specific values through `project_config.py`. It is intentionally excluded from Git because it can contain internal URLs, record identifiers, locations and personal contact details. Existing local values were retained during upload preparation. A fresh clone uses generic placeholders and empty location mappings; configure it for your own environment before running workflows.

For the JavaScript Edge check, set `SERVICENOW_TARGET_URL` or supply `check_edge_hardware_playwright_target` in the private configuration file. Keep both local JSON files beside the executable when using a packaged build.

Browser profiles, sign-in state, caches, generated builds, dependency folders, environment files and private key files are excluded by `.gitignore`.

## 更新流程（雲端 → GitHub → 本機）

本專案的修改由 Claude Code 雲端對話完成，修改會經過三個位置：

| 位置 | 說明 |
|---|---|
| 雲端容器 | Claude 修改程式和測試的地方。使用者電腦無法開啟。 |
| GitHub `FelixLui116/servicenow_asset_ui`，分支 `claude/epic-mayer-prc1m3` | 雲端改好後推送到這裡，作為雲端和本機之間的中轉。 |
| 本機專案資料夾（例如 `C:\Users\<帳號>\Testing_Codex\servicenow_asset_ui`） | 實際執行 Helper 的地方。要從 GitHub 拉下來才會更新。 |

流程：雲端修改 → 推送到 GitHub → 本機拉下來 → 重開 Helper。

雲端對話不會直接修改本機資料夾。目前本機資料夾沒有開放給雲端對話使用；如果要由 Claude 直接改本機，請在那台電腦上開 Claude Code 對話。

### 在本機拉下更新

1. 開啟命令提示字元（cmd），進入專案資料夾：

   ```bat
   cd C:\Users\<帳號>\Testing_Codex\servicenow_asset_ui
   ```

2. 先檢查本機有沒有未提交的修改：

   ```bat
   git status
   ```

   - 顯示 `nothing to commit, working tree clean`：繼續第 3 步。
   - 有修改過的檔案，或曾經手動套用過 patch 檔：先停下來，不要繼續，以免蓋掉本機修改。

3. 第一次切換到這個分支：

   ```bat
   git fetch origin claude/epic-mayer-prc1m3
   git checkout claude/epic-mayer-prc1m3
   ```

   之後再有更新，只需要：

   ```bat
   git pull origin claude/epic-mayer-prc1m3
   ```

4. 關掉 Helper，再用 `run_servicenow_asset_ui.bat` 重開，修改才會生效。

### 不會經過 Git 的檔案

`servicenow_asset_ui.settings.json`、`servicenow_private_config.json`、`.edge-cdp-profile/`、`build/`、`dist/` 等列在 `.gitignore`，只留在本機，拉更新時不會被覆蓋，也不會上傳。

## 修改紀錄

每次修改程式時，同時在這裡新增一筆紀錄，和程式在同一個 commit 提交。最新的在最上面。

| 日期 | 修改 | 位置／使用方式 | 驗證程度 |
|---|---|---|---|
| 2026-12-09 | 新增 Offboarding Process 郵件範本 | Email Templates → Offboarding Process。填 To、Leaver Name、Leave date、Line Manager、Equipment（一行一項），按 Open Outlook Draft 只開草稿，不自動寄出。連結改為直接連 Apple 官方頁面。`open_outlook_draft` 新增 `[文字](https://...)` 轉連結。 | 模擬測試；未在 Outlook 實測 |
| 2026-12-09 | Return 對照確定沒有匹配時不彈窗 | 結果改寫入 Status。部分序號讀不到（Incomplete）時仍會彈警告。 | 模擬測試 |
| 2026-12-08 | Check device list 欄位排序 | 點欄位標題排序，再點一次反向（▲／▼）。Strike state 按數字、Days Remaining 和 End Date 按日期；空白排最後。只改顯示順序。 | 模擬測試；未用真實清單實測 |
| 2026-12-07 | Return 匹配彈窗可複製 | 匹配彈窗下方列出 `Ticket Number \| Assigned to`，可選取複製，或按 Copy。 | 模擬測試 |
