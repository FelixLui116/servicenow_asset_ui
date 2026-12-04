from __future__ import annotations

from project_config import private_value

import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


TARGET_URL = private_value('check_edge_hardware_cdp_py_11_cede6fe3', 'https://your-instance.example.invalid')
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CDP_URL = "http://127.0.0.1:9222"
USER_DATA_DIR = str(Path(__file__).parent / ".edge-cdp-profile")


def launch_edge_with_cdp() -> subprocess.Popen:
    Path(USER_DATA_DIR).mkdir(parents=True, exist_ok=True)
    cmd = [
        EDGE_PATH,
        "--remote-debugging-port=9222",
        f"--user-data-dir={USER_DATA_DIR}",
        TARGET_URL,
    ]
    return subprocess.Popen(cmd)


def check_page() -> int:
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(CDP_URL)
        try:
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.pages[0] if context.pages else context.new_page()
            if page.url == "about:blank":
                page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(4000)

            title = page.title()
            url = page.url

            # 成功條件: 在 hardware list 頁，不是登入頁
            ok = ("alm_hardware_list.do" in url) and ("login" not in url.lower())
            print(f"Title: {title}")
            print(f"URL: {url}")
            if ok:
                print("SUCCESS: Target page detected.")
                return 0
            print("FAILED: Target page not reached (likely redirected to login or blocked by permission).")
            return 2
        finally:
            browser.close()


def main() -> int:
    if not Path(EDGE_PATH).exists():
        print(f"FAILED: Edge not found at path: {EDGE_PATH}")
        return 1

    proc = launch_edge_with_cdp()
    try:
        time.sleep(3)
        return check_page()
    except Exception as exc:
        print(f"FAILED: Check execution error: {exc}")
        return 1
    finally:
        # 不強制關閉 Edge，避免中斷使用者登入流程
        _ = proc


if __name__ == "__main__":
    sys.exit(main())
