from project_config import private_value

"""Guarded browser-only append test for the Build Room workbook."""

import re
import time
from urllib.parse import parse_qs, urlsplit


BUILD_ROOM_WEB_URL = (
    private_value('excel_web_update_py_9_03ee4b82', 'https://your-instance.example.invalid')
)
DOCUMENT_ID = private_value('excel_web_update_py_13_0e5b93c0', '00000000-0000-0000-0000-000000000000')


def check_workbook_url(url):
    parts = urlsplit(url)
    source = parse_qs(parts.query).get("sourcedoc", [""])[0].strip("{}").lower()
    if parts.scheme != "https" or parts.hostname != private_value('excel_web_update_py_19_d4a2f4a2', 'your-tenant.sharepoint.com') or source != DOCUMENT_ID:
        raise RuntimeError("Excel web workbook identity could not be confirmed; no data written.")


def append_build_room_web(browser, sheet, values):
    if len(values) != 4 or any("\n" in str(v) or "\r" in str(v) or "\t" in str(v) for v in values):
        raise RuntimeError("Excel web test requires four single-line values.")
    values = [str(v) for v in values]
    if not values[1].strip():
        raise RuntimeError("Serial Number is required.")
    if any(v.startswith(("=", "+", "-", "@")) for v in values):
        raise RuntimeError("Formula-like input is not allowed in the Excel web append test.")
    if not browser.contexts:
        raise RuntimeError("Open and sign in to Edge first.")
    # An isolated tab avoids changing an existing tab's in-progress cell edit.
    page = browser.contexts[0].new_page()
    address = ""
    started = False

    def wait_form():
        until = time.monotonic() + 60
        while time.monotonic() < until:
            check_workbook_url(page.url)
            for frame in page.frames:
                try:
                    if (frame.locator("#formulaBarTextDivId_textElement").is_visible()
                            and frame.get_by_role("tab", name="Worksheet " + sheet, exact=True).count() == 1
                            and frame.locator("#SaveStatusButton").is_visible()):
                        return frame
                except Exception:
                    continue
            page.wait_for_timeout(300)
        raise RuntimeError("Excel web sheet/form did not become ready. Check sign-in, editing mode and sheet name.")

    def saved(frame):
        until = time.monotonic() + 45
        while time.monotonic() < until:
            label = frame.locator("#SaveStatusButton").get_attribute("aria-label") or ""
            if label.splitlines()[0].strip().lower() == "saved":
                return
            page.wait_for_timeout(300)
        raise RuntimeError("Excel web did not confirm Saved; do not rerun blindly.")

    def select_sheet(frame):
        tab = frame.get_by_role("tab", name="Worksheet " + sheet, exact=True)
        tab.click()
        if tab.get_attribute("aria-selected") != "true":
            raise RuntimeError("Excel web target worksheet was not selected.")

    def select_cell(frame, cell):
        box = frame.locator("#FormulaBar-NameBox-input")
        box.click()
        box.fill(cell)
        box.press("Enter")
        until = time.monotonic() + 5
        while time.monotonic() < until:
            if box.input_value().strip().upper() == cell:
                page.wait_for_timeout(250)
                if box.input_value().strip().upper() == cell:
                    return
            page.wait_for_timeout(150)
        raise RuntimeError("Excel web cell selection could not be confirmed: " + cell)

    def read_cell(frame, cell):
        select_cell(frame, cell)
        return frame.locator("#formulaBarTextDivId_textElement").inner_text().strip()

    try:
        page.goto(BUILD_ROOM_WEB_URL, wait_until="domcontentloaded", timeout=60000)
        frame = wait_form()
        page.bring_to_front()
        saved(frame)
        select_sheet(frame)
        if frame.locator("#ModeSwitcher").get_attribute("data-document-mode") != "Edit":
            raise RuntimeError("Excel web is not in Editing mode.")
        select_cell(frame, "A1")
        frame.locator("#m_excelWebRenderer_ewaCtl_gridKeyboardInput").press("Control+End")
        page.wait_for_timeout(500)
        last = frame.locator("#FormulaBar-NameBox-input").input_value().strip()
        match = re.fullmatch(r"[A-Z]+([1-9]\d*)", last)
        if not match:
            raise RuntimeError("Could not determine the last used Excel row.")
        row = int(match[1]) + 1
        for _ in range(50):
            if row > 1048576:
                raise RuntimeError("No available Excel row.")
            cells = [f"{col}{row}" for col in "ABCD"]
            if not any(read_cell(frame, cell) for cell in cells):
                break
            row += 1
        else:
            raise RuntimeError("No empty row found in the Excel web test search window.")
        address = f"{sheet}!A{row}:D{row}"
        # Recheck the complete destination immediately before the first edit.
        if any(read_cell(frame, cell) for cell in cells):
            raise RuntimeError("Destination changed while checking; nothing was written.")
        started = True
        for cell, value in zip(cells, values):
            if read_cell(frame, cell):
                raise RuntimeError("Destination is no longer empty: " + cell)
            editor = frame.locator("#formulaBarTextDivId_textElement")
            editor.click()
            if not editor.evaluate("e => document.activeElement === e"):
                raise RuntimeError("Excel formula-bar focus was not confirmed.")
            editor.fill(value)
            editor.press("Enter")
            if read_cell(frame, cell) != value:
                raise RuntimeError("Excel cell read-back mismatch: " + cell)
        saved(frame)
        page.reload(wait_until="domcontentloaded", timeout=60000)
        frame = wait_form()
        select_sheet(frame)
        actual = [read_cell(frame, cell) for cell in cells]
        if actual != values:
            raise RuntimeError("Saved workbook read-back does not match the requested row.")
        return "Excel web verified after reload: " + address
    except Exception as exc:
        if started:
            raise RuntimeError(f"Excel web result uncertain at {address}; partial data may exist. Do not rerun before checking. {exc}") from exc
        raise
