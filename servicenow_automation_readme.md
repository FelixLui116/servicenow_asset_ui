# ServiceNow 資產修改自動化（即用版）

這份資料提供三種做法，流程一致：
1. 開 ServiceNow
2. 搜尋 asset
3. 點進 record
4. 改欄位
5. Save

## 1) Power Automate Desktop（PAD）

請直接照 [pad_flow_steps.md](pad_flow_steps.md) 建 Flow。

## 2) Selenium（Python）

### 安裝
```powershell
py -m pip install selenium webdriver-manager
```

### 執行
```powershell
py servicenow_selenium.py
```

### 你要先改
- `SNOW_URL`
- `USERNAME` / `PASSWORD`
- `TABLE_NAME`
- `ASSET_QUERY`
- `FIELD_UPDATES`

## 3) Playwright（Node.js）

### 安裝
```powershell
npm init -y
npm i -D playwright
npx playwright install chromium
```

### 執行
```powershell
node servicenow_playwright.js
```

### 你要先改
- `SNOW_URL`
- `USERNAME` / `PASSWORD`
- `TABLE_NAME`
- `ASSET_QUERY`
- `FIELD_UPDATES`

## 注意（ServiceNow 常見差異）
- 每家公司的欄位 `name/id` 可能不同，`FIELD_SELECTORS` 要改成你環境的 selector。
- 有些畫面在 iframe 裡，Selenium / Playwright 都已先示範「切入主 iframe」邏輯。
- 若你有 SSO/MFA，建議先手動登入，再讓腳本接續做查詢與修改。
