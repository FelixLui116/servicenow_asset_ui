// Usage:
// 1) npm i -D playwright
// 2) npx playwright install msedge
// 3) node check_edge_hardware_playwright.js
//
// 目的:
// - 用 Playwright 開 Edge
// - 進入指定 ServiceNow Hardware list
// - 檢查標題 / URL
// - 嘗試讀取第一筆 record 文字

const { chromium } = require("playwright");

let localConfig = {};
try { localConfig = require("./servicenow_private_config.json"); } catch (error) {
  if (error.code !== "MODULE_NOT_FOUND") throw error;
}

const TARGET_URL =
  (process.env.SERVICENOW_TARGET_URL || localConfig.check_edge_hardware_playwright_target || "https://your-instance.service-now.com/alm_hardware_list.do?sysparm_clear_stack=true");

async function getMainFrame(page) {
  // ServiceNow classic list 多半在 gsft_main iframe
  await page.waitForTimeout(1200);
  const frame = page.frame({ name: "gsft_main" });
  return frame || null;
}

async function getFirstRecordText(frameOrPage) {
  const selectors = [
    "table.list2_body tbody tr td a.linked",
    "table.data_list_table tbody tr td a",
    "table tbody tr td a",
  ];

  for (const sel of selectors) {
    const item = frameOrPage.locator(sel).first();
    if ((await item.count()) > 0) {
      const text = (await item.textContent()) || "";
      return text.trim();
    }
  }
  return null;
}

(async () => {
  const browser = await chromium.launch({
    channel: "msedge",
    headless: false,
  });

  const context = await browser.newContext();
  const page = await context.newPage();

  try {
    await page.goto(TARGET_URL, { waitUntil: "domcontentloaded" });
    await page.waitForLoadState("networkidle");

    const title = await page.title();
    const currentUrl = page.url();

    // 若在登入頁，提示使用者先登入
    if (
      currentUrl.includes("login.do") ||
      currentUrl.includes("login_with_sso") ||
      title.toLowerCase().includes("login")
    ) {
      console.log("狀態: 目前在登入頁，請先在 Edge 完成登入再重跑。");
      console.log(`Title: ${title}`);
      console.log(`URL: ${currentUrl}`);
      return;
    }

    const frame = await getMainFrame(page);
    const scope = frame || page;
    const firstRecord = await getFirstRecordText(scope);

    console.log("狀態: 已開啟頁面");
    console.log(`Title: ${title}`);
    console.log(`URL: ${currentUrl}`);

    if (firstRecord) {
      console.log(`第一筆資料: ${firstRecord}`);
    } else {
      console.log("第一筆資料: 未找到（可能 selector 與你畫面不同）");
    }
  } catch (err) {
    console.error(`檢查失敗: ${err.message}`);
  } finally {
    await page.waitForTimeout(2000);
    await browser.close();
  }
})();
