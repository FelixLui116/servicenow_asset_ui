// npm i -D playwright
// npx playwright install chromium
// node servicenow_playwright.js

const { chromium } = require("playwright");

// ====== 你先改這裡 ======
const SNOW_URL = "https://your-instance.service-now.com";
const USERNAME = "your_user";
const PASSWORD = "your_pass";
const TABLE_NAME = "alm_asset_list.do";
const ASSET_QUERY = "ASSET0001";

const FIELD_UPDATES = {
  "alm_asset.install_status": "In use",
  "alm_asset.location": "Taipei",
};
// ========================

async function login(page) {
  await page.goto(`${SNOW_URL}/login.do`, { waitUntil: "domcontentloaded" });
  await page.fill("#user_name", USERNAME);
  await page.fill("#user_password", PASSWORD);
  await page.click("#sysverb_login");
  await page.waitForLoadState("networkidle");
}

async function getMainFrame(page) {
  await page.goto(`${SNOW_URL}/${TABLE_NAME}`, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);
  const frame = page.frame({ name: "gsft_main" });
  if (!frame) {
    throw new Error("找不到 gsft_main iframe，請確認你的 ServiceNow 畫面。");
  }
  return frame;
}

async function searchAsset(frame) {
  const searchSelectors = [
    "input.list_filter",
    "input[placeholder*='Search']",
    "input.form-control.list_header_search",
  ];

  let found = null;
  for (const sel of searchSelectors) {
    const locator = frame.locator(sel).first();
    if (await locator.count()) {
      found = locator;
      break;
    }
  }

  if (!found) {
    throw new Error("找不到 list 搜尋框，請調整 selector。");
  }

  await found.fill(ASSET_QUERY);
  await found.press("Enter");
  await frame.waitForTimeout(1500);
}

async function openFirstRecord(frame) {
  const recordSelectors = [
    "table.list2_body tbody tr td a.linked",
    "table.data_list_table tbody tr td a",
  ];

  let link = null;
  for (const sel of recordSelectors) {
    const locator = frame.locator(sel).first();
    if (await locator.count()) {
      link = locator;
      break;
    }
  }

  if (!link) {
    throw new Error("找不到 record 連結，請調整 selector。");
  }

  await link.click();
  await frame.waitForSelector("#sysverb_update");
}

async function updateFieldsAndSave(frame) {
  for (const [fieldName, value] of Object.entries(FIELD_UPDATES)) {
    const byName = frame.locator(`[name='${fieldName}']`).first();
    if (!(await byName.count())) {
      throw new Error(`找不到欄位: ${fieldName}，請調整欄位 name。`);
    }
    await byName.fill(value);
  }

  const saveButton = frame.locator("#sysverb_update").first();
  if (!(await saveButton.count())) {
    throw new Error("找不到 Save/Update 按鈕。");
  }
  await saveButton.click();
}

(async () => {
  const browser = await chromium.launch({ headless: false });
  const context = await browser.newContext();
  const page = await context.newPage();

  try {
    await login(page);
    const frame = await getMainFrame(page);
    await searchAsset(frame);
    await openFirstRecord(frame);
    await updateFieldsAndSave(frame);
    console.log("完成：已修改欄位並儲存。");
  } catch (err) {
    console.error(`失敗: ${err.message}`);
  } finally {
    await page.waitForTimeout(2000);
    await browser.close();
  }
})();
