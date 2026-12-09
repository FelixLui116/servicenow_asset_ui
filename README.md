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

## 程式流程

以下依目前程式的實際行為整理（非規格）。程式更改時同步更新本章。

### 共通

- 先按 **Start Edge CDP** 開啟 Edge（`http://127.0.0.1:9222`），在該視窗登入 ServiceNow；**Check CDP** 只檢查連線。
- 所有動作在背景執行，結果寫入 **Status**；錯誤會彈窗，完整內容保留在 Status。
- New Starter／Refresh 會在 **Execution Progress** 顯示每一步狀態（running／done／skipped／failed）。
- 開關選項在 **Settings → Open Return stock update Option** 和 **Open New Starter Option**。
- 已完成的步驟不會自動重做；中途失敗時，錯誤訊息會說明哪些已完成，不要整個流程重跑。

### Search

| 按鈕 | 做什麼 | 會不會儲存 |
|---|---|---|
| Search by User OR Tag | 以 Assigned To（username）或 Asset Tag 在硬體清單搜尋 | 不會 |
| Open Record | 用 Asset Tag 開啟硬體記錄 | 不會 |

### Return stock update final（收回舊機入庫）

輸入：Asset Tag、Substate（Available／Pending disposal）、Excel 工作表（Black／White／Shelf）。

1. 用 Asset Tag 開啟硬體記錄。
2. State → In stock（可關）。
3. Substate → UI 選擇的值（可關）。
4. Comments 追加 `dd.mm.yyyy - Laptop returned to Leicester BP - 原 Assigned to`（中間文字可在 Settings 改；可關）。
5. 清空 Assigned to，先保存原用戶名稱（可關）。
6. Location → Settings 的 Hardware Location（可關）。
7. Deployment Locale 不變。
8. 讀取 Model，顯示在 Update 區的 Model (last update)。
9. 按 **Update** 儲存 asset。
10. 啟用 Auto Update Excel 時，以桌面 Excel 在選定工作表新增一列：Model、Serial、日期（dd/mm/yyyy）、`Returned: 原用戶`。失敗即停止。
11. 用正式 Serial Number 對照 **Return Ticket List** 快取（唯讀）：
    - 有匹配：彈窗列出 ticket，可複製 `Ticket Number | Assigned to`。
    - 確定沒有匹配：只寫入 Status。
    - 部分 ticket 序號讀不到：彈警告（不等於沒有匹配）。
    - 不寄信、不修改 ticket。

**stock return (No Save, No Excel)**：做第 1–8 步，**不按 Update、不寫 Excel**，用來先檢查。

**Update Excel**（Excel Update 區）：網頁版 Excel 測試寫入，會先彈確認，寫入後等待 Saved、重新載入並讀回核對。不經過 ServiceNow。

> 注意：目前儲存前沒有另外核對 Asset Tag／Serial Number；Excel 的 Serial 欄寫的是輸入的 Asset Tag，不是讀回的正式序號。

### Return Ticket List（Top Bar）

- 用途：檢查收回的舊機是否在自己或同事的 Year Refresh ticket 上。
- 範圍：FIELD SUPPORT ENGINEERS UNITED KINGDOM、active、未 Resolved／Closed Complete、Description 含 Year Refresh、不限 Assigned to。
- 欄位：Ticket Number、Assigned to、Old Serial Number、Requested for。
- 只存在本次 Helper 記憶體，關閉即清除；首次開啟或 Return 對照時載入，之後重用，按 **Refresh List** 才重讀。
- 快取不是即時狀態，修改 ticket 前要再核對。

### New Starter

輸入：Serial Number（新機）、Ticket Num、UPS number（選填）。

1. **Validate Inputs**：檢查 Serial Number、Ticket Num。
2. **Read Ticket**：在 SN MyTask List 開啟 ticket，讀取 Description、Requested for、Email、Manager、GPID、Location、Job Function、Site。
3. **Update Excel**：New Kit Excel，B 欄對照新機序號，寫入 C 日期、D Ticket、E Notes、F Issued By、G UPS（有值才寫）。失敗即停止：ticket 不儲存、新機不改、不寄信。
4. **Save Ticket**：
   - Work notes 追加 `Assign Laptop: 新機序號`；有 UPS 時再加 `UPS tracking number: …`。
   - Description 前加 `[Shipping]`（有 UPS）或 `[Await collection]`。
   - 按 Update 儲存 ticket。
