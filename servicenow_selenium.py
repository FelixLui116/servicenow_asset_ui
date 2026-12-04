from __future__ import annotations

import time
from typing import Dict

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager


# ====== 你先改這裡 ======
SNOW_URL = "https://your-instance.service-now.com"
USERNAME = "your_user"
PASSWORD = "your_pass"

# 常見是 alm_asset_list.do，也可換 cmdb_ci_list.do 等
TABLE_NAME = "alm_asset_list.do"
ASSET_QUERY = "ASSET0001"

# key: 欄位名稱 (name 屬性) / value: 要寫入的值
FIELD_UPDATES: Dict[str, str] = {
    "alm_asset.install_status": "In use",
    "alm_asset.location": "Taipei",
}

# 欄位 selector（依你環境調整）
FIELD_SELECTORS = {
    "alm_asset.install_status": (By.NAME, "alm_asset.install_status"),
    "alm_asset.location": (By.NAME, "alm_asset.location"),
}
# ========================


def switch_to_main_iframe(driver: webdriver.Chrome, wait: WebDriverWait) -> None:
    driver.switch_to.default_content()
    # ServiceNow Classic 常在 gsft_main iframe
    iframe = wait.until(EC.presence_of_element_located((By.ID, "gsft_main")))
    driver.switch_to.frame(iframe)


def login(driver: webdriver.Chrome, wait: WebDriverWait) -> None:
    driver.get(f"{SNOW_URL}/login.do")

    wait.until(EC.presence_of_element_located((By.ID, "user_name"))).send_keys(USERNAME)
    driver.find_element(By.ID, "user_password").send_keys(PASSWORD)
    driver.find_element(By.ID, "sysverb_login").click()

    # 等主頁載入
    wait.until(lambda d: "nav_to.do" in d.current_url or "home.do" in d.current_url or "service-now" in d.current_url)


def open_asset_list_and_search(driver: webdriver.Chrome, wait: WebDriverWait) -> None:
    driver.get(f"{SNOW_URL}/{TABLE_NAME}")
    switch_to_main_iframe(driver, wait)

    # List 搜尋欄（不同版本可能不同 selector）
    search_candidates = [
        (By.CSS_SELECTOR, "input.list_filter"),
        (By.CSS_SELECTOR, "input[placeholder*='Search']"),
        (By.CSS_SELECTOR, "input.form-control.list_header_search"),
    ]

    search_box = None
    for locator in search_candidates:
        found = driver.find_elements(*locator)
        if found:
            search_box = found[0]
            break

    if search_box is None:
        raise RuntimeError("找不到 list 搜尋框，請調整 selector。")

    search_box.clear()
    search_box.send_keys(ASSET_QUERY)
    search_box.send_keys(Keys.ENTER)
    time.sleep(2)


def open_first_record(driver: webdriver.Chrome, wait: WebDriverWait) -> None:
    # 常見第一列 record 連結
    record_link_candidates = [
        (By.CSS_SELECTOR, "table.list2_body tbody tr td a.linked"),
        (By.CSS_SELECTOR, "table.data_list_table tbody tr td a"),
    ]

    link = None
    for locator in record_link_candidates:
        found = driver.find_elements(*locator)
        if found:
            link = found[0]
            break

    if link is None:
        raise RuntimeError("找不到 record 連結，請調整 selector。")

    link.click()
    wait.until(EC.presence_of_element_located((By.ID, "sysverb_update")))


def update_fields_and_save(driver: webdriver.Chrome, wait: WebDriverWait) -> None:
    for field_name, new_value in FIELD_UPDATES.items():
        if field_name not in FIELD_SELECTORS:
            raise RuntimeError(f"FIELD_SELECTORS 缺少欄位: {field_name}")

        locator = FIELD_SELECTORS[field_name]
        element = wait.until(EC.presence_of_element_located(locator))
        element.clear()
        element.send_keys(new_value)

    # Save/Update
    save_candidates = [
        (By.ID, "sysverb_update"),
        (By.CSS_SELECTOR, "button#sysverb_update"),
        (By.CSS_SELECTOR, "button[name='sysverb_update']"),
    ]
    for locator in save_candidates:
        found = driver.find_elements(*locator)
        if found:
            found[0].click()
            return

    raise RuntimeError("找不到 Save/Update 按鈕，請調整 selector。")


def main() -> None:
    options = webdriver.ChromeOptions()
    # options.add_argument("--headless=new")  # 需要背景執行時再開啟

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options,
    )
    wait = WebDriverWait(driver, 20)

    try:
        login(driver, wait)
        open_asset_list_and_search(driver, wait)
        open_first_record(driver, wait)
        update_fields_and_save(driver, wait)
        print("完成：已修改欄位並儲存。")
    finally:
        time.sleep(2)
        driver.quit()


if __name__ == "__main__":
    main()
