# Power Automate Desktop 流程（ServiceNow Asset 修改）

## 先建 Variables
- `vUrl` = `https://your-instance.service-now.com`
- `vUser` = `your_user`
- `vPass` = `your_pass`
- `vTable` = `alm_asset_list.do`
- `vAssetQuery` = `asset tag 或 name`
- `vNewState` = `In use`（示例）
- `vNewLocation` = `Taipei`（示例）

## Flow 動作順序
1. `Launch new Chrome`
2. `Go to web page`
   - URL: `%vUrl%/login.do`
3. `Populate text field on web page`
   - Username 欄位填 `%vUser%`
4. `Populate text field on web page`
   - Password 欄位填 `%vPass%`
5. `Press button on web page`
   - Login
6. `Go to web page`
   - URL: `%vUrl%/%vTable%`
7. `Populate text field on web page`
   - List search 欄位填 `%vAssetQuery%`
8. `Send keys`
   - `{ENTER}`
9. `Extract data from web page`
   - 取第一筆 record 連結（href）
10. `Go to web page`
   - 開第一筆 record URL
11. `Populate text field on web page`
   - 修改狀態欄位（例如 `alm_asset.install_status`）
12. `Populate text field on web page`
   - 修改位置欄位（例如 `alm_asset.location`）
13. `Press button on web page`
   - `Update` 或 `Save`

## 建議加上
- `Wait for web page content`
- `If web page contains`（找不到 record 時發通知）
- `Take screenshot of web page`（失敗留證據）