5. **Edit New Asset**：State → In use、Assigned to（用 Email reference，失敗可用 GPID）、Deployment Locale（依 Location／Job Function 對應表）、Comments 追加 `dd.mm.yyyy - Ticket - 描述`。
6. **Save New Asset**：先核對畫面上的 Serial Number／Asset Tag 與輸入一致，再按 Update。
7. **Submit Email**（勾選 **Send Email (Refresh / New Starter)** 時）：
   - To：Requestor manager 正式 Email；CC 無；稱呼 Hi {manager first name}。
   - 有 UPS 用 UPS Delivery 內容，否則用 Collection。
8. **Save Notification Status**：Collection 時，ticket Work notes 追加 `Email send to Requestor manager for collection`。

不勾選 Send Email：做完資料更新，跳過寄信和第 8 步。

### Refresh

與 New Starter 共用上面的流程，另外：

- **Save Old Asset**（在 Read Ticket 之後、Update Excel 之前；Description 含 Year Refresh 時才做）：
  1. 讀取 ticket 上的舊機序號，用 REST 讀 Warranty expiration。
  2. 分類：已過保／3 個月內到期／尚餘超過 3 個月；舊機日期缺失即停止，不當作已過保。
  3. 用 REST（唯讀）從 ticket 取得 Requested for 的內部 sys_id，列出此用戶名下全部 hardware（所有分頁）。
  4. 主視窗右側出現 **Refresh Approval** 面板（主視窗暫時加寬）：
     - 用戶名稱、設備數量、舊機保固；
     - 表格：Asset tag、Serial Number、Category、Model、State、Warranty exp.、Warranty status；ticket 舊機以黃色標示；
     - 提示：舊機不在此用戶名下；用戶還有其他設備（可能有之前更換未歸還的機器）；
     - 設備清單讀取失敗時顯示「unavailable - NOT zero devices」，仍由使用者決定。
  5. 一律要按 **Approve** 才繼續；按 **Stop** 即停止，什麼都不更新、不寄信。按下後面板收起，視窗回復原寬度。
  6. 舊機 Comments 追加 `dd.mm.yyyy - Ticket - 描述 - Await return` 並儲存。
- **Save Ticket**：只追加 Work notes，不改 Description。
- **Submit Email**：To 用戶本人 Email；CC 無；有 UPS 用 Delivery，否則 Collection。
- **Save Notification Status**：ticket Description 加 `[Shipping]`／`[Await Collection]`。此時**不寄 Strike 1**，等確認用戶收到或領取。

### Check device list（Strike 流程）

讀取 SN MyTask List 的 Refresh ticket，分成兩個表：

1. **Await return**：Description 以 `**Await return` 開頭。顯示 Strike state、Days Remaining、End Date、Match Excel。
2. **Shipping / Await Collection**：等待用戶收到／領取的新機。

點欄位標題可排序。點 **Send Email** 時：

| 目前狀態 | 寄出 | End Date | 門檻 |
|---|---|---|---|
| 2026-12-09 | New Starter／Refresh：Update Excel 改在 Save Ticket 之前 | 順序改為 Read Ticket →（Refresh：Save Old Asset）→ Update Excel → Save Ticket → 新機 → 寄信。Excel 失敗時 ticket 不儲存，錯誤訊息列出已完成的步驟。 | 模擬測試（以假函式驗證呼叫順序）；未實測 |
| 2026-12-09 | Refresh：用戶設備清單 + 右側 Approve 面板 | Refresh 讀取舊機保固後，右側面板列出 Requested for 名下全部 hardware 及保固，按 Approve 才繼續、Stop 停止。取代原本的保固 Yes／No 彈窗；原本已過保會自動繼續，現在一律要按 Approve。 | 模擬測試（面板 UI、REST 查詢用假資料）；未在 ServiceNow 唯讀實測 |
| 2026-12-09 | README 新增「程式流程」章節 | 依目前程式整理各按鈕與流程；只有文件，程式未改。 | 讀碼整理；未實際執行 |
| Shipping／Await Collection（確認已收到） | Strike 1 | 今天 + 30 天 | — |
| Strike 1 | Strike 2 | 保留原日期 | 剩少於 14 天；未達彈 Yes／No |
| Strike 2 | Strike 3（CC manager） | 保留原日期 | 已逾期；未達彈 Yes／No |
| Strike 3 | 不再寄 | — | — |

- 寄信前會重新讀 ticket，狀態改變就不寄。
- Strike 信件為 High Importance，含 Ticket Number、舊機序號。
- 寄出後 Description 改為 `**Await return Strike-X End dd/mm/yyyy] 原描述`，Work notes 追加 `Email send for Return device - Strike X`，再儲存。
- 郵件已送出但 ticket 儲存失敗：**不要重寄**，只補儲存。

### Walk-up Update

| 按鈕 | 做什麼 | 會不會儲存 |
|---|---|---|
| Walk-up Update | 桌面 Excel「Walk-Ups at BP.xlsx」新增一列：日期（dd/mm/yyyy）、Name、Descriptions | 寫入 Excel |
| INC Create | 開啟 INC 建立表單，填入 Channel=Walk-in、CI=LAPTOP、Assignment group、Assigned to、Short description | **不提交** |
| Walk-up & INC | 尚未實作，只在 Status 顯示輸入值 | 不會 |

### Open Excel

**Walk-up**／**Build room**：用桌面 Excel 開啟對應活頁簿，不寫入。

### Email Templates（Top Bar）

Refresh Collection／UPS Delivery、New Start Collection／UPS Delivery、Strike 1–3、Offboarding Process。開啟視窗後可修改內容，**Open Outlook Draft** 只開草稿，由使用者自己按 Send。

### 其他按鈕

- **Test Rset API**：用 Ticket Num 以 REST 唯讀讀取 ticket 資料，不更新、不寄信。
- **Check Email**：**會真的寄出**一封 New Start UPS Delivery 測試信到私人設定裡的測試地址；不受 Send Email 勾選影響。
- **Admin Tools**（Top Bar）：開啟 CM Remote Control、Remote Desktop、Computer Management、AD Users and Computers；不會自動輸入 UAC 密碼。
- **Clear Inputs**（Top Bar）：清空主畫面輸入欄（Instance URL 保留）。

### 尚未實作

Teams 通知、真正的 Outlook @mention、Walk-up & INC、網頁版 Excel 的多人游標偵測。

## 修改紀錄

每次修改程式時，同時在這裡新增一筆紀錄，和程式在同一個 commit 提交。最新的在最上面。

| 日期 | 修改 | 位置／使用方式 | 驗證程度 |
|---|---|---|---|
| 2026-12-09 | 新增 Offboarding Process 郵件範本 | Email Templates → Offboarding Process。填 To、Leaver Name、Leave date、Line Manager、Equipment（一行一項），按 Open Outlook Draft 只開草稿，不自動寄出。連結改為直接連 Apple 官方頁面。`open_outlook_draft` 新增 `[文字](https://...)` 轉連結。 | 模擬測試；未在 Outlook 實測 |
| 2026-12-09 | Return 對照確定沒有匹配時不彈窗 | 結果改寫入 Status。部分序號讀不到（Incomplete）時仍會彈警告。 | 模擬測試 |
| 2026-12-08 | Check device list 欄位排序 | 點欄位標題排序，再點一次反向（▲／▼）。Strike state 按數字、Days Remaining 和 End Date 按日期；空白排最後。只改顯示順序。 | 模擬測試；未用真實清單實測 |
| 2026-12-07 | Return 匹配彈窗可複製 | 匹配彈窗下方列出 `Ticket Number \| Assigned to`，可選取複製，或按 Copy。 | 模擬測試 |
