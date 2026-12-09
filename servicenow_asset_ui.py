from __future__ import annotations

from project_config import private_value

import tkinter as tk
from tkinter import ttk, messagebox
from urllib.parse import quote, urlsplit, urlunsplit, parse_qsl, urlencode
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import time
import urllib.request
import tempfile
import re
import json
import sys
import base64
import html
import ctypes
import os
import threading
import calendar
import queue
from functools import wraps
import zipfile
import xml.etree.ElementTree as ET

from playwright.sync_api import Error as PlaywrightError, sync_playwright


REFRESH_EMAIL_ADVICE = private_value('servicenow_asset_ui_py_29_d72b0351', 'Please ensure that when you log in to the laptop for the first time, the device is connected to the wired PEPSICO network.\n\n[Configure local site]\n\nBefore returning your old device, please make sure you have transferred or backed up any important information you need.\n\nPlease check that OneDrive is working and syncing correctly on your old device. OneDrive backs up your Desktop, Documents and Pictures folders. If your files have not been synced to OneDrive, they will not automatically appear on your new device.\n\nPlease also note that OneDrive does not back up your Downloads folder. If you have any important files in Downloads, please move them to your Documents or Desktop folder so they are backed up before returning your old device.\n\nYour Microsoft Edge favourites will normally transfer to your new device.\nIf you use Google Chrome, your favourites/bookmarks will only transfer if you are signed in to Chrome and synchronisation is enabled. If you are not signed in, please manually save any important favourites/bookmarks, for example by saving them to a Word document, before returning your old device.\n\nPlease make sure you have checked the above before handing back your old device, as once the device has been returned, you may not be able to access any information that was not backed up or transferred.\n\nRegards\nUser\nPepsiCo UK - IT\nCustomer Support Technician\n[Configure local site]\nuser@example.invalid\n{image}')

EMAIL_LOGO_PATH = Path(__file__).with_name("assets") / "pepsico-email-logo.png"

STRIKE_REASONS = """Why your old device needs to be returned:
- Corporate data remains on the device and needs to be destroyed in line with Information Security standards
- Asset management records cannot be updated until the asset is returned, negatively impacting KPIs
- Missing devices create audit issues
- Additional active devices increase support and licensing costs"""
STRIKE_WARNING = """If the device has not been returned once the deadline has passed, this matter will be escalated to your line manager and the device may be remotely wiped and removed from the corporate network.

If you experience any issues with this process, please reply to this email."""
STRIKE_TEMPLATES = {
    "Strike 1": private_value('servicenow_asset_ui_py_63_f7d76182', 'Hi,\n\nThank you for confirming that you have received your new laptop.\n\nTo give you sufficient time to verify all required data and applications are on your new device, you may retain your previous device for **up to 30 days**.\n\n**Return Deadline:** [Date]\n\n**Ticket number: [Ticket number]**\n\n**Serial Number: [old SN]**\n\nReceive: IT-Department, User/User\n\n[Configure local site]\n\n') + STRIKE_REASONS + "\n\n" + STRIKE_WARNING,
    "Strike 2": private_value('servicenow_asset_ui_py_80_07e80872', 'Hi,\n\nThis is a kind reminder that your previous corporate device should be returned to us by [Date].\n\n**Ticket number: [Ticket number]**\n\n**Serial Number: [old SN]**\n\nReceive: IT-Department, User/User\n\n[Configure local site]\n\n') + STRIKE_REASONS + "\n\n" + STRIKE_WARNING,
    "Strike 3": private_value('servicenow_asset_ui_py_93_4b55883a', 'Hi,\n\nAs flagged in previous communications, our records indicate that your previous corporate device has not been returned by the deadline of [Date].\n\n**Ticket number: [Ticket number]**\n\n**Serial Number: [old SN]**\n\nReceive: IT-Department, User/User\n\n[Configure local site]\n\n') + STRIKE_REASONS + """

[Line Manager], please support in the return of the corporate device. If this is not received within the next 14 days, further steps to wipe and disable the machine will be taken.

If there is a business reason preventing return, please respond immediately.""",
}

STRIKE_SUBJECTS = {
    "Strike 1": "Action Required: Return Your Previous Corporate Device Within 30 Days",
    "Strike 2": "Action Required: Return Your Previous Corporate Device Within 30 Days",
    "Strike 3": "DEADLINE MISSED: Action Required: Return Your Previous Corporate Device Within 30 Days",
}


def strike_email_body(kind: str, deadline: str, old_serial: str = "", ticket_number: str = "", manager_name: str = "") -> str:
    signature = REFRESH_EMAIL_ADVICE.split("\n\nRegards\n", 1)[1]
    content = STRIKE_TEMPLATES[kind].replace("[Date]", deadline)
    content = content.replace("[Ticket number]", ticket_number.strip() or "[Ticket number]")
    content = content.replace("[old SN]", old_serial.strip() or "[old SN]")
    if kind == "Strike 3" and manager_name.strip():
        content = content.replace("[Line Manager]", manager_name.strip())
    return content + "\n\nRegards\n" + signature


OFFBOARDING_SUBJECT = "ACTION REQUIRED: IT Equipment - Offboarding Process"


def offboarding_email_body(leaver_name: str, leave_date: str, equipment: list[str], line_manager: str) -> str:
    items = "\n".join(f"• {item.strip()}" for item in equipment if item.strip()) or "• [Equipment]"
    return (
        f"Hi {leaver_name}\n"
        f"As a result of the HR offboarding process, we have been notified that you will be leaving PepsiCo on {leave_date}.\n"
        "Our records show you still have:\n\n"
        f"{items}\n\n"
        "**Action Required**\n\n"
        "• Please ensure that you return any PepsiCo owned IT equipment on or before your final day\n"
        "• This includes any laptops, mobile phones, tablets, and peripheral IT equipment such as laptop chargers\n\n"
        "**How to Return Equipment**\n\n"
        "• Equipment can be passed back to the IT team based in One Station Hill, Reading or Beaumont Park, Leicester either in person or via courier/shipping\n"
        "• If using a courier, please address any packages to the Field Service Engineers based at either of these sites\n"
        "• Alternatively, you can pass this equipment to your Line Manager to arrange a return if mutually agreed between you\n\n"
        "**Corporate Mobile Phone**\n\n"
        "• If you are returning a corporate mobile phone, please ensure you complete the below actions:\n\n"
        "1. [Sign out](https://support.apple.com/en-us/104958) of your iCloud Account\n"
        "2. [Reset your device](https://support.apple.com/en-us/108931) back to factory settings\n\n"
        "**What Happens if Equipment is not Returned**\n"
        f"If we have not received the IT equipment within 30 days of the leave date, it will be assigned to {line_manager} within the Asset Management Database. "
        "This ensures that the equipment is assigned to an active user until it is returned. "
        "If the equipment is being used by another employee, please reply to this email with the new user details so that our records can be updated appropriately.\n"
        "If you have any questions or queries regarding this information, please reply to this email.\n"
        "Many thanks,\n"
        "Field Service Engineers"
    )


def new_start_email_body(first_name: str, full_name: str, site: str, shipping: bool = False, manager_first_name: str = "{Requestor manager first name}") -> str:
    signature = REFRESH_EMAIL_ADVICE.split("\n\nRegards\n", 1)[1]
    if shipping:
        return (
            f"Hi {manager_first_name},\n\n"
            f"The laptop has been dispatched via UPS and is expected to arrive at the {site} site post area within the next few days.\n\n"
            "Please ensure that when you log in to the laptop for the first time, the device is connected to the wired PEPSICO network.\n\n"
            "Regards\n" + signature
        )
    return (
        f'Hi {manager_first_name},\n\nI have a device ready for "{full_name}" '
        f'Please collect it from the {site} site, reception will be able to hand it over to you.\n\n'
        f'Kindly ensure that when {first_name} logs in to the device for the first time, '
        'they are connected to the PEPSICO network.\n\nRegards\n' + signature
    )


def refresh_email_body(kind: str, first_name: str, site: str) -> str:
    introduction = (
        "Your new device is ready for collection. Please collect it from the BP site. "
        "If I'm not around, my colleagues or reception will be able to hand it over to you."
        if kind == "collection" else
        f"The laptop has been dispatched via UPS and is expected to arrive at the {site} site post area within the next few days."
    )
    advice = REFRESH_EMAIL_ADVICE
    if kind == "collection":
        advice = advice.replace("Please ensure", "Kindly ensure", 1).rstrip(",")
    return f"Hi {first_name},\n\n{introduction}\n\n{advice}"


def open_outlook_draft(recipient: str, subject: str, body: str, send: bool = False, cc: str = "", *, high_importance: bool = False):
    include_logo = "{image}" in body
    if include_logo and not EMAIL_LOGO_PATH.is_file():
        raise RuntimeError("PepsiCo email logo is missing from assets.")
    formatted = html.escape(body).replace(private_value('servicenow_asset_ui_py_163_939d46f9', 'User'), private_value('servicenow_asset_ui_py_163_8f9d1474', '<strong>User</strong>'))
    formatted = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", formatted)
    # Markdown-style links: [text](https://...) -> clickable link (https only).
    formatted = re.sub(r"\[([^\[\]\n]+)\]\((https://[^\s()<>\"]+)\)", r'<a href="\2">\1</a>', formatted)
    formatted = formatted.replace("{image}", '<img src="cid:pepsico-helper-logo" width="227" height="69" alt="PepsiCo">')
    formatted = '<html><body style="font-family:Calibri,Arial,sans-serif;font-size:11pt">' + formatted.replace("\n", "<br>") + '</body></html>'
    payload = base64.b64encode(json.dumps({"to": recipient, "cc": cc.strip(), "subject": subject, "html": formatted, "logo": str(EMAIL_LOGO_PATH) if include_logo else ""}).encode("utf-8")).decode("ascii")
    script = f"""\n$ErrorActionPreference = 'Stop'\n$data = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{payload}{private_value('servicenow_asset_ui_py_168_ef68ca1b', "')) | ConvertFrom-Json\n$outlook = New-Object -ComObject Outlook.Application\n$session = $outlook.Session\n$defaultStore = $session.DefaultStore\n$sendAccount = $null\nforeach ($account in $session.Accounts) {\n    if ($null -ne $account.DeliveryStore -and $account.DeliveryStore.StoreID -eq $defaultStore.StoreID) {\n        $sendAccount = $account\n        break\n    }\n}\nif ($null -eq $sendAccount -and $session.Accounts.Count -eq 1) {\n    $sendAccount = $session.Accounts.Item(1)\n}\nif ($null -eq $sendAccount) {\n    throw 'Cannot identify the sending account for the default mailbox. Email was not sent.'\n}\n$sentFolder = $sendAccount.DeliveryStore.GetDefaultFolder(5)\n$mail = $outlook.CreateItem(0)\n$mail.SendUsingAccount = $sendAccount\n$mail.SaveSentMessageFolder = $sentFolder\n$mail.DeleteAfterSubmit = $false\n$mail.To = $data.to\n$mail.CC = $data.cc\n$mail.BCC = 'user@example.invalid'\n$mail.Subject = $data.subject\n")}{('$mail.Importance = 2' if high_importance else '')}\n$mail.BodyFormat = 2\nif ($data.logo) {{\n    $attachment = $mail.Attachments.Add($data.logo)\n    $attachment.PropertyAccessor.SetProperty('http://schemas.microsoft.com/mapi/proptag/0x3712001F', 'pepsico-helper-logo')\n    $attachment.PropertyAccessor.SetProperty('http://schemas.microsoft.com/mapi/proptag/0x370E001F', 'image/png')\n    $attachment.PropertyAccessor.SetProperty('http://schemas.microsoft.com/mapi/proptag/0x7FFE000B', $true)\n}}\n$mail.HTMLBody = $data.html\n$sendId = [guid]::NewGuid().ToString()\n$marker = $mail.UserProperties.Add('HelperSendId', 1)\n$marker.Value = $sendId\n$mail.Save()\nif ({('$true' if send else '$false')} -and !$mail.Recipients.ResolveAll()) {{\n    throw 'Outlook could not resolve To/CC recipients. Email was not sent.'\n}}\n{('$mail.Send()' if send else '$mail.Display($false)')}\nWrite-Output ('Sending account: ' + $sendAccount.SmtpAddress + '; Sent copy folder: ' + $sentFolder.FolderPath)\nif ({('$true' if send else '$false')}) {{\n    $confirmed = $false\n    $until = (Get-Date).AddSeconds(15)\n    do {{\n        $items = $sentFolder.Items\n        $items.Sort('[CreationTime]', $true)\n        for ($i = 1; $i -le [Math]::Min(50, $items.Count); $i++) {{\n            $candidate = $items.Item($i)\n            $property = $candidate.UserProperties.Find('HelperSendId')\n            if ($null -ne $property -and $property.Value -eq $sendId -and $candidate.Sent) {{\n                $confirmed = $true\n                Write-Output ('Sent Items confirmed: ' + $candidate.Subject + '; recipient: ' + $candidate.To)\n                break\n            }}\n        }}\n        if (!$confirmed) {{ Start-Sleep -Milliseconds 750 }}\n    }} while (!$confirmed -and (Get-Date) -lt $until)\n    if (!$confirmed) {{\n        Write-Output 'Submitted to Outlook, but Sent Items copy is not yet confirmed. Do not resend automatically.'\n    }}\n}}\n"""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-EncodedCommand", encoded],
        capture_output=True, text=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError("Outlook email action failed. Classic Outlook is required. " + result.stderr.strip())
    return result.stdout.strip()


def send_new_start_delivery_test_email():
    open_outlook_draft(
        private_value('servicenow_asset_ui_py_249_e8be23e3', 'user@example.invalid'),
        private_value('servicenow_asset_ui_py_250_c414354b', 'SCTASK00000 - New Machine Standard request [User]'),
        new_start_email_body(private_value('servicenow_asset_ui_py_251_92bd8a60', 'User'), private_value('servicenow_asset_ui_py_251_5433f88e', 'User'), "Coventry", shipping=True, manager_first_name=private_value('servicenow_asset_ui_py_251_92bd8a60', 'User')),
        send=True,
        cc=private_value('servicenow_asset_ui_py_253_5433f88e', 'User'),
    )


def send_test_email():
    open_outlook_draft(
        private_value('servicenow_asset_ui_py_259_e8be23e3', 'user@example.invalid'),
        STRIKE_SUBJECTS["Strike 1"],
        strike_email_body("Strike 1", "12/11/2026"),
        send=True,
        high_importance=True,
    )


_BROWSER_LOCK = threading.RLock()
_EXCEL_LOCK = threading.RLock()


def serialized(lock):
    def decorate(fn):
        @wraps(fn)
        def run(*args, **kwargs):
            with lock:
                return fn(*args, **kwargs)
        return run
    return decorate


class ExecutionProgress:
    """Display-only state; never executes or retries workflow operations."""
    def __init__(self, title, steps, publish):
        self.title = title
        self.states = dict.fromkeys(steps, "pending")
        self.message = ""
        self.publish = publish
        self.emit()

    def emit(self):
        self.publish(self.title, dict(self.states), self.message)

    def step(self, name, state="running"):
        if name in self.states:
            self.states[name] = state
            self.emit()

    def fail(self, error):
        for name, state in self.states.items():
            if state == "running":
                self.states[name] = "failed"
        completed = ", ".join(name for name, state in self.states.items() if state == "done") or "None"
        self.message = f"Failed: {error}\nCompleted: {completed}. Do not rerun completed updates or emails."
        self.emit()

    def finish(self):
        for name, state in self.states.items():
            if state == "pending":
                self.states[name] = "skipped"
        self.message = "Workflow finished. Email submission is not proof of recipient delivery."
        self.emit()


class BackgroundVariable:
    """Keep each action's input snapshot while posting UI writes to the main thread."""
    def __init__(self, app, variable):
        self.app = app
        self.variable = variable

    def get(self):
        values = getattr(self.app._action_context, "values", None)
        if values is not None:
            return values[str(self.variable)]
        return self.variable.get()

    def set(self, value):
        values = getattr(self.app._action_context, "values", None)
        if values is not None:
            values[str(self.variable)] = value
            self.app._ui_queue.put(lambda: self.variable.set(value))
        else:
            self.variable.set(value)

    def __str__(self):
        return str(self.variable)


DEFAULT_INSTANCE = private_value('servicenow_asset_ui_py_338_3742ac1f', 'https://your-instance.example.invalid')
CDP_ENDPOINT = "http://127.0.0.1:9222"
APP_VERSION = "version 1"
HARDWARE_HOME_URL = (
    private_value('servicenow_asset_ui_py_342_cede6fe3', 'https://your-instance.example.invalid')
)
DEFAULT_LOCATION_TEXT = private_value('servicenow_asset_ui_py_344_f7578ba9', '[Configure local site]')
CURRENT_HARDWARE_LOCATION = DEFAULT_LOCATION_TEXT
COMMON_AUTO_LOCATIONS = set(private_value('servicenow_asset_ui_py_COMMON_AUTO_LOCATIONS', []))
DEPLOYMENT_LOCALE_RULES = private_value('servicenow_asset_ui_py_DEPLOYMENT_LOCALE_RULES', [])
EDGE_EXE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
APP_BASE_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CDP_PROFILE_DIR = str(APP_BASE_DIR / ".edge-cdp-profile")
EXCEL_TARGET_SHEETS = private_value('servicenow_asset_ui_py_EXCEL_TARGET_SHEETS', {})
BUILD_ROOM_STOCK_URL = (
    private_value('servicenow_asset_ui_py_408_228197b6', 'https://your-instance.example.invalid')
)
WALKUP_EXCEL_URL = (
    private_value('servicenow_asset_ui_py_412_310e16b2', 'https://your-instance.example.invalid')
)
INC_CREATE_URL = (
    private_value('servicenow_asset_ui_py_417_9a1f9364', 'https://your-instance.example.invalid')
)
MAILMERGE_DEVICE_EMAIL_PATH = private_value('servicenow_asset_ui_py_420_bfcd0dbe', 'C:\\Users\\YOUR_USER\\Downloads\\MailMerge_Device_Email.xlsx')
REQUESTED_FOR_VIEW_TEST_URL = (
    private_value('servicenow_asset_ui_py_422_eb1acf2b', 'https://your-instance.example.invalid')
)
CURRENT_HARDWARE_HOME_URL = HARDWARE_HOME_URL
CURRENT_BUILD_ROOM_STOCK_URL = BUILD_ROOM_STOCK_URL
CURRENT_WALKUP_EXCEL_URL = WALKUP_EXCEL_URL
CURRENT_WALKUP_EXCEL_SHEET = private_value('servicenow_asset_ui_py_433_f6b6aad7', 'User')
CURRENT_INC_CREATE_URL = INC_CREATE_URL
CURRENT_INSTANCE_URL = DEFAULT_INSTANCE
CURRENT_MY_TASK_LIST_URL = ""
DEFAULT_COMMENT_TEXT = "- Laptop returned to Leicester BP -"
CURRENT_COMMENT_TEXT = DEFAULT_COMMENT_TEXT
DEFAULT_NEW_STARTER_COMMENT_TEXT = "Assign Laptop:"
CURRENT_NEW_STARTER_COMMENT_TEXT = DEFAULT_NEW_STARTER_COMMENT_TEXT
DEFAULT_NEW_STARTER_REFRESH_CHECK_TEXT = "Year Refresh"
CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT = DEFAULT_NEW_STARTER_REFRESH_CHECK_TEXT
DEFAULT_RETURN_EXCEL_NOTE = "Returned:"
CURRENT_RETURN_EXCEL_NOTE = DEFAULT_RETURN_EXCEL_NOTE
DEFAULT_NEW_KIT_ISSUED_BY = "MHL"
CURRENT_NEW_KIT_ISSUED_BY = DEFAULT_NEW_KIT_ISSUED_BY
DEFAULT_OPTION_CLEAR_RETURN_ASSIGNED_TO = True
CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO = DEFAULT_OPTION_CLEAR_RETURN_ASSIGNED_TO
DEFAULT_OPTION_UPDATE_RETURN_COMMENTS = True
CURRENT_OPTION_UPDATE_RETURN_COMMENTS = DEFAULT_OPTION_UPDATE_RETURN_COMMENTS
DEFAULT_OPTION_UPDATE_RETURN_LOCATION = True
CURRENT_OPTION_UPDATE_RETURN_LOCATION = DEFAULT_OPTION_UPDATE_RETURN_LOCATION
DEFAULT_OPTION_UPDATE_RETURN_STATE = True
CURRENT_OPTION_UPDATE_RETURN_STATE = DEFAULT_OPTION_UPDATE_RETURN_STATE
DEFAULT_OPTION_UPDATE_RETURN_SUBSTATE = True
CURRENT_OPTION_UPDATE_RETURN_SUBSTATE = DEFAULT_OPTION_UPDATE_RETURN_SUBSTATE
DEFAULT_OPTION_AUTO_RETURN_UPDATE_EXCEL = True
CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL = DEFAULT_OPTION_AUTO_RETURN_UPDATE_EXCEL
DEFAULT_OPTION_NEW_STARTER_WRITE_WORK_NOTES = True
CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES = DEFAULT_OPTION_NEW_STARTER_WRITE_WORK_NOTES
DEFAULT_OPTION_NEW_STARTER_UPDATE_TICKET = True
CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET = DEFAULT_OPTION_NEW_STARTER_UPDATE_TICKET
DEFAULT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL = True
CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL = DEFAULT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL
DEFAULT_OPTION_NEW_STARTER_SET_STATE_IN_USE = True
CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE = DEFAULT_OPTION_NEW_STARTER_SET_STATE_IN_USE
DEFAULT_OPTION_NEW_STARTER_SET_ASSIGNED_TO = True
CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO = DEFAULT_OPTION_NEW_STARTER_SET_ASSIGNED_TO
DEFAULT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE = True
CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE = DEFAULT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE
DEFAULT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS = True
CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS = DEFAULT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS
SETTINGS_FILE = APP_BASE_DIR / "servicenow_asset_ui.settings.json"


def normalize_location_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).upper()


COMMON_AUTO_LOCATIONS_NORMALIZED = {normalize_location_text(item) for item in COMMON_AUTO_LOCATIONS}


def is_common_auto_location(value: str) -> bool:
    return normalize_location_text(value) in COMMON_AUTO_LOCATIONS_NORMALIZED


def normalize_match_text(value: str) -> str:
    return f" {re.sub(r'\\s+', ' ', (value or '').strip()).upper()} "


def resolve_deployment_locale(requester_location: str, requester_job_function: str) -> tuple[str, str]:
    location_text = normalize_match_text(requester_location)
    job_text = normalize_match_text(requester_job_function)
    job_parts = [
        normalize_match_text(part)
        for part in re.split(r"/+", requester_job_function or "")
        if (part or "").strip()
    ]

    for keys, deployment_locale in DEPLOYMENT_LOCALE_RULES:
        for raw_key in keys:
            key = normalize_match_text(raw_key)
            for job_part in job_parts:
                if key.strip() and key == job_part:
                    return deployment_locale, f"Job Function part matched: {raw_key}"
            if key.strip() and key in job_text:
                return deployment_locale, f"Job Function matched: {raw_key}"

    for keys, deployment_locale in DEPLOYMENT_LOCALE_RULES:
        for raw_key in keys:
            key = normalize_match_text(raw_key)
            if key.strip() and key in location_text:
                return deployment_locale, f"Requester Location matched: {raw_key}"

    return "", "No Deployment Locale match from Requester Location or Job Function"


def load_runtime_settings():
    global CURRENT_HARDWARE_LOCATION
    global CURRENT_BUILD_ROOM_STOCK_URL, CURRENT_WALKUP_EXCEL_URL, CURRENT_WALKUP_EXCEL_SHEET
    global CURRENT_INC_CREATE_URL
    global CURRENT_HARDWARE_HOME_URL, CURRENT_INSTANCE_URL
    global CURRENT_MY_TASK_LIST_URL, CURRENT_COMMENT_TEXT, CURRENT_NEW_STARTER_COMMENT_TEXT
    global CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT
    global CURRENT_RETURN_EXCEL_NOTE, CURRENT_NEW_KIT_ISSUED_BY
    global CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO
    global CURRENT_OPTION_UPDATE_RETURN_COMMENTS, CURRENT_OPTION_UPDATE_RETURN_LOCATION
    global CURRENT_OPTION_UPDATE_RETURN_STATE, CURRENT_OPTION_UPDATE_RETURN_SUBSTATE
    global CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL
    global CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES, CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET
    global CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL, CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE
    global CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO, CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE
    global CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS
    if not SETTINGS_FILE.exists():
        return
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return

    excel_link = (data.get("excel_path_or_link") or "").strip()
    hardware_location = (data.get("hardware_location") or "").strip()
    if hardware_location:
        CURRENT_HARDWARE_LOCATION = hardware_location
    sheet_mapping = data.get("excel_target_sheets", {})
    if isinstance(sheet_mapping, dict):
        for choice in EXCEL_TARGET_SHEETS:
            name = sheet_mapping.get(choice)
            if isinstance(name, str) and name.strip():
                EXCEL_TARGET_SHEETS[choice] = name.strip()
    walkup_excel_link = (data.get("walkup_excel_link") or "").strip()
    walkup_excel_sheet = (data.get("walkup_excel_sheet") or "").strip()
    inc_create_link = (data.get("inc_create_link") or "").strip()
    instance_url = (data.get("instance_url") or "").strip()
    snow_link = (data.get("servicenow_link") or "").strip()
    my_task_link = (data.get("sn_my_task_list_link") or "").strip()
    comment_text = (data.get("servicenow_comment_text") or "").strip()
    new_starter_comment_text = (data.get("sn_new_starter_comment_text") or "").strip()
    new_starter_refresh_check_text = (data.get("sn_new_starter_refresh_check_text") or "").strip()
    return_excel_note = (data.get("return_excel_note") or "").strip()
    new_kit_issued_by = (data.get("issued_by_new_kit") or "").strip()
    option_clear_return_assigned_to = data.get("option_clear_return_assigned_to")
    option_update_return_comments = data.get("option_update_return_comments")
    option_update_return_location = data.get("option_update_return_location")
    option_update_return_state = data.get("option_update_return_state")
    option_update_return_substate = data.get("option_update_return_substate")
    option_auto_return_update_excel = data.get("option_auto_return_update_excel")
    option_new_starter_write_work_notes = data.get("option_new_starter_write_work_notes")
    option_new_starter_update_ticket = data.get("option_new_starter_update_ticket")
    option_new_starter_update_new_kit_excel = data.get("option_new_starter_update_new_kit_excel")
    option_new_starter_set_state_in_use = data.get("option_new_starter_set_state_in_use")
    option_new_starter_set_assigned_to = data.get("option_new_starter_set_assigned_to")
    option_new_starter_set_deployment_locale = data.get("option_new_starter_set_deployment_locale")
    option_new_starter_write_asset_comments = data.get("option_new_starter_write_asset_comments")
    if excel_link:
        CURRENT_BUILD_ROOM_STOCK_URL = excel_link
    if walkup_excel_link:
        CURRENT_WALKUP_EXCEL_URL = walkup_excel_link
    if walkup_excel_sheet:
        CURRENT_WALKUP_EXCEL_SHEET = walkup_excel_sheet
    if inc_create_link:
        CURRENT_INC_CREATE_URL = inc_create_link
    if instance_url:
        CURRENT_INSTANCE_URL = instance_url.rstrip("/")
    if snow_link:
        CURRENT_HARDWARE_HOME_URL = snow_link
    if my_task_link:
        CURRENT_MY_TASK_LIST_URL = my_task_link
    if comment_text:
        CURRENT_COMMENT_TEXT = comment_text
    if new_starter_comment_text:
        CURRENT_NEW_STARTER_COMMENT_TEXT = new_starter_comment_text
    if new_starter_refresh_check_text:
        CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT = new_starter_refresh_check_text
    if return_excel_note:
        CURRENT_RETURN_EXCEL_NOTE = return_excel_note
    if new_kit_issued_by:
        CURRENT_NEW_KIT_ISSUED_BY = new_kit_issued_by
    if option_clear_return_assigned_to is not None:
        CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO = bool(option_clear_return_assigned_to)
    if option_update_return_comments is not None:
        CURRENT_OPTION_UPDATE_RETURN_COMMENTS = bool(option_update_return_comments)
    if option_update_return_location is not None:
        CURRENT_OPTION_UPDATE_RETURN_LOCATION = bool(option_update_return_location)
    if option_update_return_state is not None:
        CURRENT_OPTION_UPDATE_RETURN_STATE = bool(option_update_return_state)
    if option_update_return_substate is not None:
        CURRENT_OPTION_UPDATE_RETURN_SUBSTATE = bool(option_update_return_substate)
    if option_auto_return_update_excel is not None:
        CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL = bool(option_auto_return_update_excel)
    if option_new_starter_write_work_notes is not None:
        CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES = bool(option_new_starter_write_work_notes)
    if option_new_starter_update_ticket is not None:
        CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET = bool(option_new_starter_update_ticket)
    if option_new_starter_update_new_kit_excel is not None:
        CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL = bool(option_new_starter_update_new_kit_excel)
    if option_new_starter_set_state_in_use is not None:
        CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE = bool(option_new_starter_set_state_in_use)
    if option_new_starter_set_assigned_to is not None:
        CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO = bool(option_new_starter_set_assigned_to)
    if option_new_starter_set_deployment_locale is not None:
        CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE = bool(option_new_starter_set_deployment_locale)
    if option_new_starter_write_asset_comments is not None:
        CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS = bool(option_new_starter_write_asset_comments)


def save_runtime_settings(
    excel_link: str,
    walkup_excel_link: str,
    walkup_excel_sheet: str,
    inc_create_link: str,
    instance_url: str,
    snow_link: str,
    my_task_link: str,
    comment_text: str,
    new_starter_comment_text: str,
    new_starter_refresh_check_text: str,
    return_excel_note: str,
    new_kit_issued_by: str,
    option_clear_return_assigned_to: bool,
    option_update_return_comments: bool,
    option_update_return_location: bool,
    option_update_return_state: bool,
    option_update_return_substate: bool,
    option_auto_return_update_excel: bool,
    option_new_starter_write_work_notes: bool,
    option_new_starter_update_ticket: bool,
    option_new_starter_update_new_kit_excel: bool,
    option_new_starter_set_state_in_use: bool,
    option_new_starter_set_assigned_to: bool,
    option_new_starter_set_deployment_locale: bool,
    option_new_starter_write_asset_comments: bool,
    hardware_location: str | None = None,
):
    payload = {
        "hardware_location": (hardware_location or CURRENT_HARDWARE_LOCATION).strip(),
        "excel_target_sheets": dict(EXCEL_TARGET_SHEETS),
        "excel_path_or_link": (excel_link or "").strip(),
        "walkup_excel_link": (walkup_excel_link or "").strip(),
        "walkup_excel_sheet": (walkup_excel_sheet or "").strip(),
        "inc_create_link": (inc_create_link or "").strip(),
        "instance_url": (instance_url or "").strip().rstrip("/"),
        "servicenow_link": (snow_link or "").strip(),
        "sn_my_task_list_link": (my_task_link or "").strip(),
        "servicenow_comment_text": (comment_text or "").strip(),
        "sn_new_starter_comment_text": (new_starter_comment_text or "").strip(),
        "sn_new_starter_refresh_check_text": (
            (new_starter_refresh_check_text or "").strip() or DEFAULT_NEW_STARTER_REFRESH_CHECK_TEXT
        ),
        "return_excel_note": ((return_excel_note or "").strip() or DEFAULT_RETURN_EXCEL_NOTE),
        "issued_by_new_kit": ((new_kit_issued_by or "").strip() or DEFAULT_NEW_KIT_ISSUED_BY),
        "option_clear_return_assigned_to": bool(option_clear_return_assigned_to),
        "option_update_return_comments": bool(option_update_return_comments),
        "option_update_return_location": bool(option_update_return_location),
        "option_update_return_state": bool(option_update_return_state),
        "option_update_return_substate": bool(option_update_return_substate),
        "option_auto_return_update_excel": bool(option_auto_return_update_excel),
        "option_new_starter_write_work_notes": bool(option_new_starter_write_work_notes),
        "option_new_starter_update_ticket": bool(option_new_starter_update_ticket),
        "option_new_starter_update_new_kit_excel": bool(option_new_starter_update_new_kit_excel),
        "option_new_starter_set_state_in_use": bool(option_new_starter_set_state_in_use),
        "option_new_starter_set_assigned_to": bool(option_new_starter_set_assigned_to),
        "option_new_starter_set_deployment_locale": bool(option_new_starter_set_deployment_locale),
        "option_new_starter_write_asset_comments": bool(option_new_starter_write_asset_comments),
    }
    SETTINGS_FILE.write_text(
        json.dumps(payload, ensure_ascii=True, indent=2),
        encoding="utf-8",
    )


def normalize_sharepoint_excel_url(url: str) -> str:
    text = (url or "").strip()
    if not text:
        return text
    if "/:x:/r/" in text:
        text = text.replace("/:x:/r/", "/")
    if "?" in text:
        text = text.split("?", 1)[0]
    return text


def _open_excel_workbook_desktop(excel_url: str, workbook_name: str) -> str:
    target_url = normalize_sharepoint_excel_url(excel_url).strip()
    if not target_url:
        raise RuntimeError(f"{workbook_name} link is empty.")
    ps_target_url = target_url.replace("'", "''")
    ps_workbook_name = workbook_name.replace("'", "''")
    script = f"""
$ErrorActionPreference = 'Stop'
$url = '{ps_target_url}'
$workbookName = '{ps_workbook_name}'
$excel = $null
try {{
    $excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application')
}} catch {{
    $excel = New-Object -ComObject Excel.Application
}}
$excel.Visible = $true
$excel.DisplayAlerts = $false
$excel.UserControl = $true

foreach ($book in @($excel.Workbooks)) {{
    try {{
        if ($book.Name -eq $workbookName -or $book.FullName -eq $url) {{
            $book.Activate()
            if ($book.Windows.Count -gt 0) {{
                $book.Windows.Item(1).Activate()
            }}
            Write-Output ("Opened in desktop Excel: " + $book.Name)
            exit 0
        }}
    }} catch {{}}
}}

$candidates = New-Object System.Collections.Generic.List[string]
$candidates.Add($url)
if ($url -match '^https?://') {{
    $noQuery = ($url -split '\\?')[0]
    if ($noQuery -and $noQuery -ne $url) {{
        $candidates.Add($noQuery)
    }}
}}

$wb = $null
$lastError = $null
foreach ($candidate in $candidates) {{
    try {{
        $wb = $excel.Workbooks.Open($candidate)
        break
    }} catch {{
        $lastError = $_.Exception.Message
    }}
}}
if ($null -eq $wb) {{
    throw ("Unable to open workbook in desktop Excel. " + $lastError)
}}
$wb.Activate()
if ($wb.Windows.Count -gt 0) {{
    $wb.Windows.Item(1).Activate()
}}
Write-Output ("Opened in desktop Excel: " + $wb.Name)
"""
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as f:
        f.write(script)
        ps1_path = f.name
    try:
        completed = subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
            check=True,
            capture_output=True,
            text=True,
            timeout=90,
        )
        return (completed.stdout or "").strip() or f"Opened in desktop Excel: {workbook_name}"
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc)).strip()
        raise RuntimeError(f"Open Excel failed for '{workbook_name}'. Detail: {detail}") from exc
    finally:
        try:
            Path(ps1_path).unlink(missing_ok=True)
        except Exception:
            pass


def list_url(instance: str, asset_tag: str) -> str:
    q = quote(f"asset_tagSTARTSWITH{asset_tag}", safe="")
    return (
        f"{instance}/alm_hardware_list.do"
        f"?sysparm_query={q}&sysparm_first_row=1&sysparm_view="
        f"&sysparm_choice_query_raw=&sysparm_list_header_search=true"
    )


def list_url_by_user_or_tag(instance: str, username: str, asset_tag: str) -> str:
    username = username.strip()
    asset_tag = asset_tag.strip()

    parts = []
    if username:
        parts.append(f"assigned_to.nameSTARTSWITH{username}")
    if asset_tag:
        parts.append(f"asset_tagSTARTSWITH{asset_tag}")

    if not parts:
        raise RuntimeError("Please enter Assigned To (username) or Asset Tag.")

    query = "^OR".join(parts)
    q = quote(query, safe="")
    return f"{instance}/alm_hardware_list.do?sysparm_query={q}&sysparm_first_row=1&sysparm_view=&sysparm_choice_query_raw=&sysparm_list_header_search=true"


@serialized(_BROWSER_LOCK)
def with_browser(fn):
    with sync_playwright() as p:
        last_connect_err = None
        for _ in range(2):
            try:
                browser = p.chromium.connect_over_cdp(CDP_ENDPOINT)
                break
            except Exception as exc:
                last_connect_err = exc
                start_edge_cdp()
                time.sleep(2.2)
        else:
            raise RuntimeError(
                f"Cannot connect CDP at {CDP_ENDPOINT}. Please click 'Start Edge CDP' and retry. ({last_connect_err})"
            )

        try:
            return fn(browser)
        finally:
            browser.close()


def find_edge_exe() -> str:
    for p in EDGE_EXE_CANDIDATES:
        if Path(p).exists():
            return p
    raise RuntimeError("Microsoft Edge executable not found.")


def cdp_alive() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:9222/json/version", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def start_edge_cdp():
    if cdp_alive():
        return
    edge_exe = find_edge_exe()
    Path(CDP_PROFILE_DIR).mkdir(parents=True, exist_ok=True)
    subprocess.Popen(
        [
            edge_exe,
            "--remote-debugging-port=9222",
            f"--user-data-dir={CDP_PROFILE_DIR}",
            CURRENT_HARDWARE_HOME_URL,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(1.5)


def normalize_serial_number(value) -> str:
    return str(value or "").strip().casefold()


@serialized(_EXCEL_LOCK)
def read_build_room_serials() -> set[str]:
    payload = base64.b64encode(json.dumps({
        "target": normalize_sharepoint_excel_url(CURRENT_BUILD_ROOM_STOCK_URL),
        "sheets": list(EXCEL_TARGET_SHEETS.values()),
    }).encode("utf-8")).decode("ascii")
    script = f"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$data = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{payload}')) | ConvertFrom-Json
$excel = $null
$created = $false
$opened = $false
$wb = $null
try {{
    try {{ $excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application') }}
    catch {{ $excel = New-Object -ComObject Excel.Application; $excel.Visible = $false; $excel.DisplayAlerts = $false; $created = $true }}
    $target = [string]$data.target
    if ([string]::IsNullOrWhiteSpace($target)) {{ throw 'Build Room Stock path/link is empty in Settings.' }}
    $fileName = [IO.Path]::GetFileName(([Uri]::UnescapeDataString(($target -split '\\?')[0])))
    $books = @()
    foreach ($book in $excel.Workbooks) {{
        if ($book.FullName -ieq $target -or $book.Name -ieq $fileName) {{ $books += $book }}
    }}
    if ($books.Count -gt 1) {{ throw 'Multiple matching workbooks are open; close duplicate copies.' }}
    if ($books.Count -eq 1) {{ $wb = $books[0] }}
    else {{ $wb = $excel.Workbooks.Open($target, 0, $true); $opened = $true }}
    $serials = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($sheetName in $data.sheets) {{
        $ws = $null
        foreach ($sheet in $wb.Worksheets) {{
            if ($sheet.Name.Trim() -ieq ([string]$sheetName).Trim()) {{ $ws = $sheet; break }}
        }}
        if ($null -eq $ws) {{ throw ('Worksheet not found: ' + $sheetName) }}
        $last = $ws.Cells.Item($ws.Rows.Count, 2).End(-4162).Row
        $values = $ws.Range('B1:B' + $last).Value2
        if ($values -is [Array]) {{
            for ($row = $values.GetLowerBound(0); $row -le $values.GetUpperBound(0); $row++) {{
                $value = ([string]$values.GetValue($row, $values.GetLowerBound(1))).Trim()
                if ($value) {{ [void]$serials.Add($value) }}
            }}
        }} else {{
            $value = ([string]$values).Trim()
            if ($value) {{ [void]$serials.Add($value) }}
        }}
    }}
    ConvertTo-Json -InputObject @{{serials=@($serials)}} -Compress
}} finally {{
    if ($opened -and $null -ne $wb) {{ $wb.Close($false) }}
    if ($created -and $null -ne $excel) {{ $excel.Quit() }}
}}
"""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    result = subprocess.run(["powershell", "-NoProfile", "-OutputFormat", "Text", "-EncodedCommand", encoded],
                            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("Build Room Stock read failed: " + (result.stderr or result.stdout).strip())
    data = json.loads(result.stdout.strip())
    return {normalize_serial_number(value) for value in data["serials"] if normalize_serial_number(value)}


def sanitize_model_for_excel(model_text: str) -> str:
    text = (model_text or "").strip()
    if not text:
        return ""
    text = re.sub(r"lenovo\s+thinkpad", "", text, flags=re.IGNORECASE)
    text = re.sub(r"notebook", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s{2,}", " ", text).strip(" -")
    return text


@serialized(_EXCEL_LOCK)
def _run_excel_testing_update(selected_sheet_name: str, asset_value: str, serial_value: str, note_value: str):
    # Write one record at the bottom of selected formal sheet in columns A:D.
    ps_asset_value = (asset_value or "").replace("'", "''")
    ps_serial_value = (serial_value or "").replace("'", "''")
    ps_note_value = (note_value or "").replace("'", "''")
    ps_sheet_name = (selected_sheet_name or "").replace("'", "''")
    ps_build_room_url = normalize_sharepoint_excel_url(CURRENT_BUILD_ROOM_STOCK_URL).replace("'", "''")
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$excel = $null
$createdExcel = $false
$openedWorkbookHere = $false
try {{
    try {{
        $excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application')
    }} catch {{
        $excel = New-Object -ComObject Excel.Application
        $excel.Visible = $false
        $excel.DisplayAlerts = $false
        $createdExcel = $true
    }}

    function Open-WorkbookWithFallback($excelApp, $primaryUrl, $workbookName) {{
        $candidates = New-Object System.Collections.ArrayList
        foreach ($candidate in @(
            $primaryUrl,
            '{ps_build_room_url}',
            [uri]::UnescapeDataString($primaryUrl),
            [uri]::UnescapeDataString('{ps_build_room_url}')
        )) {{
            $text = ([string]$candidate).Trim()
            if (-not [string]::IsNullOrWhiteSpace($text) -and -not $candidates.Contains($text)) {{
                [void]$candidates.Add($text)
            }}
        }}
        $lastError = $null
        foreach ($candidate in $candidates) {{
            for ($try = 1; $try -le 3; $try++) {{
                try {{
                    return $excelApp.Workbooks.Open($candidate)
                }} catch {{
                    $lastError = $_
                    Start-Sleep -Milliseconds 400
                }}
            }}
        }}
        throw "Unable to open $workbookName. tried=$($candidates -join ' | ') last_error=$lastError"
    }}

    $url = '{CURRENT_BUILD_ROOM_STOCK_URL}'
    $wb = $null
    foreach ($book in $excel.Workbooks) {{
        if ($book.Name -ieq 'Build Room Stock.xlsx') {{
            $wb = $book
            break
        }}
    }}
    if ($null -eq $wb) {{
        $wb = Open-WorkbookWithFallback $excel $url 'Build Room Stock.xlsx'
        $openedWorkbookHere = $true
    }}
    $wanted = '{ps_sheet_name}'
    $aliases = @($wanted)
    if ($wanted -eq 'Shelf (Scrap Desktop)') {{
        $aliases += @('Desktops (scrap)', 'Desktops (Scrap)', 'Desktop (Scrap)', 'Desktop scrap')
    }}
    if ($wanted -eq 'White Cupboard (Scrap Machines)') {{
        $aliases += @('White Cupboard (Scrap Laptops)', 'White Cupboard Scrap Machines', 'White Cupboard Scrap Laptops')
    }}

    $ws = $null
    foreach ($n in $aliases) {{
        try {{
            $ws = $wb.Worksheets.Item($n)
            if ($null -ne $ws) {{ break }}
        }} catch {{}}
    }}
    if ($null -eq $ws) {{
        foreach ($s in $wb.Worksheets) {{
            $nameNorm = ($s.Name -replace '\\s+', '').ToLower()
            foreach ($n in $aliases) {{
                $wantNorm = ($n -replace '\\s+', '').ToLower()
                if ($nameNorm -eq $wantNorm) {{
                    $ws = $s
                    break
                }}
            }}
            if ($null -ne $ws) {{ break }}
        }}
    }}
    if ($null -eq $ws) {{
        $allNames = @()
        foreach ($s in $wb.Worksheets) {{ $allNames += $s.Name }}
        throw "Worksheet not found. wanted=$wanted available=$($allNames -join ', ')"
    }}

    $colIdx = $ws.Range('A1').Column
    $xlUp = -4162
    $last = $ws.Cells($ws.Rows.Count, $colIdx).End($xlUp).Row
    if ([string]::IsNullOrWhiteSpace($ws.Cells.Item(1, $colIdx).Text)) {{
        $target = 1
    }} else {{
        $target = $last + 1
    }}

    $today = Get-Date
    $ws.Cells.Item($target, $colIdx).Value2 = '{ps_asset_value}'
    $ws.Cells.Item($target, $colIdx + 1).Value2 = '{ps_serial_value}'
    $ws.Cells.Item($target, $colIdx + 2).Value2 = [datetime]::new($today.Year, $today.Month, $today.Day)
    $ws.Cells.Item($target, $colIdx + 2).NumberFormat = 'dd/mm/yyyy'
    $ws.Cells.Item($target, $colIdx + 3).Value2 = '{ps_note_value}'

    $wb.Save()
    $result = $ws.Name + '!' + 'A' + $target + ':D' + $target
    if ($openedWorkbookHere) {{
        $wb.Close($true)
    }}
    Write-Output $result
}} finally {{
    if ($createdExcel -and $null -ne $excel) {{
        try {{
            $excel.Quit()
        }} catch {{}}
    }}
}}
"""
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as f:
        f.write(ps_script)
        ps1_path = f.name
    try:
        completed = subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(
            "Excel write failed. Please open 'Build Room Stock.xlsx' in desktop Excel, then click Update Excel again. "
            f"Detail: {detail}"
        ) from exc
    finally:
        try:
            Path(ps1_path).unlink(missing_ok=True)
        except Exception:
            pass


def _run_walkup_excel_update(name: str, descriptions: str):
    ps_name = (name or "").replace("'", "''")
    ps_descriptions = (descriptions or "").replace("'", "''")
    ps_walkup_url = normalize_sharepoint_excel_url(CURRENT_WALKUP_EXCEL_URL).replace("'", "''")
    ps_walkup_sheet = (CURRENT_WALKUP_EXCEL_SHEET or private_value('servicenow_asset_ui_py_1099_f6b6aad7', 'User')).replace("'", "''")
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$excel = $null
$createdExcel = $false
$openedWorkbookHere = $false
try {{
    try {{
        $excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application')
    }} catch {{
        $excel = New-Object -ComObject Excel.Application
        $excel.Visible = $false
        $excel.DisplayAlerts = $false
        $createdExcel = $true
    }}

    $url = '{ps_walkup_url}'
    $wb = $null
    foreach ($book in $excel.Workbooks) {{
        if ($book.Name -ieq 'Walk-Ups at BP.xlsx') {{
            $wb = $book
            break
        }}
    }}
    if ($null -eq $wb) {{
        $wb = $excel.Workbooks.Open($url)
        $openedWorkbookHere = $true
    }}

    $wanted = '{ps_walkup_sheet}'
    $ws = $null
    try {{ $ws = $wb.Worksheets.Item($wanted) }} catch {{}}
    if ($null -eq $ws) {{
        foreach ($s in $wb.Worksheets) {{
            if (($s.Name -replace '\\s+', '').ToLower() -eq (($wanted -replace '\\s+', '').ToLower())) {{
                $ws = $s
                break
            }}
        }}
    }}
    if ($null -eq $ws) {{
        foreach ($s in $wb.Worksheets) {{
            $nameNorm = ($s.Name -replace '\\s+', '').ToLower()
            $wantNorm = ($wanted -replace '\\s+', '').ToLower()
            if ($nameNorm -like ('*' + $wantNorm + '*')) {{
                $ws = $s
                break
            }}
        }}
    }}
    if ($null -eq $ws) {{
        $allNames = @()
        foreach ($s in $wb.Worksheets) {{ $allNames += $s.Name }}
        throw "Worksheet not found. wanted=$wanted available=$($allNames -join ', ')"
    }}

    $ws.Cells.Item(1, 1).Value2 = 'Date'
    $ws.Cells.Item(1, 2).Value2 = 'Name'
    $ws.Cells.Item(1, 3).Value2 = 'Descriptions'

    $xlUp = -4162
    $last = $ws.Cells($ws.Rows.Count, 1).End($xlUp).Row
    if ($last -lt 2) {{
        $target = 2
    }} else {{
        $target = $last + 1
    }}

    $today = Get-Date
    $ws.Cells.Item($target, 1).Value2 = [datetime]::new($today.Year, $today.Month, $today.Day)
    $ws.Cells.Item($target, 1).NumberFormat = 'dd/mm/yyyy'
    $ws.Cells.Item($target, 2).Value2 = '{ps_name}'
    $ws.Cells.Item($target, 3).Value2 = '{ps_descriptions}'

    $wb.Save()
    Write-Output ($wb.Name + '|' + $ws.Name + '!A' + $target + ':C' + $target)
    if ($openedWorkbookHere) {{
        $wb.Close($true)
    }}
}} finally {{
    if ($createdExcel -and $null -ne $excel) {{
        try {{
            $excel.Quit()
        }} catch {{}}
    }}
}}
"""
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as f:
        f.write(ps_script)
        ps1_path = f.name
    try:
        completed = subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(
            "Walk-up Excel update failed. Please open 'Walk-Ups at BP.xlsx' in desktop Excel, then retry. "
            f"Detail: {detail}"
        ) from exc
    finally:
        try:
            Path(ps1_path).unlink(missing_ok=True)
        except Exception:
            pass


def _run_excel_new_kit_update(serial_number: str, ticket_num: str, notes: str, issued_by: str, ups_number: str = ""):
    ps_ups_number = (ups_number or "").strip().replace("'", "''")
    ps_ticket_num = (ticket_num or "").replace("'", "''")
    ps_notes = (notes or "").replace("'", "''")
    ps_issued_by = ((issued_by or "").strip() or DEFAULT_NEW_KIT_ISSUED_BY).replace("'", "''")
    ps_date = datetime.now().strftime("%d/%m/%Y")
    ps_build_room_url = normalize_sharepoint_excel_url(CURRENT_BUILD_ROOM_STOCK_URL).replace("'", "''")
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$excel = $null
$createdExcel = $false
$openedWorkbookHere = $false
try {{
    try {{
        $excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application')
    }} catch {{
        $excel = New-Object -ComObject Excel.Application
        $excel.Visible = $false
        $excel.DisplayAlerts = $false
        $createdExcel = $true
    }}

    function Open-WorkbookWithFallback($excelApp, $primaryUrl, $workbookName) {{
        $candidates = New-Object System.Collections.ArrayList
        foreach ($candidate in @(
            $primaryUrl,
            '{ps_build_room_url}',
            [uri]::UnescapeDataString($primaryUrl),
            [uri]::UnescapeDataString('{ps_build_room_url}')
        )) {{
            $text = ([string]$candidate).Trim()
            if (-not [string]::IsNullOrWhiteSpace($text) -and -not $candidates.Contains($text)) {{
                [void]$candidates.Add($text)
            }}
        }}
        $lastError = $null
        foreach ($candidate in $candidates) {{
            for ($try = 1; $try -le 3; $try++) {{
                try {{
                    return $excelApp.Workbooks.Open($candidate)
                }} catch {{
                    $lastError = $_
                    Start-Sleep -Milliseconds 400
                }}
            }}
        }}
        throw "Unable to open $workbookName. tried=$($candidates -join ' | ') last_error=$lastError"
    }}

    $url = '{CURRENT_BUILD_ROOM_STOCK_URL}'
    $wb = $null
    foreach ($book in $excel.Workbooks) {{
        if ($book.Name -ieq 'Build Room Stock.xlsx') {{
            $wb = $book
            break
        }}
    }}
    if ($null -eq $wb) {{
        $wb = Open-WorkbookWithFallback $excel $url 'Build Room Stock.xlsx'
        $openedWorkbookHere = $true
    }}

    $ws = $null
    try {{ $ws = $wb.Worksheets.Item('New Kit') }} catch {{}}
    if ($null -eq $ws) {{
        foreach ($s in $wb.Worksheets) {{
            if (($s.Name -replace '\\s+', '').ToLower() -eq 'newkit') {{
                $ws = $s
                break
            }}
        }}
    }}
    if ($null -eq $ws) {{
        throw "Worksheet not found. wanted=New Kit"
    }}

    $ws.Cells.Item(1, 3).Value2 = 'Date'
    $ws.Cells.Item(1, 4).Value2 = 'Ticket Number'
    $ws.Cells.Item(1, 5).Value2 = 'Notes'
    $ws.Cells.Item(1, 6).Value2 = 'Issued By'

    $serial = '{(serial_number or "").replace("'", "''")}'
    $used = $ws.UsedRange
    $foundRow = $null
    $startRow = [Math]::Max($used.Row, 1)
    $endRow = $used.Row + $used.Rows.Count - 1
    for ($r = $startRow; $r -le $endRow; $r++) {{
        $cellText = ([string]$ws.Cells.Item($r, 2).Text).Trim()
        if ($cellText -eq $serial) {{
            $foundRow = $r
            break
        }}
    }}
    if ($null -eq $foundRow) {{
        throw "Serial Number not found in New Kit column B: $serial"
    }}

    $row = $foundRow
    $dateParts = '{ps_date}'.Split('/')
    $ws.Cells.Item($row, 3).Value2 = [datetime]::new([int]$dateParts[2], [int]$dateParts[1], [int]$dateParts[0])
    $ws.Cells.Item($row, 3).NumberFormat = 'dd/mm/yyyy'
    $ws.Cells.Item($row, 4).Value2 = '{ps_ticket_num}'
    $ws.Cells.Item($row, 5).Value2 = '{ps_notes}'
    $ws.Cells.Item($row, 6).Value2 = '{ps_issued_by}'
    if ('{ps_ups_number}' -ne '') {{
        $ws.Cells.Item($row, 7).NumberFormat = '@'
        $ws.Cells.Item($row, 7).Value2 = '{ps_ups_number}'
    }}

    $wb.Save()
    Write-Output ($ws.Name + '!C' + $row + ':F' + $row)
    if ($openedWorkbookHere) {{
        $wb.Close($true)
    }}
}} finally {{
    if ($createdExcel -and $null -ne $excel) {{
        $excel.Quit()
    }}
}}
"""
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as f:
        f.write(ps_script)
        ps1_path = f.name
    try:
        completed = subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"Excel New Kit update failed. Detail: {detail}") from exc
    finally:
        try:
            Path(ps1_path).unlink(missing_ok=True)
        except Exception:
            pass


def find_snow_page(browser):
    for ctx in browser.contexts:
        for page in ctx.pages:
            if not page.is_closed() and "service-now.com" in (page.url or ""):
                return page
    if browser.contexts:
        ctx = browser.contexts[0]
        return ctx.pages[0] if ctx.pages else ctx.new_page()
    return browser.new_context().new_page()


def open_ticket_list_page(browser, url: str):
    page = find_snow_page(browser)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        return page
    except Exception as exc:
        message = str(exc).lower()
        if "frame has been detached" not in message and "target page, context or browser has been closed" not in message:
            raise
        # Retry only the initial read-only navigation, before any form edits or email.
        context = next((ctx for ctx in browser.contexts if page in ctx.pages), None)
        if context is None:
            if not browser.contexts:
                raise
            context = browser.contexts[0]
        replacement = context.new_page()
        replacement.goto(url, wait_until="domcontentloaded", timeout=60000)
        return replacement


def safe_page_title(page, retries: int = 4, wait_ms: int = 400) -> str:
    last_error = None
    for _ in range(max(retries, 1)):
        try:
            return page.title()
        except Exception as exc:
            last_error = exc
            try:
                page.wait_for_load_state("domcontentloaded", timeout=2000)
            except Exception:
                pass
            try:
                page.wait_for_timeout(wait_ms)
            except Exception:
                pass
    if last_error:
        raise last_error
    return ""


def wait_classic_form_ready(page, frame_name: str = "gsft_main", ready_selectors: list[str] | None = None, timeout_ms: int = 15000):
    ready_selectors = ready_selectors or []
    try:
        page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)
    except Exception:
        pass
    try:
        page.wait_for_load_state("load", timeout=timeout_ms)
    except Exception:
        pass
    try:
        page.wait_for_load_state("networkidle", timeout=3000)
    except Exception:
        pass

    end_t = time.monotonic() + (timeout_ms / 1000.0)
    last_frame = None
    while time.monotonic() < end_t:
        frame = page.frame(name=frame_name)
        scope = frame if frame else page
        last_frame = scope
        ready_state_ok = False
        try:
            ready_state = (scope.evaluate("() => document.readyState") or "").strip().lower()
            ready_state_ok = ready_state == "complete"
        except Exception:
            ready_state_ok = False

        selector_ok = not ready_selectors
        if ready_selectors:
            for sel in ready_selectors:
                try:
                    loc = scope.locator(sel).first
                    if loc.count() > 0 and loc.is_visible():
                        selector_ok = True
                        break
                except Exception:
                    continue

        if ready_state_ok and selector_ok:
            return scope
        try:
            page.wait_for_timeout(250)
        except Exception:
            time.sleep(0.25)

    raise RuntimeError(f"Form not ready for interaction. selectors={ready_selectors} scope={last_frame}")


def set_reference_display_value(scope, page, display_selectors: list[str], target_text: str, gform_fields: list[str] | None = None) -> bool:
    target_text = (target_text or "").strip()
    if not target_text:
        return False

    field = None
    for sel in display_selectors:
        loc = scope.locator(sel).first
        if loc.count() == 0:
            continue
        try:
            input_type = (loc.get_attribute("type") or "").lower()
            if input_type == "hidden":
                continue
            if loc.is_visible() and loc.is_editable():
                field = loc
                break
        except Exception:
            continue
    if field is None:
        return False

    def current_display_value() -> str:
        try:
            return (field.input_value() or "").strip()
        except Exception:
            return ""

    def current_gform_value() -> str:
        if not gform_fields:
            return ""
        try:
            return (scope.evaluate(
                """(fields) => {
                    if (typeof g_form === 'undefined' || !g_form.getValue) return '';
                    for (const name of fields || []) {
                        try {
                            const v = (g_form.getValue(name) || '').toString().trim();
                            if (v) return v;
                        } catch (e) {}
                    }
                    return '';
                }""",
                gform_fields,
            ) or "").strip()
        except Exception:
            return ""

    try:
        field.click()
        field.fill("")
        field.type(target_text, delay=25)
        page.wait_for_timeout(800)
    except Exception:
        return False

    suggestion_selectors = [
        "ul.ui-autocomplete li",
        "ul.ui-autocomplete li a",
        ".ac_results li",
        ".ac_results li a",
        ".autocomplete li",
        ".autocomplete li a",
        "[role='listbox'] [role='option']",
        "[id*='ac_option_']",
    ]

    clicked_suggestion = False
    for sel in suggestion_selectors:
        loc = page.locator(sel).filter(has_text=target_text).first
        try:
            if loc.count() > 0 and loc.is_visible():
                loc.click()
                clicked_suggestion = True
                break
        except Exception:
            continue

    if not clicked_suggestion:
        try:
            field.press("ArrowDown")
            page.wait_for_timeout(200)
            field.press("Enter")
            page.wait_for_timeout(500)
        except Exception:
            pass

    try:
        field.dispatch_event("change")
    except Exception:
        pass
    try:
        field.dispatch_event("blur")
    except Exception:
        pass
    page.wait_for_timeout(500)

    display_value = current_display_value()
    gform_value = current_gform_value()
    return display_value.strip().lower() == target_text.lower() and (not gform_fields or bool(gform_value))


def get_field_meta_by_label(scope, field_label: str):
    try:
        return scope.evaluate(
            """(labelText) => {
                const clean = (v) => (v || '').toString().trim();
                const labels = Array.from(document.querySelectorAll('label, span, div'));
                const wanted = clean(labelText).toLowerCase();
                for (const lb of labels) {
                    const text = clean(lb.textContent || lb.innerText || '').toLowerCase();
                    if (!text) continue;
                    if (text !== wanted && !text.startsWith(wanted + ' ')) continue;
                    const boxes = [];
                    if (lb.closest) {
                        const box = lb.closest('.question-container, .form-group, .row, td, tr, section, .sn-form-field');
                        if (box) boxes.push(box);
                    }
                    if (lb.parentElement) boxes.push(lb.parentElement);
                    for (const box of boxes) {
                        const fields = Array.from(box.querySelectorAll('input, textarea, select'));
                        for (const field of fields) {
                            if (!field) continue;
                            const type = clean(field.getAttribute('type')).toLowerCase();
                            if (type === 'hidden') continue;
                            const style = window.getComputedStyle(field);
                            const rect = field.getBoundingClientRect();
                            if (style.display === 'none' || style.visibility === 'hidden' || rect.width <= 0 || rect.height <= 0) continue;
                            return {
                                id: clean(field.id),
                                name: clean(field.getAttribute('name')),
                                tag: clean(field.tagName).toLowerCase(),
                            };
                        }
                    }
                }
                return null;
            }""",
            field_label,
        )
    except Exception:
        return None


def set_reference_field_by_label(scope, page, field_label: str, target_text: str, gform_fields: list[str] | None = None) -> bool:
    meta = get_field_meta_by_label(scope, field_label)
    if not meta:
        return False
    selectors = []
    if meta.get("id"):
        selectors.append(f"#{meta['id'].replace('.', '\\\\.')}")
        selectors.append(f"[id='{meta['id']}']")
    if meta.get("name"):
        selectors.append(f"[name='{meta['name']}']")
    return set_reference_display_value(scope, page, selectors, target_text, gform_fields=gform_fields)


def open_requested_for_detail_and_read_job_function(browser, page, scope):
    def click_requested_for_button(target_scope):
        exact_selectors = [
            "#viewr\\.sc_task\\.request_item\\.request\\.requested_for",
            "[id='viewr.sc_task.request_item.request.requested_for']",
            "[name='viewr.sc_task.request_item.request.requested_for']",
            "button[aria-label='Preview record for field: Requested for']",
            "button[title='Preview this record'][id*='requested_for']",
            "button[id^='viewr.'][id$='.requested_for']",
        ]
        for sel in exact_selectors:
            loc = target_scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if loc.is_visible():
                    title = (loc.get_attribute("title") or "").strip()
                    aria = (loc.get_attribute("aria-label") or "").strip()
                    loc.click()
                    return {
                        "clicked": True,
                        "reason": "clicked_exact_selector",
                        "buttonText": "",
                        "buttonTitle": title or aria,
                    }
            except Exception:
                continue
        return {
            "clicked": False,
            "reason": "requested_for_info_button_not_found",
            "buttonText": "",
            "buttonTitle": "",
        }

    def clean_detail_value(value: str, field_label: str = "") -> str:
        text = (value or "").strip()
        if not text:
            return ""
        lowered = text.lower()
        label_lower = (field_label or "").strip().lower()
        if label_lower and lowered == label_lower:
            return ""
        bad_bits = [
            "show/hide annotations",
            "lookup using listview",
            "view (opens reference record",
        ]
        if any(bit in lowered for bit in bad_bits):
            return ""
        return text

    def read_detail_field(detail_scope, field_label: str, selectors: list[str]) -> str:
        for sel in selectors:
            loc = detail_scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if not loc.is_visible():
                    continue
                tag = (loc.evaluate("el => (el.tagName || '').toLowerCase()") or "").strip()
                if tag in ("input", "textarea", "select"):
                    value = clean_detail_value(loc.input_value() or "", field_label)
                else:
                    value = clean_detail_value(loc.inner_text() or "", field_label)
                if value:
                    return value
            except Exception:
                continue

        try:
            value = clean_detail_value((detail_scope.evaluate(
                """(labelText) => {
                    const clean = (v) => (v || '').toString().trim();
                    const wanted = clean(labelText).toLowerCase();
                    const badBits = [
                        'show/hide annotations',
                        'lookup using listview',
                        'view (opens reference record'
                    ];
                    const isBad = (value) => {
                        const lowered = clean(value).toLowerCase();
                        if (!lowered) return true;
                        if (lowered === wanted) return true;
                        return badBits.some((bad) => lowered.includes(bad));
                    };
                    const labels = Array.from(document.querySelectorAll('label, span, div'));
                    const readFromBox = (box) => {
                        if (!box) return '';
                        const fields = Array.from(box.querySelectorAll(
                            "input, textarea, select, [readonly], [aria-readonly='true'], .readonly, .form-control, .form-control-static, span, div"
                        ));
                        for (const field of fields) {
                            const fieldText = clean(field.value || field.getAttribute('value') || field.textContent || field.innerText || '');
                            if (!isBad(fieldText)) return fieldText;
                        }
                        return '';
                    };
                    for (const lb of labels) {
                        const text = clean(lb.textContent || lb.innerText || '').toLowerCase();
                        if (!text) continue;
                        if (text !== wanted && !text.startsWith(wanted + ' ')) continue;
                        const boxes = [];
                        if (lb.closest) {
                            const box = lb.closest('.form-group, .row, td, tr, section, .sn-form-field, .question-container');
                            if (box) boxes.push(box);
                        }
                        if (lb.parentElement) boxes.push(lb.parentElement);
                        for (const box of boxes) {
                            const v = readFromBox(box);
                            if (v) return v;
                        }
                        let sib = lb.nextElementSibling;
                        while (sib) {
                            const v = readFromBox(sib);
                            if (v) return v;
                            sib = sib.nextElementSibling;
                        }
                    }
                    return '';
                }""",
                field_label,
            ) or "").strip(), field_label)
            return value
        except Exception:
            return ""

    def detect_same_page_detail_scope():
        candidates = [
            page.locator("div.popover.glide-popup.in").last,
            page.locator("div.popover.glide-popup").last,
            page.locator("div.popover").last,
            page.locator("[id='sys_user.do']").first,
            page.locator("form#sys_user\\.do").first,
            page.locator("div#div_sys_user").first,
            page.locator("[role='dialog']").last,
            page.locator(".modal").last,
            page.locator(".glide_modal").last,
            page.locator(".sn-modal").last,
            page.locator(".popover").last,
            page.locator("iframe").last,
            page.locator("[id='sys_user.u_job_function_label']").first,
            page.locator("#sys_user\\.u_job_function_label").first,
            scope.locator("[id='sys_user.u_job_function_label']").first,
            scope.locator("#sys_user\\.u_job_function_label").first,
        ]
        for _ in range(8):
            for candidate in candidates:
                try:
                    if candidate.count() > 0 and candidate.is_visible():
                        return candidate
                except Exception:
                    continue
            page.wait_for_timeout(250)
        return None

    popup_page = None
    opened_page = None
    detail_scope = None
    detail_mode = "not_opened"
    before_pages = []
    try:
        before_pages = [p for ctx in browser.contexts for p in ctx.pages]
    except Exception:
        before_pages = []

    click_result = {}
    clicked = False
    try:
        with page.expect_popup(timeout=3000) as popup_info:
            click_result = click_requested_for_button(scope)
            clicked = bool(click_result.get("clicked"))
        if clicked:
            popup_page = popup_info.value
            popup_page.wait_for_load_state("domcontentloaded", timeout=10000)
            popup_page.wait_for_timeout(1200)
            detail_scope = popup_page.frame(name="gsft_main") or popup_page
            detail_mode = "popup"
    except Exception:
        clicked = bool(click_result.get("clicked"))
        if clicked:
            page.wait_for_timeout(1200)
            try:
                after_pages = [p for ctx in browser.contexts for p in ctx.pages]
                new_pages = [p for p in after_pages if p not in before_pages]
                if new_pages:
                    opened_page = new_pages[-1]
                    opened_page.wait_for_load_state("domcontentloaded", timeout=10000)
                    opened_page.wait_for_timeout(1200)
                    detail_scope = opened_page.frame(name="gsft_main") or opened_page
                    detail_mode = "new_page"
            except Exception:
                opened_page = None
            if detail_scope is None:
                detail_scope = detect_same_page_detail_scope()
                if detail_scope is not None:
                    detail_mode = "same_page_or_dialog"

    if not clicked:
        click_result = click_requested_for_button(scope)
        clicked = bool(click_result.get("clicked"))
        if clicked:
            page.wait_for_timeout(1200)
            try:
                after_pages = [p for ctx in browser.contexts for p in ctx.pages]
                new_pages = [p for p in after_pages if p not in before_pages]
                if new_pages:
                    opened_page = new_pages[-1]
                    opened_page.wait_for_load_state("domcontentloaded", timeout=10000)
                    opened_page.wait_for_timeout(1200)
                    detail_scope = opened_page.frame(name="gsft_main") or opened_page
                    detail_mode = "new_page"
            except Exception:
                opened_page = None
            if detail_scope is None:
                detail_scope = detect_same_page_detail_scope()
                if detail_scope is not None:
                    detail_mode = "same_page_or_dialog"

    click_debug = (
        f"Requested for detail click = {'yes' if clicked else 'no'}"
        f" ({click_result.get('reason', '-')}, text={click_result.get('buttonText', '-')}, title={click_result.get('buttonTitle', '-')})"
    )

    detail_title = ""
    detail_url = ""
    if popup_page is not None:
        detail_title = safe_page_title(popup_page)
        detail_url = popup_page.url
    elif opened_page is not None:
        detail_title = safe_page_title(opened_page)
        detail_url = opened_page.url
    elif detail_scope is not None:
        detail_title = safe_page_title(page)
        detail_url = page.url

    job_function = ""
    requested_for_location = ""
    if detail_scope is not None:
        job_function = read_detail_field(
            detail_scope,
            "Job Function",
            [
                "[id='sys_user.u_job_function_label']",
                "#sys_user\\.u_job_function_label",
                "[name='sys_user.u_job_function_label']",
                "[name='sys_display.sys_user.u_job_function']",
                "[id='sys_display.sys_user.u_job_function']",
                "[name*='sys_display'][name*='job_function']",
                "[id*='sys_display'][id*='job_function']",
                "input[name*='job_function']",
                "input[id*='job_function']",
            ],
        )
        requested_for_location = read_detail_field(
            detail_scope,
            "Location",
            [
                "[id='sys_user.location_label']",
                "#sys_user\\.location_label",
                "[name='sys_user.location_label']",
                "[name='sys_display.sys_user.location']",
                "[id='sys_display.sys_user.location']",
                "[name*='sys_display'][name$='.location']",
                "[id*='sys_display'][id$='.location']",
                "input[name='location']",
                "input[id='location']",
            ],
        )

    try:
        if popup_page is not None:
            popup_page.close()
    except Exception:
        pass
    try:
        if opened_page is not None and opened_page is not popup_page:
            opened_page.close()
    except Exception:
        pass
    if popup_page is None and opened_page is None and detail_mode == "same_page_or_dialog":
        try:
            close_button = page.locator(
                "[role='dialog'] button[aria-label*='Close'], .modal button.close, .glide_modal_close"
            ).first
            if close_button.count() > 0 and close_button.is_visible():
                close_button.click()
                page.wait_for_timeout(300)
        except Exception:
            pass

    return {
        "click_debug": click_debug,
        "detail_mode": detail_mode if detail_scope is not None else "not_opened",
        "detail_title": detail_title,
        "detail_url": detail_url,
        "job_function": job_function,
        "requested_for_location": requested_for_location,
    }


def test_requested_for_view_open(test_url: str):
    def _run(browser):
        page = find_snow_page(browser)
        page.goto(test_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1800)
        frame = page.frame(name="gsft_main")
        scope = frame if frame else page
        requested_for_result = open_requested_for_detail_and_read_job_function(browser, page, scope)

        return {
            "source_url": page.url,
            "page_title": safe_page_title(page),
            "click_debug": requested_for_result.get("click_debug", ""),
            "detail_mode": requested_for_result.get("detail_mode", "not_opened"),
            "detail_title": requested_for_result.get("detail_title", ""),
            "detail_url": requested_for_result.get("detail_url", ""),
            "job_function": requested_for_result.get("job_function", ""),
        }

    return with_browser(_run)


def _read_mailmerge_device_email_rows(excel_path: str) -> tuple[str, list[tuple[int, str]]]:
    path = Path(excel_path)
    if not path.exists():
        raise RuntimeError(f"MailMerge Excel file not found: {excel_path}")

    ns_main = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    ns_rel = {"r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    ns_pkg = {"p": "http://schemas.openxmlformats.org/package/2006/relationships"}

    def col_letters(cell_ref: str) -> str:
        return "".join(ch for ch in (cell_ref or "") if ch.isalpha()).upper()

    def read_shared_strings(zip_file: zipfile.ZipFile) -> list[str]:
        if "xl/sharedStrings.xml" not in zip_file.namelist():
            return []
        root = ET.fromstring(zip_file.read("xl/sharedStrings.xml"))
        strings: list[str] = []
        for si in root.findall("m:si", ns_main):
            parts = [node.text or "" for node in si.findall(".//m:t", ns_main)]
            strings.append("".join(parts).strip())
        return strings

    def cell_text(cell_node: ET.Element, shared_strings: list[str]) -> str:
        cell_type = cell_node.attrib.get("t", "")
        if cell_type == "inlineStr":
            parts = [node.text or "" for node in cell_node.findall(".//m:t", ns_main)]
            return "".join(parts).strip()
        value_node = cell_node.find("m:v", ns_main)
        if value_node is None:
            return ""
        raw_value = (value_node.text or "").strip()
        if cell_type == "s":
            try:
                return shared_strings[int(raw_value)].strip()
            except Exception:
                return ""
        return raw_value

    with zipfile.ZipFile(path) as workbook_zip:
        workbook_root = ET.fromstring(workbook_zip.read("xl/workbook.xml"))
        rel_root = ET.fromstring(workbook_zip.read("xl/_rels/workbook.xml.rels"))
        rel_map = {
            rel.attrib.get("Id", ""): rel.attrib.get("Target", "")
            for rel in rel_root.findall("p:Relationship", ns_pkg)
        }
        sheets = []
        for sheet in workbook_root.find("m:sheets", ns_main):
            rid = sheet.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", "")
            target = rel_map.get(rid, "")
            if target and not target.startswith("xl/"):
                target = f"xl/{target.lstrip('/')}"
            sheets.append((sheet.attrib.get("name", ""), target))

        if not sheets:
            raise RuntimeError("No worksheet found in MailMerge Excel file.")

        sheet_name, sheet_target = next(((name, target) for name, target in sheets if name == "Data"), sheets[0])
        if not sheet_target:
            raise RuntimeError(f"Worksheet target not found for sheet: {sheet_name}")

        shared_strings = read_shared_strings(workbook_zip)
        sheet_root = ET.fromstring(workbook_zip.read(sheet_target))
        rows: list[tuple[int, str]] = []
        for row_node in sheet_root.findall(".//m:sheetData/m:row", ns_main):
            try:
                row_num = int(row_node.attrib.get("r", "0") or "0")
            except Exception:
                row_num = 0
            if row_num < 2:
                continue
            asset_tag = ""
            for cell_node in row_node.findall("m:c", ns_main):
                if col_letters(cell_node.attrib.get("r", "")) != "B":
                    continue
                asset_tag = cell_text(cell_node, shared_strings).strip()
                break
            if asset_tag:
                rows.append((row_num, asset_tag))

    if not rows:
        raise RuntimeError(f"No asset tag found from B2 downward in sheet '{sheet_name}'.")
    return sheet_name, rows


def _write_mailmerge_device_email_results(excel_path: str, sheet_name: str, updates: list[dict]) -> str:
    if not updates:
        return f"{sheet_name}!A2:A2 (no updates)"

    payload = {
        "sheet_name": sheet_name,
        "updates": updates,
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as payload_file:
        json.dump(payload, payload_file, ensure_ascii=False)
        payload_path = payload_file.name

    ps_script = f"""
$ErrorActionPreference = 'Stop'
$excel = $null
$createdExcel = $false
$openedWorkbookHere = $false
try {{
    $payload = Get-Content -LiteralPath '{payload_path.replace("'", "''")}' -Raw | ConvertFrom-Json
    try {{
        $excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application')
    }} catch {{
        $excel = New-Object -ComObject Excel.Application
        $excel.Visible = $false
        $excel.DisplayAlerts = $false
        $createdExcel = $true
    }}

    $targetPath = '{excel_path.replace("'", "''")}'
    $wb = $null
    foreach ($book in $excel.Workbooks) {{
        if ($book.FullName -ieq $targetPath -or $book.Name -ieq [System.IO.Path]::GetFileName($targetPath)) {{
            $wb = $book
            break
        }}
    }}
    if ($null -eq $wb) {{
        $wb = $excel.Workbooks.Open($targetPath)
        $openedWorkbookHere = $true
    }}

    $ws = $null
    try {{ $ws = $wb.Worksheets.Item($payload.sheet_name) }} catch {{}}
    if ($null -eq $ws) {{
        throw "Worksheet not found. wanted=$($payload.sheet_name)"
    }}

    $firstRow = $null
    $lastRow = $null
    foreach ($item in $payload.updates) {{
        $row = [int]$item.row
        $email = [string]$item.email
        $ws.Cells.Item($row, 1).Value2 = $email
        if ($null -eq $firstRow -or $row -lt $firstRow) {{ $firstRow = $row }}
        if ($null -eq $lastRow -or $row -gt $lastRow) {{ $lastRow = $row }}
    }}

    $wb.Save()
    Write-Output ($ws.Name + '!A' + $firstRow + ':A' + $lastRow)
    if ($openedWorkbookHere) {{
        $wb.Close($true)
    }}
}} finally {{
    if ($createdExcel -and $null -ne $excel) {{
        try {{ $excel.Quit() }} catch {{}}
    }}
}}
"""

    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as f:
        f.write(ps_script)
        ps1_path = f.name
    try:
        completed = subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"MailMerge Device Email update failed. Detail: {detail}") from exc
    finally:
        for temp_path in (ps1_path, payload_path):
            try:
                Path(temp_path).unlink(missing_ok=True)
            except Exception:
                pass


def open_assigned_to_detail_and_read_email(browser, page, scope):
    def click_assigned_to_button(target_scope):
        exact_selectors = [
            "#viewr\\.alm_hardware\\.assigned_to",
            "[id='viewr.alm_hardware.assigned_to']",
            "[name='viewr.alm_hardware.assigned_to']",
            "button[aria-label='Preview record for field: Assigned to']",
            "button[title='Preview this record'][id*='assigned_to']",
            "button[id^='viewr.'][id$='.assigned_to']",
        ]
        for sel in exact_selectors:
            loc = target_scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if loc.is_visible():
                    title = (loc.get_attribute("title") or "").strip()
                    aria = (loc.get_attribute("aria-label") or "").strip()
                    loc.click()
                    return {
                        "clicked": True,
                        "reason": "clicked_exact_selector",
                        "buttonText": "",
                        "buttonTitle": title or aria,
                    }
            except Exception:
                continue
        return {
            "clicked": False,
            "reason": "assigned_to_info_button_not_found",
            "buttonText": "",
            "buttonTitle": "",
        }

    def clean_detail_value(value: str, field_label: str = "") -> str:
        text = (value or "").strip()
        if not text:
            return ""
        lowered = text.lower()
        label_lower = (field_label or "").strip().lower()
        if label_lower and lowered == label_lower:
            return ""
        bad_bits = [
            "show/hide annotations",
            "lookup using listview",
            "view (opens reference record",
        ]
        if any(bit in lowered for bit in bad_bits):
            return ""
        return text

    def read_detail_field(detail_scope, field_label: str, selectors: list[str]) -> str:
        for sel in selectors:
            loc = detail_scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if not loc.is_visible():
                    continue
                tag = (loc.evaluate("el => (el.tagName || '').toLowerCase()") or "").strip()
                if tag in ("input", "textarea", "select"):
                    value = clean_detail_value(loc.input_value() or "", field_label)
                else:
                    value = clean_detail_value(loc.inner_text() or "", field_label)
                if value:
                    return value
            except Exception:
                continue

        try:
            value = clean_detail_value((detail_scope.evaluate(
                """(labelText) => {
                    const clean = (v) => (v || '').toString().trim();
                    const wanted = clean(labelText).toLowerCase();
                    const badBits = [
                        'show/hide annotations',
                        'lookup using listview',
                        'view (opens reference record'
                    ];
                    const isBad = (value) => {
                        const lowered = clean(value).toLowerCase();
                        if (!lowered) return true;
                        if (lowered === wanted) return true;
                        return badBits.some((bad) => lowered.includes(bad));
                    };
                    const labels = Array.from(document.querySelectorAll('label, span, div'));
                    const readFromBox = (box) => {
                        if (!box) return '';
                        const fields = Array.from(box.querySelectorAll(
                            "input, textarea, select, [readonly], [aria-readonly='true'], .readonly, .form-control, .form-control-static, span, div"
                        ));
                        for (const field of fields) {
                            const fieldText = clean(field.value || field.getAttribute('value') || field.textContent || field.innerText || '');
                            if (!isBad(fieldText)) return fieldText;
                        }
                        return '';
                    };
                    for (const lb of labels) {
                        const text = clean(lb.textContent || lb.innerText || '').toLowerCase();
                        if (!text) continue;
                        if (text !== wanted && !text.startsWith(wanted + ' ')) continue;
                        const boxes = [];
                        if (lb.closest) {
                            const box = lb.closest('.form-group, .row, td, tr, section, .sn-form-field, .question-container');
                            if (box) boxes.push(box);
                        }
                        if (lb.parentElement) boxes.push(lb.parentElement);
                        for (const box of boxes) {
                            const v = readFromBox(box);
                            if (v) return v;
                        }
                        let sib = lb.nextElementSibling;
                        while (sib) {
                            const v = readFromBox(sib);
                            if (v) return v;
                            sib = sib.nextElementSibling;
                        }
                    }
                    return '';
                }""",
                field_label,
            ) or "").strip(), field_label)
            return value
        except Exception:
            return ""

    def detect_same_page_detail_scope():
        candidates = [
            page.locator("[id='sys_user.email_label']").first,
            page.locator("#sys_user\\.email_label").first,
            scope.locator("[id='sys_user.email_label']").first,
            scope.locator("#sys_user\\.email_label").first,
            page.locator("[id='sys_user.do']").first,
            page.locator("form#sys_user\\.do").first,
            page.locator("div#div_sys_user").first,
            page.locator("iframe").last,
            page.locator("[role='dialog']").last,
            page.locator(".modal").last,
            page.locator(".glide_modal").last,
            page.locator(".sn-modal").last,
            page.locator(".popover").last,
            page.locator("div.popover.glide-popup.in").last,
            page.locator("div.popover.glide-popup").last,
            page.locator("div.popover").last,
        ]
        for _ in range(8):
            for candidate in candidates:
                try:
                    if candidate.count() > 0 and candidate.is_visible():
                        nested_iframe = candidate.locator("iframe").last
                        try:
                            if nested_iframe.count() > 0 and nested_iframe.is_visible():
                                iframe_handle = nested_iframe.element_handle(timeout=1000)
                                nested_frame = iframe_handle.content_frame() if iframe_handle else None
                                if nested_frame is not None:
                                    return nested_frame
                        except Exception:
                            pass
                        try:
                            tag = (candidate.evaluate("el => (el.tagName || '').toLowerCase()") or "").strip()
                            if tag == "iframe":
                                iframe_handle = candidate.element_handle(timeout=1000)
                                frame_scope = iframe_handle.content_frame() if iframe_handle else None
                                if frame_scope is not None:
                                    return frame_scope
                        except Exception:
                            pass
                        return candidate
                except Exception:
                    continue
            page.wait_for_timeout(250)
        return None

    popup_page = None
    opened_page = None
    detail_scope = None
    detail_mode = "not_opened"
    before_pages = []
    try:
        before_pages = [p for ctx in browser.contexts for p in ctx.pages]
    except Exception:
        before_pages = []

    click_result = {}
    clicked = False
    try:
        with page.expect_popup(timeout=3000) as popup_info:
            click_result = click_assigned_to_button(scope)
            clicked = bool(click_result.get("clicked"))
        if clicked:
            popup_page = popup_info.value
            popup_page.wait_for_load_state("domcontentloaded", timeout=10000)
            popup_page.wait_for_timeout(1200)
            detail_scope = popup_page.frame(name="gsft_main") or popup_page
            detail_mode = "popup"
    except Exception:
        clicked = bool(click_result.get("clicked"))
        if clicked:
            page.wait_for_timeout(1200)
            try:
                after_pages = [p for ctx in browser.contexts for p in ctx.pages]
                new_pages = [p for p in after_pages if p not in before_pages]
                if new_pages:
                    opened_page = new_pages[-1]
                    opened_page.wait_for_load_state("domcontentloaded", timeout=10000)
                    opened_page.wait_for_timeout(1200)
                    detail_scope = opened_page.frame(name="gsft_main") or opened_page
                    detail_mode = "new_page"
            except Exception:
                opened_page = None
            if detail_scope is None:
                detail_scope = detect_same_page_detail_scope()
                if detail_scope is not None:
                    detail_mode = "same_page_or_dialog"

    if not clicked:
        click_result = click_assigned_to_button(scope)
        clicked = bool(click_result.get("clicked"))
        if clicked:
            page.wait_for_timeout(1200)
            try:
                after_pages = [p for ctx in browser.contexts for p in ctx.pages]
                new_pages = [p for p in after_pages if p not in before_pages]
                if new_pages:
                    opened_page = new_pages[-1]
                    opened_page.wait_for_load_state("domcontentloaded", timeout=10000)
                    opened_page.wait_for_timeout(1200)
                    detail_scope = opened_page.frame(name="gsft_main") or opened_page
                    detail_mode = "new_page"
            except Exception:
                opened_page = None
            if detail_scope is None:
                detail_scope = detect_same_page_detail_scope()
                if detail_scope is not None:
                    detail_mode = "same_page_or_dialog"

    click_debug = (
        f"Assigned to detail click = {'yes' if clicked else 'no'}"
        f" ({click_result.get('reason', '-')}, text={click_result.get('buttonText', '-')}, title={click_result.get('buttonTitle', '-')})"
    )

    email = ""
    if detail_scope is not None:
        email = read_detail_field(
            detail_scope,
            "Email",
            [
                "[id='sys_readonly.sys_user.email']",
                "#sys_readonly\\.sys_user\\.email",
                "[id='sys_user.email_label']",
                "#sys_user\\.email_label",
                "[name='sys_user.email_label']",
                "[name='sys_display.sys_user.email']",
                "[id='sys_display.sys_user.email']",
                "[name*='sys_display'][name$='.email']",
                "[id*='sys_display'][id$='.email']",
                "input[name='email']",
                "input[id='email']",
                "input[name*='email']",
                "input[id*='email']",
            ],
        )

    try:
        if popup_page is not None:
            popup_page.close()
    except Exception:
        pass
    try:
        if opened_page is not None and opened_page is not popup_page:
            opened_page.close()
    except Exception:
        pass
    if popup_page is None and opened_page is None and detail_mode == "same_page_or_dialog":
        try:
            close_button = page.locator(
                "[role='dialog'] button[aria-label*='Close'], .modal button.close, .glide_modal_close"
            ).first
            if close_button.count() > 0 and close_button.is_visible():
                close_button.click()
                page.wait_for_timeout(300)
        except Exception:
            pass

    return {
        "click_debug": click_debug,
        "detail_mode": detail_mode if detail_scope is not None else "not_opened",
        "email": email,
    }


def run_mailmerge_device_email_check(instance: str, excel_path: str):
    sheet_name, rows = _read_mailmerge_device_email_rows(excel_path)

    def _run(browser):
        page = find_snow_page(browser)
        results = []
        for row_num, asset_tag in rows:
            email = ""
            debug = ""
            error = ""
            try:
                page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(1500)
                frame = page.frame(name="gsft_main")
                scope = frame if frame else page
                selectors = [
                    f"a.linked:has-text('{asset_tag}')",
                    f"table tbody tr td a:has-text('{asset_tag}')",
                ]
                if asset_tag.startswith("PF"):
                    selectors.extend(
                        [
                            f"a.linked:has-text('GB{asset_tag}')",
                            f"table tbody tr td a:has-text('GB{asset_tag}')",
                        ]
                    )
                record_link = None
                for sel in selectors:
                    loc = scope.locator(sel).first
                    if loc.count() == 0:
                        continue
                    try:
                        if loc.is_visible():
                            record_link = loc
                            break
                    except Exception:
                        continue
                if record_link is None:
                    raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
                record_link.click()
                page.wait_for_timeout(1800)
                frame = page.frame(name="gsft_main")
                scope = frame if frame else page
                assigned_result = open_assigned_to_detail_and_read_email(browser, page, scope)
                debug = (
                    f"{assigned_result.get('click_debug', '')}; "
                    f"Assigned to detail mode = {assigned_result.get('detail_mode', 'not_opened')}"
                ).strip()
                email = (assigned_result.get("email", "") or "").strip()
                if not email:
                    raise RuntimeError("Assigned to Email not found.")
            except Exception as exc:
                error = str(exc)
            results.append(
                {
                    "row": row_num,
                    "asset_tag": asset_tag,
                    "email": email,
                    "debug": debug,
                    "error": error,
                }
            )
        return results

    results = with_browser(_run)
    updates = [{"row": item["row"], "email": item["email"]} for item in results if item.get("email")]
    target = _write_mailmerge_device_email_results(excel_path, sheet_name, updates) if updates else f"{sheet_name}!A2:A2 (no email found)"
    return sheet_name, results, target


def open_inc_create_and_fill(inc_url: str, issue_text: str):
    def _run(browser):
        if not inc_url:
            raise RuntimeError("INC Create Link is required in Settings.")

        page = find_snow_page(browser)
        page.goto(inc_url, wait_until="domcontentloaded", timeout=60000)
        scope = wait_classic_form_ready(
            page,
            frame_name="gsft_main",
            ready_selectors=[
                "#incident\\.contact_type",
                "[name='incident.contact_type']",
                "#incident\\.u_phone",
                "[name='incident.u_phone']",
            ],
            timeout_ms=20000,
        )

        issue_text_clean = (issue_text or "").strip() or "issue"
        short_description = f"{private_value('servicenow_asset_ui_py_2486_8a8a133d', 'Walk up - User - ')}{issue_text_clean}"

        if not set_field_value(scope, "incident.contact_type", "Walk-In"):
            raise RuntimeError("INC Create failed: Channel field not found or not selectable.")
        page.wait_for_timeout(500)

        if not set_reference_field_by_label(
            scope,
            page,
            "Configuration item",
            "LAPTOP",
            gform_fields=["cmdb_ci", "incident.cmdb_ci", "task.cmdb_ci"],
        ):
            raise RuntimeError("INC Create failed: Configuration item could not be set to LAPTOP.")
        page.wait_for_timeout(500)

        if not set_field_value(scope, "incident.u_phone", "000000"):
            raise RuntimeError("INC Create failed: Phone field not found.")
        page.wait_for_timeout(500)

        if not set_reference_field_by_label(
            scope,
            page,
            "Assignment group",
            "FIELD SUPPORT ENGINEERS UNITED KINGDOM",
            gform_fields=["assignment_group", "incident.assignment_group", "task.assignment_group"],
        ):
            raise RuntimeError("INC Create failed: Assignment group could not be set.")
        page.wait_for_timeout(500)

        if not set_reference_field_by_label(
            scope,
            page,
            "Assigned to",
            private_value('servicenow_asset_ui_py_2520_5433f88e', 'User'),
            gform_fields=["assigned_to", "incident.assigned_to", "task.assigned_to"],
        ):
            raise RuntimeError("INC Create failed: Assigned to could not be set.")
        page.wait_for_timeout(500)

        if not set_field_value(scope, "Short description", short_description):
            raise RuntimeError("INC Create failed: Short description field not found.")
        page.wait_for_timeout(500)

        page.wait_for_timeout(600)
        return safe_page_title(page), page.url, short_description

    return with_browser(_run)


def search_asset(instance: str, asset_tag: str):
    def _run(browser):
        page = find_snow_page(browser)
        page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1800)
        return safe_page_title(page), page.url

    return with_browser(_run)


def search_asset_by_user_or_tag(instance: str, username: str, asset_tag: str):
    def _run(browser):
        page = find_snow_page(browser)
        # Always start from the hardware search home page the user requested.
        page.goto(CURRENT_HARDWARE_HOME_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1000)
        page.goto(
            list_url_by_user_or_tag(instance, username, asset_tag),
            wait_until="domcontentloaded",
            timeout=60000,
        )
        page.wait_for_timeout(1800)
        return safe_page_title(page), page.url

    return with_browser(_run)


def parse_refresh_description(description: str) -> tuple[str, str, str]:
    strike = re.search(r"\bstri(?:ke|ck)[\s-]*(\d+)\b", description, re.IGNORECASE)
    def date_for(label):
        match = re.search(r"\b" + label + r"(?:\s+Date)?\s*[:=-]?\s*(\d{1,2}/\d{1,2}/\d{4})", description, re.IGNORECASE)
        if not match:
            return ""
        try:
            value = datetime.strptime(match[1], "%d/%m/%Y")
            return f"{value.day}/{value.month}/{value.year}"
        except ValueError:
            return ""
    return (f"Strike {strike[1]}" if strike else "", date_for("Remind(?:er)?"), date_for("End"))


def refresh_days_remaining(end_date: str, today=None) -> str:
    if not end_date:
        return ""
    try:
        end = datetime.strptime(end_date, "%d/%m/%Y").date()
    except ValueError:
        return ""
    remaining = (end - (today or datetime.now().date())).days
    if remaining > 0:
        return f"{remaining} days left"
    if remaining == 0:
        return "Due today"
    return f"Overdue {abs(remaining)} days"


def next_strike_number(state: str) -> int:
    return {"": 1, "Strike 1": 2, "Strike 2": 3}.get(state, 0)


def refresh_warning_tags(state: str, end_date: str, today=None) -> tuple[str, ...]:
    threshold = {"Strike 1": 14, "Strike 2": 0}.get(state)
    if threshold is None or not end_date:
        return ()
    try:
        remaining = (datetime.strptime(end_date, "%d/%m/%Y").date() - (today or datetime.now().date())).days
    except ValueError:
        return ()
    return ("deadline_warning",) if remaining < threshold else ()


def classify_asset_warranty(record: dict, today=None) -> tuple[str, str, bool]:
    today = today or datetime.now().date()
    field = record.get("warranty_expiration")
    raw = field.get("value", "") if isinstance(field, dict) else field
    try:
        expiry = datetime.strptime(str(raw or ""), "%Y-%m-%d").date()
    except ValueError as exc:
        raise RuntimeError("Warranty expiration is empty or invalid; Refresh stopped before updating the old asset.") from exc
    month_index = today.year * 12 + today.month - 1 + 3
    year, month = divmod(month_index, 12)
    month += 1
    three_months = today.replace(year=year, month=month, day=min(today.day, calendar.monthrange(year, month)[1]))
    if expiry < today:
        status = "\u5df2\u904e\u4fdd"
    elif expiry <= three_months:
        status = "3 \u500b\u6708\u5167\u5230\u671f"
    else:
        status = "\u4fdd\u990a\u5c1a\u9918\u8d85\u904e 3 \u500b\u6708"
    return expiry.strftime("%d/%m/%Y"), status, expiry >= today


def read_asset_warranty_rest_api(instance: str, asset_tag: str, browser=None, by_serial: bool = False) -> dict:
    tag = asset_tag.strip()
    if not tag or re.search(r"[\^\r\n]", tag):
        raise RuntimeError("Enter a valid Asset tag.")
    origin = urlsplit(instance)
    def read(browser):
        pages = [page for context in browser.contexts for page in context.pages
                 if not page.is_closed() and urlsplit(page.url).netloc == origin.netloc]
        if not pages:
            raise RuntimeError("Open and sign in to the configured ServiceNow instance in Edge first.")
        page = next((page for page in pages if page.frame(name="gsft_main")), pages[0])
        scope = page.frame(name="gsft_main") or page
        response = scope.evaluate("""async ({tag, field}) => {
            const url = new URL('/api/now/table/alm_hardware', location.origin);
            url.search = new URLSearchParams({
                sysparm_query: field + '=' + tag, sysparm_limit: '2',
                sysparm_display_value: 'all', sysparm_exclude_reference_link: 'true',
                sysparm_fields: 'sys_id,asset_tag,serial_number,model,warranty_expiration'
            });
            const headers = {Accept: 'application/json'};
            if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
            const response = await fetch(url, {
                method: 'GET', credentials: 'same-origin', headers,
                signal: AbortSignal.timeout(30000)
            });
            if (!response.ok) throw new Error('Asset REST HTTP ' + response.status);
            return await response.json();
        }""", {"tag": tag, "field": "serial_number" if by_serial else "asset_tag"})
        rows = response.get("result")
        if not isinstance(rows, list) or len(rows) != 1:
            raise RuntimeError(f"Expected one accessible asset for {tag}; found {len(rows) if isinstance(rows, list) else 'an invalid response'}.")
        record = rows[0]
        if "warranty_expiration" not in record:
            raise RuntimeError("Warranty expiration was not returned; check field access permissions.")
        return record
    return read(browser) if browser is not None else with_browser(read)


def read_user_hardware_rest(instance: str, ticket_num: str, browser=None) -> dict:
    """Read-only: list all alm_hardware assigned to the ticket's Requested for (by sys_id)."""
    number = ticket_num.strip()
    if not number or re.search(r"[\^\r\n]", number):
        raise RuntimeError("Invalid ticket number for device lookup.")
    def read(browser):
        scope = service_now_rest_scope(browser, instance)
        return scope.evaluate("""async (number) => {
            const raw = v => String(v && typeof v === 'object' ? v.value || '' : v || '');
            const display = v => String(v && typeof v === 'object' ? v.display_value || v.value || '' : v || '');
            const isId = v => /^[a-f0-9]{32}$/i.test(v);
            const headers = {Accept:'application/json'};
            if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
            const get = async (table, query, fields, offset) => {
                const url = new URL('/api/now/table/' + table, location.origin);
                url.search = new URLSearchParams({sysparm_query:query, sysparm_fields:fields, sysparm_limit:'200',
                    sysparm_offset:String(offset), sysparm_display_value:'all', sysparm_exclude_reference_link:'true'});
                const response = await fetch(url, {method:'GET', credentials:'same-origin', headers, signal:AbortSignal.timeout(30000)});
                if (!response.ok) throw new Error(table + ' device lookup HTTP ' + response.status);
                const data = await response.json();
                if (!Array.isArray(data.result)) throw new Error('Invalid ' + table + ' response');
                return data.result;
            };
            const tasks = await get('sc_task', 'number=' + number,
                'sys_id,request_item.request.requested_for,request_item.requested_for', 0);
            if (tasks.length !== 1) throw new Error('Ticket ' + number + ' not found uniquely via REST (' + tasks.length + ').');
            let field = tasks[0]['request_item.request.requested_for'];
            if (!isId(raw(field))) field = tasks[0]['request_item.requested_for'];
            const userId = raw(field);
            if (!isId(userId)) throw new Error('Requested for internal value unavailable via REST.');
            const rows = [], seen = new Set();
            for (let offset=0;;offset+=200) {
                const page = await get('alm_hardware', 'assigned_to=' + userId + '^ORDERBYsys_id',
                    'sys_id,asset_tag,serial_number,model_category,model,install_status,substatus,warranty_expiration', offset);
                for (const row of page) {
                    const id = raw(row.sys_id);
                    if (!id || seen.has(id)) throw new Error('Device list changed during pagination; retry.');
                    seen.add(id);
                    rows.push({asset_tag:display(row.asset_tag), serial:display(row.serial_number),
                        category:display(row.model_category), model:display(row.model),
                        state:display(row.install_status), substate:display(row.substatus),
                        warranty_expiration:raw(row.warranty_expiration)});
                }
                if (page.length < 200) break;
            }
            return {user_id:userId, user_name:display(field), rows};
        }""", number)
    return read(browser) if browser is not None else with_browser(read)


def read_ticket_rest_api(instance: str, ticket_num: str, browser=None) -> dict:
    number = ticket_num.strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]*\d+", number):
        raise RuntimeError("Enter a valid Ticket Num, for example SCTASK14012960.")
    origin = urlsplit(instance)
    def read(browser):
        pages = [page for context in browser.contexts for page in context.pages
                 if not page.is_closed() and urlsplit(page.url).netloc == origin.netloc]
        if not pages:
            raise RuntimeError("Open and sign in to the configured ServiceNow instance in Edge first.")
        page = next((page for page in pages if page.frame(name="gsft_main")), pages[0])
        scope = page.frame(name="gsft_main") or page
        response = scope.evaluate("""async (number) => {
            const url = new URL('/api/now/table/task', location.origin);
            url.search = new URLSearchParams({
                sysparm_query: 'number=' + number,
                sysparm_limit: '2',
                sysparm_display_value: 'all',
                sysparm_exclude_reference_link: 'true',
                sysparm_fields: 'sys_id,sys_class_name,number,short_description,description,state,assigned_to,assignment_group,opened_at,sys_updated_on,work_notes'
            }).toString();
            const headers = {Accept: 'application/json'};
            if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), 30000);
            try {
                const response = await fetch(url, {method: 'GET', credentials: 'same-origin', headers, signal: controller.signal});
                const text = await response.text();
                let data;
                try { data = JSON.parse(text); } catch (e) { throw new Error('ServiceNow returned a non-JSON response; check the login session'); }
                if (!response.ok) throw new Error('ServiceNow REST HTTP ' + response.status + ': ' + (data.error?.message || response.statusText));
                return data;
            } finally { clearTimeout(timer); }
        }""", number)
        rows = response.get("result")
        if not isinstance(rows, list) or len(rows) != 1:
            raise RuntimeError(f"Expected one accessible ticket for {number}; found {len(rows) if isinstance(rows, list) else 'an invalid response'}.")
        record = rows[0]
        try:
            variables = scope.evaluate("""async (record) => {
                const raw = value => String(value && typeof value === 'object' ? value.value || '' : value || '');
                const display = value => String(value && typeof value === 'object' ? value.display_value || value.value || '' : value || '');
                const headers = {Accept: 'application/json'};
                if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
                const get = async (path, params) => {
                    const url = new URL('/api/now/table/' + path, location.origin);
                    url.search = new URLSearchParams({sysparm_display_value:'all', sysparm_exclude_reference_link:'true', ...params}).toString();
                    const controller = new AbortController();
                    const timer = setTimeout(() => controller.abort(), 30000);
                    try {
                        const response = await fetch(url, {method:'GET', credentials:'same-origin', headers, signal:controller.signal});
                        if (!response.ok) throw new Error(path + ' HTTP ' + response.status);
                        const data = await response.json();
                        if (data.result === undefined) throw new Error('Invalid variables API response');
                        return data.result;
                    } finally { clearTimeout(timer); }
                };
                const type = raw(record.sys_class_name);
                const id = raw(record.sys_id);
                let requestId;
                if (type === 'sc_req_item') requestId = id;
                else if (type === 'sc_task') {
                    const task = await get('sc_task/' + encodeURIComponent(id), {sysparm_fields:'request_item'});
                    requestId = raw(task.request_item);
                } else return {items:[], warning:'This ticket is not a catalog task/request item.'};
                if (!/^[a-f0-9]{32}$/i.test(requestId || '')) throw new Error('Request item reference is missing or unavailable');
                const items = [];
                for (let offset = 0; ; offset += 200) {
                    const rows = await get('sc_item_option_mtom', {
                        sysparm_query:'request_item=' + requestId + '^ORDERBYsc_item_option.item_option_new.order^ORDERBYsys_id',
                        sysparm_fields:'sc_item_option,sc_item_option.item_option_new.question_text,sc_item_option.item_option_new.name,sc_item_option.item_option_new.type,sc_item_option.item_option_new.reference,sc_item_option.value',
                        sysparm_limit:'200', sysparm_offset:String(offset)
                    });
                    if (!Array.isArray(rows)) throw new Error('Invalid catalog variables result');
                    for (const row of rows) {
                        const prefix = 'sc_item_option.';
                        let label = display(row[prefix + 'item_option_new.question_text']);
                        let name = raw(row[prefix + 'item_option_new.name']);
                        let value = raw(row[prefix + 'value']);
                        let reference = raw(row[prefix + 'item_option_new.reference']);
                        const optionId = raw(row.sc_item_option);
                        // Some instances omit dot-walked fields; follow the actual option record.
                        if ((!label || !name || !reference || row[prefix + 'value'] === undefined) && /^[a-f0-9]{32}$/i.test(optionId)) {
                            try {
                                const option = await get('sc_item_option/' + optionId, {sysparm_fields:'value,item_option_new'});
                                if (option.value !== undefined) value = raw(option.value);
                                const definitionId = raw(option.item_option_new);
                                if (/^[a-f0-9]{32}$/i.test(definitionId)) {
                                    const definition = await get('item_option_new/' + definitionId, {sysparm_fields:'question_text,name,reference'});
                                    label = display(definition.question_text) || label;
                                    name = raw(definition.name) || name;
                                    reference = raw(definition.reference) || reference;
                                }
                            } catch (error) {
                                items.push({label:label || name || 'Variable ' + optionId, name, value, display_value:value, warning:String(error)});
                                continue;
                            }
                        }
                        if (!label && !name) {
                            items.push({label:'Variable ' + (optionId || '(unavailable)'), name:'', value, display_value:value, warning:'Variable label is unavailable via REST permissions'});
                            continue;
                        }
                        let shown = display(row[prefix + 'value']);
                        if (!shown) shown = value;
                        const isSerial = /serial|service[ _-]*tag/i.test(label + ' ' + name);
                        if (/^[a-f0-9]{32}$/i.test(value) && /^[a-z][a-z0-9_]*$/i.test(reference)) {
                            try {
                                const target = await get(reference + '/' + value, {sysparm_fields:'serial_number,asset_tag,name,number,title'});
                                shown = (isSerial ? display(target.serial_number) || display(target.asset_tag) : '')
                                    || display(target.name) || display(target.number) || display(target.title) || value;
                            } catch (error) { shown = value + ' (reference display unavailable)'; }
                        }
                        items.push({label:label || name, name, value, display_value:shown});
                    }
                    if (rows.length < 200) break;
                }
                return {items, warning:items.length ? '' : 'No variables returned. They may be empty or restricted by API permissions.'};
            }""", record)
            record["catalog_variables"] = variables.get("items", [])
            if variables.get("warning"):
                record["variables_warning"] = variables["warning"]
        except Exception as exc:
            record["variables_warning"] = f"Variables could not be read via REST API: {exc}"
        return record
    return with_browser(read) if browser is None else read(browser)


def requestor_serial_from_rest(record: dict) -> tuple[str, str]:
    primary = set()
    fallback = set()
    warnings = []
    for variable in record.get("catalog_variables", []):
        label = variable.get("label", "").strip()
        name = variable.get("name", "")
        is_serial_label = re.fullmatch(r"\*?\s*(?:Serial\s+Number|Service\s+Tag(?:\s*\(Serial\s+Number\)\s+and\s+PC\s+Name)?)\s*:?", label, re.IGNORECASE)
        is_serial_name = re.fullmatch(r"(?:u_)?(?:serial_number|service_tag|service_tag_serial_number_and_pc_name)", name, re.IGNORECASE)
        if not (is_serial_label or (not label and is_serial_name)):
            continue
        value = variable.get("display_value", "").strip()
        if variable.get("warning"):
            warnings.append(variable["warning"])
        if value and not re.fullmatch(r"[a-f0-9]{32}", value, re.IGNORECASE) and "unavailable" not in value.lower():
            is_primary = re.fullmatch(r"\*?\s*Serial\s+Number\s*:?", label, re.IGNORECASE) or (
                not label and re.fullmatch(r"(?:u_)?serial_number", name, re.IGNORECASE)
            )
            (primary if is_primary else fallback).add(value)
    matches = primary or fallback
    if len(matches) == 1:
        return next(iter(matches)), ""
    if len(matches) > 1:
        return "", "Multiple Serial Number values returned; no value selected."
    return "", record.get("variables_warning") or "; ".join(warnings) or "Serial Number was not returned by the Variables REST API."


def read_strike_email_preview_rest(instance: str, number: str, *, for_send: bool = False) -> dict:
    def read(browser):
        record = read_ticket_rest_api(instance, number, browser=browser)
        def field(key):
            value = record.get(key, "")
            return value.get("display_value", value.get("value", "")) if isinstance(value, dict) else value

        description = field("description")
        stage = device_list_stage(description)
        strike, _, end_date = parse_refresh_description(description)
        next_strike = next_strike_number(strike) if stage else 0
        variables = record.get("catalog_variables", [])
        emails = {v["display_value"].strip() for v in variables if v.get("name") == "g_email" and v.get("display_value", "").strip()}
        serial, warning = requestor_serial_from_rest(record)
        recipient = next(iter(emails)) if len(emails) == 1 else ""
        cc = ""
        manager_name = ""
        if next_strike == 3:
            ids = {v.get("value", "") for v in variables if v.get("name") == "g_requestor_manager"}
            if len(ids) == 1 and re.fullmatch(r"[a-f0-9]{32}", next(iter(ids)), re.IGNORECASE):
                origin = urlsplit(instance).netloc
                page = next(p for c in browser.contexts for p in c.pages if not p.is_closed() and urlsplit(p.url).netloc == origin)
                scope = page.frame(name="gsft_main") or page
                manager = scope.evaluate("""async (id) => {
                    const url = new URL('/api/now/table/sys_user/' + id, location.origin);
                    url.searchParams.set('sysparm_fields', 'name,email');
                    const headers = {Accept: 'application/json'};
                    if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
                    const response = await fetch(url, {method:'GET', credentials:'same-origin', headers, signal:AbortSignal.timeout(30000)});
                    if (!response.ok) throw new Error('Manager Email lookup HTTP ' + response.status);
                    const result = (await response.json()).result;
                    return {name: result?.name || '', email: result?.email || ''};
                }""", next(iter(ids)))
                cc = manager["email"].strip()
                manager_name = " ".join(manager["name"].split())
        if for_send:
            record_id = field("sys_id")
            if field("number") != number or not re.fullmatch(r"[a-f0-9]{32}", record_id, re.IGNORECASE):
                raise RuntimeError("REST lookup did not verify the requested ticket; email was not sent.")
            email_pattern = r"[^\s@;,<>]+@[^\s@;,<>]+\.[^\s@;,<>]+"
            if not re.fullmatch(email_pattern, recipient) or not serial:
                raise RuntimeError("REST lookup could not verify the ticket Email and old Serial Number; email was not sent.")
            if next_strike == 3 and not re.fullmatch(email_pattern, cc.strip()):
                raise RuntimeError("REST lookup could not verify the Requestor manager Email; Strike 3 was not sent.")
            if next_strike == 3 and not manager_name:
                raise RuntimeError("REST lookup could not verify the Requestor manager name; Strike 3 was not sent.")
            origin = urlsplit(instance)
            record_url = urlunsplit((origin.scheme, origin.netloc, "/sc_task.do", urlencode({"sys_id": record_id}), ""))
            return {"description": description, "email": recipient, "serial": serial,
                    "manager_email": cc, "manager_name": manager_name, "record_url": record_url}
        return {
            "Ticket number": field("number"), "Description": description,
            "Current Strike": strike or "(none)", "Next email": f"Strike {next_strike}" if next_strike else "(none)",
            "End Date": end_date or ("Set to today + 30 days on send" if next_strike == 1 else "(not found)"),
            "Old Serial Number": serial or "(unavailable)", "To": recipient or "(unavailable)",
            "CC": cc or ("(manager Email unavailable)" if next_strike == 3 else "(none)"),
            "Line Manager": manager_name,
            "Work notes": field("work_notes") or "(No Work notes returned by the API)",
            "Warning": warning or record.get("variables_warning", ""),
        }
    return with_browser(read)


RETURN_TICKET_FILTER = (
    private_value('servicenow_asset_ui_py_2884_dbd20021', 'assignment_group=00000000000000000000000000000000^active=true^state!=6^numberNOT LIKERITM^descriptionLIKEYear Refresh')
)


class ReturnTicketSessionCache:
    """Session memory only; keep old data when a refresh fails."""
    fields = ("number", "assigned_to", "serial", "requested_for")

    def __init__(self):
        self._condition = threading.Condition()
        self._snapshot = None
        self._loading = False
        self._last_error = None

    def snapshot(self, source):
        with self._condition:
            if self._snapshot is None or self._snapshot["source"] != source:
                return None
            return dict(self._snapshot, rows=[dict(row) for row in self._snapshot["rows"]])

    def get_or_load(self, source, loader, *, force=False):
        with self._condition:
            waited = False
            while self._loading:
                waited = True
                self._condition.wait()
            if waited and self._last_error and self._last_error[0] == source:
                raise RuntimeError(str(self._last_error[1]))
            snapshot = self.snapshot(source)
            if snapshot is not None and (not force or waited):
                return snapshot
            self._loading = True
            self._last_error = None
        try:
            loaded = loader()
            rows = [{key: str(row.get(key) or "").strip() for key in self.fields} for row in loaded]
            fresh = {"source": source, "rows": rows, "updated_at": time.time()}
        except Exception as exc:
            with self._condition:
                self._last_error = (source, str(exc))
                self._loading = False
                self._condition.notify_all()
            raise
        with self._condition:
            self._snapshot = fresh
            self._loading = False
            self._condition.notify_all()
            return self.snapshot(source)


def load_device_serials_batch(scope, tickets: list[dict], *, serial_only=False, concurrent=False) -> list[dict]:
    if not tickets:
        return tickets
    return scope.evaluate(r"""async ({tickets, serialOnly, concurrent}) => {
        const raw = v => String(v && typeof v === 'object' ? v.value || '' : v || '');
        const display = v => String(v && typeof v === 'object' ? v.display_value || v.value || '' : v || '');
        const isId = v => /^[a-f0-9]{32}$/i.test(v);
        const headers = {Accept:'application/json'};
        if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
        const getRows = async (table, query, fields) => {
            const result = [];
            for (let offset=0;;offset+=200) {
                const url = new URL('/api/now/table/' + table, location.origin);
                url.search = new URLSearchParams({sysparm_query:query + '^ORDERBYsys_id', sysparm_fields:fields,
                    sysparm_limit:'200', sysparm_offset:String(offset), sysparm_display_value:'all', sysparm_exclude_reference_link:'true'});
                const controller = new AbortController();
                const timer = setTimeout(() => controller.abort(),30000);
                let rows;
                try {
                    const response = await fetch(url,{method:'GET',headers,credentials:'same-origin',signal:controller.signal});
                    if (!response.ok) {
                        let detail = '';
                        try {
                            const body = await response.json();
                            detail = body.error?.message || '';
                        } catch (_) {}
                        const error = new Error(table + ' HTTP ' + response.status + (detail ? ': ' + detail : ''));
                        error.status = response.status;
                        throw error;
                    }
                    const data = await response.json();
                    if (!Array.isArray(data.result)) throw new Error('Invalid ' + table + ' response');
                    rows = data.result;
                } finally {clearTimeout(timer);}
                result.push(...rows);
                if (rows.length<200) return result;
            }
        };
        const byIds = async (table, field, ids, fields) => {
            const unique = Array.from(new Set(ids.filter(isId)));
            const rows = [];
            const readChunk = async chunk => {
                try {
                    const serialFilter = serialOnly && table === 'sc_item_option_mtom'
                        ? '^sc_item_option.item_option_new.nameINu_serial_number,serial_number,u_service_tag,service_tag,u_service_tag_serial_number_and_pc_name,service_tag_serial_number_and_pc_name' : '';
                    return await getRows(table,field+'IN'+chunk.join(',')+serialFilter,fields);
                } catch (error) {
                    // Split only rejected read-only requests; never retry business actions.
                    if (![400,414].includes(error.status) || chunk.length <= 1) throw error;
                    const middle = Math.ceil(chunk.length / 2);
                    return [...await readChunk(chunk.slice(0,middle)), ...await readChunk(chunk.slice(middle))];
                }
            };
            const width = concurrent ? 100 : 25;
            for (let i=0;i<unique.length;i+=width) {
                const pending = [];
                for (let j=i;j<Math.min(i+width,unique.length);j+=25) pending.push(readChunk(unique.slice(j,j+25)));
                for (const batch of await Promise.all(pending)) rows.push(...batch);
            }
            return rows;
        };
        const tasks = await byIds('sc_task','sys_id',tickets.map(t=>t.sys_id),'sys_id,request_item,request_item.request.requested_for,request_item.requested_for');
        const taskRequests = new Map(tasks.map(t=>[raw(t.sys_id),raw(t.request_item)]));
        const taskNames = new Map(tasks.map(t=>[raw(t.sys_id),display(t['request_item.request.requested_for']) || display(t['request_item.requested_for'])]));
        const unresolvedNames = Array.from(taskNames.values()).filter(isId);
        if (unresolvedNames.length) {
            const users = await byIds('sys_user','sys_id',unresolvedNames,'sys_id,name');
            const names = new Map(users.map(user=>[raw(user.sys_id),display(user.name)]));
            for (const [id,name] of taskNames) if (isId(name)) taskNames.set(id,names.get(name)||'');
        }
        const variables = await byIds('sc_item_option_mtom','request_item',Array.from(taskRequests.values()),
            'request_item,sc_item_option,sc_item_option.value,sc_item_option.item_option_new.question_text,sc_item_option.item_option_new.name,sc_item_option.item_option_new.reference');
        const missing = variables.filter(v=>(!display(v['sc_item_option.item_option_new.question_text']) && !raw(v['sc_item_option.item_option_new.name']))
            || (isId(raw(v['sc_item_option.value'])) && !raw(v['sc_item_option.item_option_new.reference'])) || v['sc_item_option.value']===undefined);
        const options = await byIds('sc_item_option','sys_id',missing.map(v=>raw(v.sc_item_option)),'sys_id,value,item_option_new');
        const optionMap = new Map(options.map(o=>[raw(o.sys_id),o]));
        const definitions = await byIds('item_option_new','sys_id',options.map(o=>raw(o.item_option_new)),'sys_id,question_text,name,reference');
        const definitionMap = new Map(definitions.map(d=>[raw(d.sys_id),d]));
        const candidates = [];
        for (const v of variables) {
            const o = optionMap.get(raw(v.sc_item_option));
            const d = o && definitionMap.get(raw(o.item_option_new));
            const label = display(v['sc_item_option.item_option_new.question_text']) || display(d?.question_text);
            const name = raw(v['sc_item_option.item_option_new.name']) || raw(d?.name);
            const isSerialLabel = /^\*?\s*(?:Serial\s+Number|Service\s+Tag(?:\s*\(Serial\s+Number\)\s+and\s+PC\s+Name)?)\s*:?$/i.test(label.trim());
            const isSerialName = /^(?:u_)?(?:serial_number|service_tag|service_tag_serial_number_and_pc_name)$/i.test(name);
            if (!isSerialLabel && !(!label && isSerialName)) continue;
            const value = raw(o?.value ?? v['sc_item_option.value']);
            const reference = raw(v['sc_item_option.item_option_new.reference']) || raw(d?.reference);
            const primary = /^\*?\s*Serial\s+Number\s*:?$/i.test(label.trim()) || (!label.trim() && /^(?:u_)?serial_number$/i.test(name));
            candidates.push({request:raw(v.request_item),value,reference,primary});
        }
        const groups = new Map();
        for (const v of candidates) {
            if (isId(v.value) && /^[a-z][a-z0-9_]*$/i.test(v.reference)) {
                if (!groups.has(v.reference)) groups.set(v.reference,[]);
                groups.get(v.reference).push(v.value);
            }
        }
        const references = new Map();
        for (const [table,ids] of groups) {
            for (const row of await byIds(table,'sys_id',ids,'sys_id,serial_number,asset_tag,name')) {
                references.set(table+':'+raw(row.sys_id),display(row.serial_number)||display(row.asset_tag)||display(row.name));
            }
        }
        return tickets.map(ticket=>{
            const primary = new Set();
            const fallback = new Set();
            for (const v of candidates.filter(v=>v.request===taskRequests.get(ticket.sys_id))) {
                const value = (isId(v.value) ? references.get(v.reference+':'+v.value) : v.value)?.trim();
                if (value && !isId(value) && !/unavailable/i.test(value)) (v.primary ? primary : fallback).add(value);
            }
            const values = primary.size ? primary : fallback;
            return {...ticket,requested_for:taskNames.get(ticket.sys_id)||'',serial:values.size===1?Array.from(values)[0]:'',
                serial_warning:values.size===1?'':values.size>1?'Multiple Serial Number values':'Serial Number unavailable via REST'};
        });
    }""", {"tickets": tickets, "serialOnly": serial_only, "concurrent": concurrent})


def service_now_rest_scope(browser, instance: str):
    origin = urlsplit(instance.strip())
    if origin.scheme not in {"https", "http"} or not origin.netloc:
        raise RuntimeError("Settings > Instance URL must be a valid ServiceNow URL.")
    pages = [p for c in browser.contexts for p in c.pages
             if not p.is_closed() and urlsplit(p.url).netloc.lower() == origin.netloc.lower()]
    if pages:
        page = next((p for p in pages if p.frame(name="gsft_main")), pages[0])
    else:
        if not browser.contexts:
            raise RuntimeError("Click Start Edge CDP, then sign in to ServiceNow in that Edge window.")
        page = browser.contexts[0].new_page()
        page.goto(urlunsplit((origin.scheme, origin.netloc, "/", "", "")), wait_until="commit", timeout=60000)
        try:
            page.wait_for_load_state("domcontentloaded", timeout=15000)
        except PlaywrightError:
            pass  # The REST request does not require the entire portal to finish loading.
        if urlsplit(page.url).netloc.lower() != origin.netloc.lower():
            raise RuntimeError(f"ServiceNow needs sign-in. Open {origin.scheme}://{origin.netloc} in the Edge window started by Helper, sign in, then retry Test Rset API. No data was changed.")
    return page.frame(name="gsft_main") or page


def read_group_refresh_tickets_rest(instance: str, *, include_serials: bool = True, browser=None) -> list[dict]:
    def read(browser):
        scope = service_now_rest_scope(browser, instance)
        rows = scope.evaluate("""async () => {
            const group = 'FIELD SUPPORT ENGINEERS UNITED KINGDOM';
            const display = v => String(v && typeof v === 'object' ? v.display_value || v.value || '' : v || '');
            const raw = v => String(v && typeof v === 'object' ? v.value || '' : v || '');
            const headers = {Accept:'application/json'};
            if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
            const results = [];
            const seen = new Set();
            for (let offset = 0; ; offset += 200) {
                const url = new URL('/api/now/table/task', location.origin);
                url.search = new URLSearchParams({
                    sysparm_query: 'assignment_group.name=' + group + '^descriptionLIKEYear Refresh^ORDERBYsys_id',
                    sysparm_fields: 'sys_id,number,description,state,assigned_to,assignment_group',
                    sysparm_display_value:'all', sysparm_exclude_reference_link:'true',
                    sysparm_limit:'200', sysparm_offset:String(offset)
                });
                const response = await fetch(url, {method:'GET', credentials:'same-origin', headers, signal:AbortSignal.timeout(30000)});
                if (!response.ok) throw new Error('Group ticket lookup HTTP ' + response.status);
                const data = await response.json();
                if (!Array.isArray(data.result)) throw new Error('Invalid group ticket API response');
                for (const row of data.result) {
                    const id = raw(row.sys_id);
                    if (!id || seen.has(id)) throw new Error('Group ticket pagination changed; retry this read-only lookup.');
                    seen.add(id);
                    const state = display(row.state).trim();
                    if (!state || /^-?\\d+$/.test(state)) throw new Error('Ticket state labels unavailable; cannot safely exclude Resolved/Closed Complete.');
                    if (['resolved', 'closed complete'].includes(state.toLowerCase())) continue;
                    const description = display(row.description);
                    if (display(row.assignment_group) !== group || !/year refresh/i.test(description)) continue;
                    results.push({sys_id:id, number:display(row.number), description,
                        state, assigned_to:display(row.assigned_to)});
                }
                if (data.result.length < 200) break;
            }
            return results;
        }""")
        if not include_serials:
            return rows
        try:
            return load_device_serials_batch(scope, rows)
        except PlaywrightError as exc:
            return [dict(row, serial="", serial_warning=f"Serial Number REST lookup failed: {exc}") for row in rows]
    return with_browser(read) if browser is None else read(browser)


def read_return_ticket_session_rows_rest(instance: str) -> list[dict]:
    def read(browser):
        scope = service_now_rest_scope(browser, instance)
        rows = scope.evaluate("""async query => {
            const raw = v => String(v && typeof v === 'object' ? v.value || '' : v || '');
            const display = v => String(v && typeof v === 'object' ? v.display_value || v.value || '' : v || '');
            const headers = {Accept:'application/json'};
            if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
            const results = [], seen = new Set();
            for (let offset=0;;offset+=200) {
                const url = new URL('/api/now/table/task', location.origin);
                url.search = new URLSearchParams({sysparm_query:query + '^ORDERBYsys_id',
                    sysparm_fields:'sys_id,number,description,state,assigned_to', sysparm_limit:'200',
                    sysparm_offset:String(offset), sysparm_display_value:'all', sysparm_exclude_reference_link:'true'});
                const response = await fetch(url, {method:'GET', credentials:'same-origin', headers, signal:AbortSignal.timeout(30000)});
                if (!response.ok) throw new Error('Return ticket cache HTTP ' + response.status);
                const data = await response.json();
                if (!Array.isArray(data.result)) throw new Error('Invalid return ticket list result');
                for (const row of data.result) {
                    const id = raw(row.sys_id), state = display(row.state).trim();
                    if (!id || seen.has(id)) throw new Error('Return ticket list changed during pagination; refresh not committed.');
                    seen.add(id);
                    if (!state || /^-?\\d+$/.test(state)) throw new Error('Ticket state labels unavailable.');
                    if (['resolved','closed complete'].includes(state.toLowerCase())) continue;
                    if (!/year refresh/i.test(display(row.description))) continue;
                    results.push({sys_id:id, number:display(row.number), assigned_to:display(row.assigned_to)});
                }
                if (data.result.length < 200) break;
            }
            return results;
        }""", RETURN_TICKET_FILTER)
        return load_device_serials_batch(scope, rows, serial_only=True, concurrent=True)
    return with_browser(read)


def return_serial_candidate_tasks_rest(scope, serial: str, reference_ids: list[str]) -> list[dict]:
    return scope.evaluate("""async ({serial, referenceIds}) => {
        const raw = v => String(v && typeof v === 'object' ? v.value || '' : v || '');
        const display = v => String(v && typeof v === 'object' ? v.display_value || v.value || '' : v || '');
        const isId = v => /^[a-f0-9]{32}$/i.test(v);
        const headers = {Accept:'application/json'};
        if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
        const getRows = async (table, query, fields) => {
            const rows = [], seen = new Set();
            for (let offset=0;;offset+=200) {
                const url = new URL('/api/now/table/' + table, location.origin);
                url.search = new URLSearchParams({sysparm_query:query + '^ORDERBYsys_id', sysparm_fields:fields,
                    sysparm_limit:'200', sysparm_offset:String(offset), sysparm_display_value:'all', sysparm_exclude_reference_link:'true'});
                const response = await fetch(url, {method:'GET', headers, credentials:'same-origin', signal:AbortSignal.timeout(30000)});
                if (!response.ok) throw new Error(table + ' targeted lookup HTTP ' + response.status);
                const data = await response.json();
                if (!Array.isArray(data.result)) throw new Error('Invalid ' + table + ' result');
                for (const row of data.result) {
                    const id = raw(row.sys_id);
                    if (!id || seen.has(id)) throw new Error('Targeted lookup pagination changed; retry read-only lookup.');
                    seen.add(id); rows.push(row);
                }
                if (data.result.length < 200) return rows;
            }
        };
        const ids = referenceIds.filter(isId);
        let query = 'sc_item_option.valueLIKE' + serial;
        if (ids.length) query += '^ORsc_item_option.valueIN' + ids.join(',');
        const variables = await getRows('sc_item_option_mtom', query, 'sys_id,request_item');
        const requests = Array.from(new Set(variables.map(v=>raw(v.request_item)).filter(isId)));
        const group = 'FIELD SUPPORT ENGINEERS UNITED KINGDOM';
        const results = [];
        for (let i=0;i<requests.length;i+=25) {
            const tasks = await getRows('sc_task', 'request_itemIN' + requests.slice(i,i+25).join(',')
                + '^assignment_group.name=' + group + '^descriptionLIKEYear Refresh',
                'sys_id,number,description,state,assigned_to,assignment_group');
            for (const task of tasks) {
                const state = display(task.state).trim();
                if (!state || /^-?\\d+$/.test(state)) throw new Error('Ticket state labels unavailable.');
                if (['resolved','closed complete'].includes(state.toLowerCase())) continue;
                if (display(task.assignment_group) !== group || !/year refresh/i.test(display(task.description))) continue;
                results.push({sys_id:raw(task.sys_id),number:display(task.number),description:display(task.description),
                    state,assigned_to:display(task.assigned_to)});
            }
        }
        return Array.from(new Map(results.map(row=>[row.sys_id,row])).values());
    }""", {"serial": serial, "referenceIds": reference_ids})


def find_return_device_tickets_rest(instance: str, asset_tag: str, *, ticket_rows=None) -> dict:
    tag = asset_tag.strip()
    if not tag or re.search(r"[\^\r\n]", tag):
        raise RuntimeError("Enter a valid Asset tag / Serial Number.")
    def read(browser):
        scope = service_now_rest_scope(browser, instance)
        assets = scope.evaluate("""async (tag) => {
            const url = new URL('/api/now/table/alm_hardware', location.origin);
            url.search = new URLSearchParams({
                sysparm_query:'asset_tag=' + tag + '^ORserial_number=' + tag,
                sysparm_fields:'sys_id,asset_tag,serial_number,ci', sysparm_display_value:'false', sysparm_limit:'2'
            });
            const headers = {Accept:'application/json'};
            if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
            const response = await fetch(url, {method:'GET', credentials:'same-origin', headers, signal:AbortSignal.timeout(30000)});
            if (!response.ok) throw new Error('Returned asset lookup HTTP ' + response.status);
            return (await response.json()).result;
        }""", tag)
        if not isinstance(assets, list) or len(assets) != 1:
            raise RuntimeError("Could not uniquely identify the returned asset; ticket comparison stopped.")
        serial = str(assets[0].get("serial_number") or "").strip()
        if not serial:
            raise RuntimeError("Returned asset has no Serial Number; ticket comparison stopped.")
        if re.search(r"[\^\r\n]", serial):
            raise RuntimeError("Returned Serial Number contains unsupported query characters.")
        reference_ids = [str(assets[0].get(key) or "") for key in ("sys_id", "ci")]
        # Without the asset's CI reference, retain the exhaustive lookup rather than risk a false no-match.
        if ticket_rows is not None:
            rows = ticket_rows
            lookup_mode = "session cache"
        elif assets[0].get("ci") and len(serial) >= 4:
            candidates = return_serial_candidate_tasks_rest(scope, serial, reference_ids)
            rows = load_device_serials_batch(scope, candidates)
            lookup_mode = "targeted REST lookup"
        else:
            rows = read_group_refresh_tickets_rest(instance, browser=browser)
            lookup_mode = "full lookup (asset CI unavailable or Serial Number too short)"
        matches = [row for row in rows if normalize_serial_number(row.get("serial")) == normalize_serial_number(serial)]
        unavailable = sum(not row.get("serial") for row in rows)
        return {"asset_tag": tag, "serial": serial, "matches": matches,
                "checked_count": len(rows), "unavailable_count": unavailable, "lookup_mode": lookup_mode}
    return with_browser(read)


def check_refresh_ticket_list(my_task_link: str):
    if not my_task_link.strip():
        raise RuntimeError("Set SN MyTask List Link in Settings first.")
    def read(browser):
        page = find_snow_page(browser)
        page.goto(my_task_link, wait_until="commit", timeout=60000)
        ready_script = """() => {
            if (typeof GlideList2 === 'undefined') return false;
            return Array.from(document.querySelectorAll('table.list_table, table[data-list_id], table[list_id]')).some(table => {
                const ids = [table.getAttribute('data-list_id'), table.getAttribute('list_id'), table.id, table.id.replace(/_table$/, '')].filter(Boolean);
                return ids.some(id => !!GlideList2.get(id));
            });
        }"""
        scope = None
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            for frame in page.frames:
                try:
                    if frame.evaluate(ready_script):
                        scope = frame
                        break
                except Exception:
                    continue
            if scope is not None:
                break
            page.wait_for_timeout(150)
        if scope is None:
            raise RuntimeError("MyTask list did not become ready. Existing email/ticket updates are not rerun; retry the list Refresh only.")
        results = scope.evaluate("""async () => {
                const lists = [];
                for (const table of document.querySelectorAll('table.list_table, table[data-list_id], table[list_id]')) {
                    const ids = [table.getAttribute('data-list_id'), table.getAttribute('list_id'), table.id, table.id.replace(/_table$/, '')].filter(Boolean);
                    for (const id of ids) {
                        const candidate = GlideList2.get(id);
                        if (candidate && !lists.includes(candidate)) lists.push(candidate);
                    }
                }
                if (lists.length > 1) throw new Error('Multiple lists found; open a direct MyTask list link in Settings');
                const list = lists[0];
                if (!list) throw new Error('MyTask list was not found');
                const query = list.getQuery();
                if (!query) throw new Error('MyTask list filter is empty; cannot verify personal list');
                const results = [];
                const limit = 200;
                for (let offset = 0; ; offset += limit) {
                    const url = new URL('/api/now/table/' + encodeURIComponent(list.getTableName()), location.origin);
                    url.search = new URLSearchParams({
                        sysparm_query: query,
                        sysparm_fields: 'sys_id,number,description',
                        sysparm_limit: String(limit),
                        sysparm_offset: String(offset),
                        sysparm_display_value: 'false'
                    }).toString();
                    const controller = new AbortController();
                    const timer = setTimeout(() => controller.abort(), 30000);
                    let rows;
                    try {
                        const headers = {Accept: 'application/json'};
                        if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
                        const response = await fetch(url, {credentials: 'same-origin', headers, signal: controller.signal});
                        if (!response.ok) throw new Error('ServiceNow ticket API HTTP ' + response.status);
                        const data = await response.json();
                        if (!Array.isArray(data.result)) throw new Error('Unexpected ticket API response');
                        rows = data.result;
                    } finally { clearTimeout(timer); }
                    for (const row of rows) {
                        if (!Object.prototype.hasOwnProperty.call(row, 'description')) {
                            throw new Error('ServiceNow API does not grant access to Description');
                        }
                        const description = String(row.description || '');
                        if ((/^\\*{2,}\\s*await return\\b/i.test(description) || /^(?:\\*+\\s*)?\\[(shipping|await collection)\\]/i.test(description)) && description.toLowerCase().includes('refres')) {
                            results.push({sys_id:String(row.sys_id || ''), number: String(row.number || ''), description});
                        }
                    }
                    if (rows.length < limit) break;
                }
                return results;
        }""")
        try:
            return load_device_serials_batch(scope, results)
        except Exception as exc:
            for item in results:
                item["serial"] = ""
                item["serial_warning"] = f"Serial Number batch lookup failed: {exc}"
            return results
    return with_browser(read)


def read_refresh_email_recipient(ticket_num: str, include_manager: bool = False):
    def read(browser):
        page = find_snow_page(browser)
        scope = page.frame(name="gsft_main") or page
        record_id = scope.evaluate("""async (number) => {
            const url = new URL('/api/now/table/sc_task', location.origin);
            url.search = new URLSearchParams({sysparm_query:'number=' + number, sysparm_fields:'sys_id', sysparm_limit:'2'});
            const headers = {Accept:'application/json'};
            if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
            const response = await fetch(url, {headers, credentials:'same-origin'});
            if (!response.ok) throw new Error('Ticket lookup HTTP ' + response.status);
            const data = await response.json();
            if (!data.result || data.result.length !== 1) throw new Error('Expected exactly one ticket');
            return data.result[0].sys_id;
        }""", ticket_num)
        target = page.context.new_page()
        target.goto(f"{urlsplit(page.url).scheme}://{urlsplit(page.url).netloc}/sc_task.do?sys_id={record_id}", wait_until="domcontentloaded", timeout=60000)
        scope = target.frame(name="gsft_main") or target
        scope.locator("textarea[name='sc_task.description']").wait_for(state="visible", timeout=20000)
        data = scope.evaluate("""() => {
            const readLabel = (pattern) => {
                for (const label of document.querySelectorAll('label')) {
                    if (!pattern.test((label.textContent || '').trim())) continue;
                    const direct = document.getElementById(label.getAttribute('for'));
                    if (direct && direct.value && direct.type !== 'hidden') return direct.value;
                    const box = label.closest('.form-group, .question-container, tr');
                    if (!box) continue;
                    const values = Array.from(box.querySelectorAll('input:not([type=hidden]),textarea'))
                        .filter(e => e.getBoundingClientRect().width > 0 && e.value).map(e => e.value.trim());
                    if (values.length === 1) return values[0];
                }
                return '';
            };
            const emails = Array.from(document.querySelectorAll('input:not([type=hidden])'))
                .filter(e => e.getBoundingClientRect().width > 0 && /^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(e.value.trim()))
                .map(e => e.value.trim());
            return {
                email: readLabel(/^\\*?\\s*Email\\s*$/i) || (new Set(emails).size === 1 ? emails[0] : ''),
                serial: readLabel(/^\\*?\\s*(Serial Number|Service Tag \\(Serial Number\\) and PC Name)\\s*$/i),
                description: document.getElementById('sc_task.description').value
            };
        }""")
        if not data.get("email") or not data.get("serial"):
            raise RuntimeError("Could not uniquely read ticket Email and old laptop Serial Number; email was not sent.")
        if include_manager:
            manager = read_requestor_manager(scope)
            if not manager:
                raise RuntimeError("Requestor manager not found; Strike 3 email was not sent.")
            data["manager_email"] = read_requestor_manager_email(scope, manager)
        data["record_url"] = scope.url
        return data
    return with_browser(read)


def read_requestor_manager(scope) -> str:
    value = scope.evaluate(r"""() => {
        const clean = value => String(value || '').replace(/\s+/g, ' ').trim();
        const read = field => {
            if (!field || !/^(input|textarea)$/i.test(field.tagName)
                || field.type === 'hidden' || !field.getBoundingClientRect().width) return '';
            const text = clean(field.value);
            if (!/[a-z\u00c0-\uffff]/i.test(text) || /^[a-f0-9]{32}$/i.test(text)) return '';
            return text;
        };
        const values = new Set();
        for (const label of document.querySelectorAll('label, .label-text, [id^="label."]')) {
            const caption = label.querySelector('.label-text') || label;
            if (!/^\*?\s*Request(?:or|er) manager\s*[:?]?\s*$/i.test(clean(caption.textContent))) continue;
            const owner = label.closest('label') || label;
            const fieldId = owner.getAttribute('for') || (owner.id || '').replace(/^label\./, '');
            const display = document.getElementById('sys_display.' + fieldId);
            const direct = document.getElementById(fieldId);
            const value = read(display) || read(direct);
            if (value) { values.add(value); continue; }
            const box = owner.closest('.form-group, .question-container, tr');
            if (!box) continue;
            const fields = Array.from(box.querySelectorAll('input[id^="sys_display."],input[name^="sys_display."]'));
            const names = Array.from(new Set(fields.map(read).filter(Boolean)));
            if (names.length === 1) values.add(names[0]);
        }
        return values.size === 1 ? Array.from(values)[0] : '';
    }""")
    value = (value or "").strip()
    if not value or not any(char.isalpha() for char in value) or re.fullmatch(r"[a-f0-9]{32}", value, re.IGNORECASE):
        return ""
    return value


def read_requestor_manager_email(scope, manager_name: str) -> str:
    # Use the reference sys_id, not an ambiguous Outlook display-name lookup.
    email = scope.evaluate(r"""async (expectedName) => {
        const clean = value => String(value || '').replace(/\s+/g, ' ').trim();
        const ids = new Set();
        for (const label of document.querySelectorAll('label, .label-text, [id^="label."]')) {
            const caption = label.querySelector('.label-text') || label;
            if (!/^\*?\s*Request(?:or|er) manager\s*[:?]?\s*$/i.test(clean(caption.textContent))) continue;
            const owner = label.closest('label') || label;
            const fieldId = (owner.getAttribute('for') || (owner.id || '').replace(/^label\./, '')).replace(/^sys_display\./, '');
            const displays = [document.getElementById('sys_display.' + fieldId)];
            const box = owner.closest('.form-group, .question-container, tr');
            if (box) displays.push(...box.querySelectorAll('input[id^="sys_display."]'));
            for (const display of displays) {
                if (!display || !display.getBoundingClientRect().width || clean(display.value) !== expectedName) continue;
                const hidden = document.getElementById(display.id.replace(/^sys_display\./, ''));
                const id = clean(hidden?.value);
                if (/^[a-f0-9]{32}$/i.test(id)) ids.add(id);
            }
        }
        if (ids.size !== 1) throw new Error('Requestor manager reference is missing or ambiguous; email was not sent.');
        const url = new URL('/api/now/table/sys_user/' + Array.from(ids)[0], location.origin);
        url.search = new URLSearchParams({sysparm_fields:'name,email', sysparm_exclude_reference_link:'true'});
        const headers = {Accept:'application/json'};
        if (typeof g_ck !== 'undefined') headers['X-UserToken'] = g_ck;
        const response = await fetch(url, {method:'GET', credentials:'same-origin', headers, signal:AbortSignal.timeout(30000)});
        if (!response.ok) throw new Error('Requestor manager Email lookup HTTP ' + response.status);
        const data = await response.json();
        const raw = value => String(value && typeof value === 'object' ? value.value || '' : value || '');
        if (clean(raw(data.result?.name)) !== expectedName) throw new Error('Requestor manager reference name changed; reload ticket.');
        return clean(raw(data.result?.email));
    }""", manager_name.strip())
    email = (email or "").strip()
    if not re.fullmatch(r"[^\s@;,<>]+@[^\s@;,<>]+\.[^\s@;,<>]+", email):
        raise RuntimeError("Requestor manager has no valid Email; email was not sent.")
    return email


def read_ticket_gpid(scope) -> str:
    value = scope.evaluate(r"""() => {
        const clean = value => String(value || '').trim();
        const valid = el => el && /^(input|textarea)$/i.test(el.tagName)
            && el.type !== 'hidden' && el.getBoundingClientRect().width > 0
            && /^\d+$/.test(clean(el.value));
        const matches = new Set();
        for (const label of document.querySelectorAll('label')) {
            if (!/^\*?\s*GPID\s*:?\s*$/i.test(clean(label.textContent))) continue;
            const direct = document.getElementById(label.getAttribute('for'));
            if (valid(direct)) { matches.add(clean(direct.value)); continue; }
            const box = label.closest('.form-group, .question-container, tr');
            if (!box) continue;
            const fields = Array.from(box.querySelectorAll('input,textarea')).filter(valid);
            if (fields.length === 1) matches.add(clean(fields[0].value));
        }
        for (const field of document.querySelectorAll('input,textarea')) {
            if (/^(?:\*\s*)?GPID$/i.test(clean(field.getAttribute('aria-label'))) && valid(field)) {
                matches.add(clean(field.value));
            }
        }
        return matches.size === 1 ? Array.from(matches)[0] : '';
    }""")
    return (value or "").strip()


def device_list_stage(description: str) -> str:
    if re.match(r"^\*{2,}\s*Await return\b", description, re.IGNORECASE):
        return "return"
    if re.match(r"^(?:\*+\s*)?\[(?:Shipping|Await Collection)\]", description, re.IGNORECASE):
        return "pending"
    return ""


def format_new_starter_description(current: str, ups_number: str) -> str:
    original = re.sub(r"^(?:\*+\s*)?\[(?:Shipping|Await Collection)\]\s*", "", current, count=1, flags=re.IGNORECASE)
    status = "Shipping" if ups_number.strip() else "Await collection"
    return f"[{status}] {original}"


def format_strike_description(current: str, deadline: str, strike_number: int = 1) -> str:
    current = re.sub(r"^(?:\*+\s*)?\[(?:Shipping|Await Collection)\]\s*", "", current, count=1, flags=re.IGNORECASE)
    prefix = re.match(r"^\*{2,}\s*Await return\b", current, re.IGNORECASE)
    if prefix:
        tail = current[prefix.end():]
        tail = re.sub(r"^\s+Stri(?:ck|ke)[\s-]*\d+\b", "", tail, count=1, flags=re.IGNORECASE)
        if not re.search(r"\bEnd\s+\d{1,2}/\d{1,2}/\d{4}", tail, re.IGNORECASE):
            tail = f" End {deadline}" + tail
        return f"**Await return Strike-{strike_number}" + tail
    return f"**Await return Strike-{strike_number} End {deadline}] {current}"


def update_refresh_strike_description(my_task_link: str, ticket_num: str, deadline: str, record_url: str = "", strike_number: int = 1, device_status: str = "", notification_note: str = ""):
    def update(browser):
        page = find_snow_page(browser)
        page.goto(record_url or my_task_list_url_by_number(my_task_link, ticket_num),
                  wait_until="commit" if record_url else "domcontentloaded", timeout=60000)
        if not record_url:
            scope = page.frame(name="gsft_main") or page
            link = scope.get_by_role("link", name=ticket_num, exact=True).first
            link.wait_for(state="visible", timeout=15000)
            link.click()
        description_selector = "textarea[name='description'], textarea[name$='.description']"
        scope = None
        ready_until = time.monotonic() + 30
        while scope is None and time.monotonic() < ready_until:
            for frame in page.frames:
                try:
                    if frame.locator(description_selector).first.is_visible():
                        scope = frame
                        break
                except PlaywrightError:
                    continue  # The form frame can detach while navigation is settling.
            if scope is None:
                page.wait_for_timeout(200)
        if scope is None:
            raise RuntimeError(f"Ticket {ticket_num} form did not appear; Description and Work notes were not saved.")
        number = scope.locator("input[name='number'], input[name$='.number']").first
        number.wait_for(state="attached", timeout=15000)
        if number.input_value().strip() != ticket_num:
            raise RuntimeError("Ticket number does not match; Description update stopped.")
        description = scope.locator(description_selector).first
        description.wait_for(state="visible", timeout=15000)
        current = description.input_value()
        if notification_note:
            updated = current
        elif device_status:
            original = re.sub(r"^(?:\*+\s*)?\[(?:Shipping|Await Collection)\]\s*", "", current, count=1, flags=re.IGNORECASE)
            if device_list_stage(current) == "return":
                raise RuntimeError("Ticket is already Await return; refusing to reset its deadline.")
            updated = f"[{device_status}] {original}"
        else:
            updated = format_strike_description(current, deadline, strike_number)
        work_notes = scope.locator(
            "textarea[name='work_notes'], textarea[name$='.work_notes'], "
            "#activity-stream-work_notes-textarea"
        )
        note_field = None
        for index in range(work_notes.count()):
            candidate = work_notes.nth(index)
            if candidate.is_visible() and candidate.is_editable():
                note_field = candidate
                break
        if note_field is None:
            raise RuntimeError("Ticket Work notes field not found; Description and Work notes were not saved.")
        note_line = notification_note or (f"Refresh notification sent - {device_status}" if device_status else f"Email send for Return device - Strike {strike_number}")
        existing_note = note_field.input_value()
        new_note = (existing_note.rstrip() + "\n" if existing_note.strip() else "") + note_line
        description.fill(updated)
        note_field.fill(new_note)
        with page.expect_navigation(wait_until="domcontentloaded", timeout=30000):
            if not click_save(scope):
                raise RuntimeError("Ticket Update button not found for Strike 1 Description.")
        return updated
    return with_browser(update)


def my_task_list_url_by_number(my_task_link: str, ticket_num: str) -> str:
    parts = urlsplit(my_task_link)
    params = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
              if key not in {"sysparm_query", "sysparm_first_row", "sysparm_offset"}]
    params.extend([("sysparm_query", f"number={ticket_num}"), ("sysparm_first_row", "1")])
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(params), parts.fragment))


def open_my_task_ticket_and_fill_work_notes(
    ticket_num: str,
    my_task_link: str,
    serial_number: str,
    comment_template: str,
    instance: str,
    update_work_notes: bool = True,
    click_update_after_fill: bool = True,
    ups_number: str = "",
    refresh_mode: bool = False,
    requester_details: dict | None = None,
    progress=None,
    confirm_old_asset_warranty=None,
    resolve_manager_email: bool = True,
    before_save_ticket=None,
):
    def _run(browser):
        if not my_task_link:
            raise RuntimeError("SN MyTask List Link is required in Settings.")

        page = open_ticket_list_page(browser, my_task_link)
        page.wait_for_timeout(1800)

        def click_ticket_link() -> bool:
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            candidates = [
                scope.locator("a.linked").filter(has_text=ticket_num),
                scope.locator("table tbody tr td a").filter(has_text=ticket_num),
                scope.locator("a").filter(has_text=ticket_num),
            ]
            for loc in candidates:
                count = loc.count()
                for idx in range(min(count, 20)):
                    item = loc.nth(idx)
                    try:
                        text = (item.inner_text() or "").strip()
                        if text == ticket_num and item.is_visible():
                            item.click()
                            return True
                    except Exception:
                        continue
            return False

        if not click_ticket_link():
            page.goto(my_task_list_url_by_number(my_task_link, ticket_num), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1800)
            if not click_ticket_link():
                raise RuntimeError(f"Ticket number '{ticket_num}' not found in SN MyTask List.")

        page.wait_for_timeout(2200)
        frame = page.frame(name="gsft_main")
        scope = frame if frame else page
        work_note_text = f"{(comment_template or '').strip() or DEFAULT_NEW_STARTER_COMMENT_TEXT} {serial_number}".strip()
        if requester_details is not None:
            requester_details["ticket_record_url"] = scope.url
        if ups_number.strip():
            work_note_text += f"\nUPS tracking number: {ups_number.strip()}"
        if update_work_notes:
            if not work_note_text:
                raise RuntimeError("Work notes text is empty.")

            work_notes_selectors = [
                "textarea[name='work_notes']",
                "textarea[name$='.work_notes']",
                "#work_notes",
                "#activity-stream-work_notes-textarea",
                "textarea[id*='work_notes']",
                "textarea[aria-label*='Work notes']",
                "textarea[placeholder*='Work notes']",
            ]
            work_notes = None
            for sel in work_notes_selectors:
                loc = scope.locator(sel).first
                if loc.count() == 0:
                    continue
                try:
                    if loc.is_visible() and loc.is_editable():
                        work_notes = loc
                        break
                except Exception:
                    continue
            if work_notes is None:
                raise RuntimeError("Work notes field not found.")

            # Fill only after reading reference details, which may navigate away.

        description_selectors = [
            "textarea[name='description']",
            "textarea[name$='.description']",
            "input[name='description']",
            "input[name$='.description']",
            "#description",
            "#sc_task\\.description",
            "textarea[id*='description']",
            "input[id*='description']",
        ]
        description_text = ""
        for sel in description_selectors:
            loc = scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if not loc.is_visible():
                    continue
                tag = (loc.evaluate("el => (el.tagName || '').toLowerCase()") or "").strip()
                if tag in ("input", "textarea"):
                    description_text = (loc.input_value() or "").strip()
                else:
                    description_text = (loc.inner_text() or "").strip()
                if description_text:
                    break
            except Exception:
                continue
        if not description_text:
            raise RuntimeError("Description field not found or empty.")

        refresh_check_text = (CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT or "").strip()
        refresh_check_matched = (
            bool(refresh_check_text)
            and refresh_check_text.lower() in description_text.lower()
        )
        fulfilment_match = re.search(r"(?i)\bfulfil(?:l)?ment\b", description_text)
        if fulfilment_match:
            description_note = description_text[:fulfilment_match.start()]
            note_parts = [part.strip() for part in description_note.split("-") if part.strip()]
            description_user = note_parts[-1] if note_parts else ""
        else:
            description_parts = [part.strip() for part in description_text.split("-")]
            description_note = " - ".join(description_parts[:2]).strip()
            description_user = description_parts[1].strip() if len(description_parts) > 1 else ""
        if not description_note:
            raise RuntimeError("Description note could not be parsed.")
        if not description_user:
            raise RuntimeError("Description user could not be parsed.")

        def read_field_text(search_scope, selectors: list[str], field_label: str) -> str:
            def clean_candidate(value: str) -> str:
                text = (value or "").strip()
                if not text:
                    return ""
                text = re.sub(r"(?i)(?<=\S)[0-9a-f]{20,}$", "", text).strip()
                lowered = text.lower()
                if lowered == "show/hide annotations":
                    return ""
                if "show/hide annotations" in lowered:
                    return ""
                if lowered.startswith("lookup using listview"):
                    return ""
                if lowered.startswith("view (opens reference record"):
                    return ""
                if "lookup using listview" in lowered and "opens reference record" in lowered:
                    return ""
                return text

            def read_display_value_by_label() -> str:
                try:
                    value = clean_candidate((search_scope.evaluate(
                        """(labelText) => {
                            const clean = (v) => (v || '').toString().trim();
                            const blacklist = [
                                'show/hide annotations',
                                'lookup using listview',
                                'view (opens reference record'
                            ];
                            const isBad = (text) => {
                                const lowered = clean(text).toLowerCase();
                                if (!lowered) return true;
                                return blacklist.some((bad) => lowered.includes(bad));
                            };
                            const wanted = clean(labelText).toLowerCase();
                            const labels = Array.from(document.querySelectorAll('label, span, div'));
                            const readFromBox = (box) => {
                                if (!box) return '';
                                const fields = Array.from(box.querySelectorAll('input, textarea, select'));
                                for (const field of fields) {
                                    const v = clean(field.value || field.getAttribute('value') || field.textContent || field.innerText || '');
                                    if (!isBad(v)) return v;
                                }
                                const readonlyLike = Array.from(box.querySelectorAll("[readonly], [aria-readonly='true'], .readonly, .form-control, .form-field, .form-control-static"));
                                for (const node of readonlyLike) {
                                    const v = clean(node.value || node.getAttribute('value') || node.textContent || node.innerText || '');
                                    if (!isBad(v) && v.toLowerCase() !== wanted) return v;
                                }
                                return '';
                            };
                            for (const lb of labels) {
                                const text = clean(lb.textContent || lb.innerText || '').toLowerCase();
                                if (!text) continue;
                                if (text !== wanted && !text.startsWith(wanted + ' ')) continue;
                                const boxes = [];
                                if (lb.closest) {
                                    const box = lb.closest('.question-container, .form-group, .row, td, tr, section, .sn-form-field');
                                    if (box) boxes.push(box);
                                }
                                if (lb.parentElement) boxes.push(lb.parentElement);
                                for (const box of boxes) {
                                    const v = readFromBox(box);
                                    if (v) return v;
                                }
                                let sib = lb.nextElementSibling;
                                while (sib) {
                                    const v = readFromBox(sib);
                                    if (v) return v;
                                    sib = sib.nextElementSibling;
                                }
                            }
                            return '';
                        }""",
                        field_label,
                    ) or "").strip())
                    return value
                except Exception:
                    return ""

            for sel in selectors:
                loc = search_scope.locator(sel).first
                if loc.count() == 0:
                    continue
                try:
                    if not loc.is_visible():
                        continue
                    tag = (loc.evaluate("el => (el.tagName || '').toLowerCase()") or "").strip()
                    if tag in ("input", "textarea", "select"):
                        value = clean_candidate(loc.input_value() or "")
                    else:
                        value = clean_candidate(loc.inner_text() or "")
                    if value:
                        return value
                except Exception:
                    continue

            display_value = read_display_value_by_label()
            if display_value:
                return display_value

            js_value = clean_candidate((search_scope.evaluate(
                """(labelText) => {
                    const clean = (v) => (v || '').toString().trim();
                    const badBits = [
                        'show/hide annotations',
                        'lookup using listview',
                        'view (opens reference record'
                    ];
                    const isBad = (value) => {
                        const lowered = clean(value).toLowerCase();
                        if (!lowered) return true;
                        return badBits.some((bad) => lowered.includes(bad));
                    };
                    const labels = Array.from(document.querySelectorAll('label, span, div'));
                    for (const lb of labels) {
                        const text = clean(lb.textContent).toLowerCase();
                        if (!text) continue;
                        if (text === labelText.toLowerCase() || text.startsWith(labelText.toLowerCase() + ' ')) {
                            const containers = [];
                            if (lb.parentElement) containers.push(lb.parentElement);
                            if (lb.closest) {
                                const closest = lb.closest('.question-container, .form-group, .row, td, section');
                                if (closest) containers.push(closest);
                            }
                            for (const box of containers) {
                                const fields = box.querySelectorAll(
                                    "input, textarea, select, .form-control, .form-field, .readonly, .form-control-static, span, div"
                                );
                                for (const field of fields) {
                                    if (field === lb) continue;
                                    const fv = clean(field.value || field.textContent || field.innerText);
                                    if (!isBad(fv) && fv.toLowerCase() !== labelText.toLowerCase()) {
                                        return fv;
                                    }
                                }
                            }
                            const fid = lb.getAttribute && lb.getAttribute('for');
                            if (fid) {
                                const field = document.getElementById(fid);
                                if (field) {
                                    const v = clean(field.value || field.textContent || field.innerText);
                                    if (!isBad(v)) return v;
                                }
                            }
                            let sib = lb.nextElementSibling;
                            while (sib) {
                                const input = sib.querySelector && sib.querySelector("input, textarea, select");
                                if (input) {
                                    const iv = clean(input.value || input.textContent || input.innerText);
                                    if (!isBad(iv)) return iv;
                                }
                                const v = clean(sib.value || sib.textContent || sib.innerText);
                                if (!isBad(v)) return v;
                                sib = sib.nextElementSibling;
                            }
                        }
                    }
                    return '';
                }""",
                field_label,
            ) or "").strip())
            return js_value

        def read_requested_for_detail() -> tuple[str, str, str]:
            requested_for_result = open_requested_for_detail_and_read_job_function(browser, page, scope)
            debug_text = (
                f"{requested_for_result.get('click_debug', '')}; "
                f"Requested for detail mode = {requested_for_result.get('detail_mode', 'not_opened')}"
            ).strip()
            return (
                requested_for_result.get("job_function", ""),
                requested_for_result.get("requested_for_location", ""),
                debug_text,
            )

        def read_requestor_information_serial_number() -> str:
            try:
                return (scope.evaluate(
                    """() => {
                        const clean = (v) => (v || '').toString().trim();
                        const isBad = (value) => {
                            const lowered = clean(value).toLowerCase();
                            if (!lowered) return true;
                            return lowered === 'serial number'
                                || lowered.includes('show/hide annotations')
                                || lowered.includes('please provide the service tag')
                                || lowered.startsWith('lookup using listview')
                                || lowered.startsWith('view (opens reference record');
                        };
                        const readFieldValue = (node) => {
                            if (!node) return '';
                            const value = clean(node.value || node.getAttribute('value') || node.textContent || node.innerText || '');
                            return isBad(value) ? '' : value;
                        };
                        const chooseSerialValue = (container) => {
                            if (!container) return '';
                            const fields = Array.from(container.querySelectorAll('input, textarea, select'));
                            const preferred = [
                                (field) => (field.id || '').startsWith('sys_display.') || (field.name || '').startsWith('sys_display.'),
                                (field) => (field.id || '').startsWith('display_hidden.') || (field.name || '').startsWith('display_hidden.'),
                                (field) => (field.getAttribute('type') || '').toLowerCase() !== 'hidden',
                            ];
                            for (const matcher of preferred) {
                                for (const field of fields) {
                                    if (!matcher(field)) continue;
                                    const value = readFieldValue(field);
                                    if (value && value.length <= 80) return value;
                                }
                            }
                            return '';
                        };
                        const readSerialFromContainer = (container, serviceTagOnly = false) => {
                            if (!container) return '';
                            const labels = Array.from(container.querySelectorAll('label, span, div, td, th'));
                            for (const label of labels) {
                                const labelText = clean(label.textContent || label.innerText || '');
                                const isServiceTag = /^\\*?\\s*service\\s+tag\\s*\\(\\s*serial\\s+number\\s*\\)\\s+and\\s+pc\\s+name\\s*$/i.test(labelText);
                                const isSerialNumber = /^\\*?\\s*serial\\s+number\\b/i.test(labelText);
                                if (serviceTagOnly ? !isServiceTag : !(isServiceTag || isSerialNumber)) continue;
                                const forId = label.getAttribute && label.getAttribute('for');
                                if (forId) {
                                    const target = document.getElementById(forId);
                                    const direct = readFieldValue(target);
                                    if (direct) return direct;
                                }
                                const variableBox = label.closest && label.closest('.sc_variable_editor, .question-container, .form-group, .row, tr, li, td');
                                const preferredValue = chooseSerialValue(variableBox);
                                if (preferredValue) return preferredValue;
                                const row = label.closest && label.closest('.question-container, .form-group, .row, tr, li, div');
                                const boxes = [row, label.parentElement, label.nextElementSibling].filter(Boolean);
                                for (const box of boxes) {
                                    const fields = Array.from(box.querySelectorAll('input, textarea, select, [readonly], [aria-readonly="true"], .readonly, .form-control, .form-field, .form-control-static'));
                                    for (const field of fields) {
                                        if (field === label) continue;
                                        const type = (field.getAttribute && field.getAttribute('type') || '').toLowerCase();
                                        const id = field.id || '';
                                        const name = field.getAttribute && field.getAttribute('name') || '';
                                        if (type === 'hidden' && !id.startsWith('display_hidden.') && !name.startsWith('display_hidden.')) continue;
                                        const value = readFieldValue(field);
                                        if (value && value.length <= 80) return value;
                                    }
                                }
                                let sibling = label.nextElementSibling;
                                while (sibling) {
                                    const value = readFieldValue(sibling);
                                    if (value && value.length <= 80) return value;
                                    const fields = Array.from(sibling.querySelectorAll ? sibling.querySelectorAll('input, textarea, select, [readonly], [aria-readonly="true"], .readonly, .form-control, .form-field, .form-control-static') : []);
                                    for (const field of fields) {
                                        const type = (field.getAttribute && field.getAttribute('type') || '').toLowerCase();
                                        const id = field.id || '';
                                        const name = field.getAttribute && field.getAttribute('name') || '';
                                        if (type === 'hidden' && !id.startsWith('display_hidden.') && !name.startsWith('display_hidden.')) continue;
                                        const fieldValue = readFieldValue(field);
                                        if (fieldValue && fieldValue.length <= 80) return fieldValue;
                                    }
                                    sibling = sibling.nextElementSibling;
                                }
                            }
                            return '';
                        };
                        const headings = Array.from(document.querySelectorAll('legend, h1, h2, h3, h4, h5, span, div, td, th'));
                        for (const heading of headings) {
                            const text = clean(heading.textContent || heading.innerText || '');
                            if (!/requestor\\s+information/i.test(text)) continue;
                            const containers = [];
                            let node = heading;
                            for (let depth = 0; node && depth < 8; depth++, node = node.parentElement) {
                                containers.push(node);
                            }
                            for (const container of containers) {
                                const value = readSerialFromContainer(container);
                                if (value) return value;
                            }
                        }
                        return readSerialFromContainer(document, true);
                    }"""
                ) or "").strip()
            except Exception:
                return ""

        def edit_refresh_asset_comments(asset_serial: str, comment_line: str) -> tuple[str, str]:
            ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            asset_page = ctx.new_page()
            asset_page.goto(list_url(instance, asset_serial), wait_until="domcontentloaded", timeout=60000)
            asset_page.wait_for_timeout(1200)
            asset_frame = asset_page.frame(name="gsft_main")
            asset_scope = asset_frame if asset_frame else asset_page
            loc = asset_scope.locator(f"a.linked:has-text('{asset_serial}')").first
            if loc.count() == 0:
                loc = asset_scope.locator(f"table tbody tr td a:has-text('{asset_serial}')").first
            if loc.count() == 0 and asset_serial.startswith("PF"):
                loc = asset_scope.locator(f"a.linked:has-text('GB{asset_serial}')").first
            if loc.count() == 0:
                raise RuntimeError(f"Refresh asset Serial Number '{asset_serial}' record not found.")
            loc.click()
            asset_page.wait_for_timeout(2000)

            asset_frame = asset_page.frame(name="gsft_main")
            asset_scope = asset_frame if asset_frame else asset_page
            comments_selectors = [
                "textarea[name='alm_hardware.comments']",
                "textarea[name='comments']",
                "#alm_hardware\\.comments",
                "#comments",
                "textarea[id*='comments']",
                "textarea[name*='comments']",
            ]
            comments = None
            for sel in comments_selectors:
                candidate = asset_scope.locator(sel).first
                if candidate.count() == 0:
                    continue
                try:
                    if candidate.is_visible() and candidate.is_editable():
                        comments = candidate
                        break
                except Exception:
                    continue
            if comments is None:
                raise RuntimeError("Refresh asset Comments field not found or not editable.")
            current_comments = comments.input_value()
            new_comments = (current_comments + "\n" if current_comments else "") + comment_line
            comments.click()
            comments.fill(new_comments)
            asset_page.wait_for_timeout(700)
            if not click_save(asset_scope):
                raise RuntimeError("Update button not found on Refresh asset record.")
            asset_page.wait_for_timeout(1500)
            return safe_page_title(asset_page), asset_page.url

        requester_email = read_field_text(
            scope,
            [
                "input[name*='email']",
                "textarea[name*='email']",
                "#email",
                "input[id*='email']",
                "[name='sc_task.u_email']",
                "[name='u_email']",
                "[name='sys_display.sc_task.u_email']",
            ],
            "Email",
        )
        requester_location = read_field_text(
            scope,
            [
                "input[name*='location']",
                "textarea[name*='location']",
                "#location",
                "input[id*='location']",
                "[name='sc_task.location']",
                "[name='location']",
                "[name='sys_display.sc_task.location']",
            ],
            "Location",
        )
        manager = read_requestor_manager(scope)
        manager_email = read_requestor_manager_email(scope, manager) if manager and not refresh_mode and resolve_manager_email else ""
        gpid = read_ticket_gpid(scope)
        # Read only exact display controls; broad label traversal can return unrelated numbers.
        full_name = ""
        for selector in (
            "[id='sys_display.sc_task.request_item.request.requested_for']",
            "[name='sys_display.sc_task.request_item.request.requested_for']",
            "[id='sys_display.sc_task.requested_for']",
            "[id='sys_display.sc_task.request_item.requested_for']",
            "[id='sys_display.requested_for']",
            "[name='sys_display.sc_task.requested_for']",
            "[name='sys_display.sc_task.request_item.requested_for']",
            "[name='sys_display.requested_for']",
        ):
            field = scope.locator(selector).first
            if field.count():
                candidate = field.input_value().strip()
                if candidate and candidate.split()[0][0].isalpha() and not re.fullmatch(r"[0-9a-f]{32}", candidate, re.IGNORECASE):
                    full_name = candidate
                    break
        site_location = read_field_text(scope, [], "Site Location of User")
        site_location = re.split(r"\s*-GBR", site_location, maxsplit=1, flags=re.IGNORECASE)[0].strip()
        if requester_details is not None:
            requester_details.update(manager=manager, manager_email=manager_email, site_location=site_location, full_name=full_name, gpid=gpid)
        requester_serial_number = read_requestor_information_serial_number() if refresh_mode else ""
        requester_serial_number_debug = "Requestor Information Serial Number source = scoped_requestor_information"
        requester_job_function, requested_for_detail_location, requester_job_function_debug = read_requested_for_detail()
        if requested_for_detail_location:
            requester_location = requested_for_detail_location
        if progress:
            progress("Read Ticket", "done")

        refresh_asset_comment_line = ""
        refresh_asset_title = ""
        refresh_asset_url = ""
        if refresh_mode and refresh_check_matched:
            if progress:
                progress("Save Old Asset", "running")
            if not requester_serial_number:
                raise RuntimeError("Refresh checking matched but Requestor Information Serial Number was not found.")
            warranty = read_asset_warranty_rest_api(instance, requester_serial_number, browser=browser, by_serial=True)
            if confirm_old_asset_warranty is None:
                raise RuntimeError("Refresh warranty confirmation is unavailable; old asset was not updated.")
            # Read-only device review; a failed read is shown as unavailable, never as zero devices.
            try:
                user_devices = read_user_hardware_rest(instance, ticket_num, browser=browser)
            except Exception as exc:
                user_devices = {"error": str(exc), "rows": []}
            user_devices["ticket"] = ticket_num
            if not confirm_old_asset_warranty(requester_serial_number, warranty, user_devices):
                raise RuntimeError("Refresh stopped at device approval; old asset, ticket, Excel and email were not updated.")
            refresh_description_note = description_note.strip()
            if refresh_description_note and not refresh_description_note.endswith("-"):
                refresh_description_note += " -"
            refresh_asset_comment_line = (
                f"{datetime.now().strftime('%d.%m.%Y')} - {ticket_num} - "
                f"{refresh_description_note} Await return"
            )
            refresh_asset_title, refresh_asset_url = edit_refresh_asset_comments(
                requester_serial_number,
                refresh_asset_comment_line,
            )
            page.bring_to_front()
            page.wait_for_timeout(500)
            if progress:
                progress("Save Old Asset", "done")
        elif refresh_mode and progress:
            progress("Save Old Asset", "skipped")

        # Runs before the ticket Update (e.g. New Kit Excel); a failure here leaves the ticket unsaved.
        if before_save_ticket is not None:
            before_save_ticket(description_note, bool(refresh_asset_comment_line))
            page.bring_to_front()

        if progress:
            progress("Save Ticket", "running")
        if update_work_notes:
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            target_notes = None
            for selector in work_notes_selectors:
                for candidate in scope.locator(selector).all():
                    if candidate.is_visible() and candidate.is_editable():
                        target_notes = candidate
                        break
                if target_notes is not None:
                    break
            if target_notes is None:
                raise RuntimeError("Ticket Work notes field not found before Update.")
            existing = target_notes.input_value()
            combined = existing if work_note_text in existing else ((existing.rstrip() + "\n" if existing.strip() else "") + work_note_text)
            target_notes.fill(combined)
            if target_notes.input_value() != combined:
                raise RuntimeError("Assign Laptop Work notes verification failed; ticket was not updated.")

        if click_update_after_fill:
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            if not refresh_mode:
                description = scope.locator("textarea[name='description'], textarea[name$='.description']").first
                description.wait_for(state="visible", timeout=15000)
                description.fill(format_new_starter_description(description.input_value(), ups_number))
            if not click_save(scope):
                raise RuntimeError("Update button not found on New Starter ticket.")
            page.wait_for_timeout(1500)
        else:
            page.wait_for_timeout(500)
        if progress:
            progress("Save Ticket", "done" if click_update_after_fill else "skipped")
        return (
            safe_page_title(page),
            page.url,
            work_note_text,
            description_note,
            description_user,
            refresh_check_text,
            refresh_check_matched,
            requester_serial_number,
            requester_serial_number_debug,
            refresh_asset_comment_line,
            refresh_asset_title,
            refresh_asset_url,
            requester_email,
            requester_location,
            requester_job_function,
            requester_job_function_debug,
        )

    return with_browser(_run)


def open_asset_record(instance: str, asset_tag: str):
    def _run(browser):
        page = find_snow_page(browser)
        page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page

        selectors = [
            f"a.linked:has-text('{asset_tag}')",
            f"table tbody tr td a:has-text('{asset_tag}')",
        ]

        if asset_tag.startswith("PF"):
            selectors.extend(
                [
                    f"a.linked:has-text('GB{asset_tag}')",
                    f"table tbody tr td a:has-text('GB{asset_tag}')",
                ]
            )

        clicked = False
        for sel in selectors:
            loc = scope.locator(sel).first
            if loc.count() > 0:
                loc.click()
                clicked = True
                break

        if not clicked:
            raise RuntimeError(f"Asset tag '{asset_tag}' not found in current results.")

        page.wait_for_timeout(2200)
        return safe_page_title(page), page.url

    return with_browser(_run)


def set_substate_robust(scope, page, target_label: str) -> str:
    target_label = target_label.strip()
    target_value = "available" if target_label.lower() == "available" else "pending_disposal"

    sub = scope.locator("select[name='alm_hardware.substatus']").first
    if sub.count() == 0:
        sub = scope.locator("#alm_hardware\\.substatus").first
    if sub.count() == 0:
        sub = scope.locator("select[name='substatus']").first
    if sub.count() == 0:
        raise RuntimeError("Substate dropdown not found.")

    js_ctx = scope

    def read_state():
        txt = (sub.locator("option:checked").inner_text() or "").strip()
        val = (sub.input_value() or "").strip()
        g = (js_ctx.evaluate(
            """() => {
                if (typeof g_form === 'undefined' || !g_form.getValue) return '';
                return (g_form.getValue('substatus') || g_form.getValue('alm_hardware.substatus') || '').toString();
            }"""
        ) or "").strip()
        return txt, val, g

    def apply_once():
        # 1) Native select by label/value
        try:
            sub.select_option(label=target_label)
        except Exception:
            sub.select_option(value=target_value)

        # 2) Force ServiceNow form state via g_form + DOM change event
        js_ctx.evaluate(
            """(value, label) => {
                const sel = document.querySelector("select[name='alm_hardware.substatus']")
                    || document.querySelector("#alm_hardware\\\\.substatus")
                    || document.querySelector("select[name='substatus']")
                    || document.querySelector("#substatus");
                if (sel) {
                    sel.value = value;
                    sel.dispatchEvent(new Event('input', { bubbles: true }));
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                    sel.dispatchEvent(new Event('blur', { bubbles: true }));
                }
                if (typeof g_form !== 'undefined' && g_form.setValue) {
                    try { g_form.setValue('substatus', value, label); } catch (e) {}
                    try { g_form.setValue('alm_hardware.substatus', value, label); } catch (e) {}
                }
            }""",
            target_value,
            target_label,
        )

    # Retry + stability check (catch delayed overwrite by client script)
    last = ("", "", "")
    for _ in range(8):
        apply_once()
        page.wait_for_timeout(500)
        last = read_state()
        txt_ok = last[0].lower() == target_label.lower()
        val_ok = last[1].lower() == target_value.lower()
        g_ok = last[2].lower() == target_value.lower()
        if txt_ok and val_ok and g_ok:
            return last[0]
        page.wait_for_timeout(500)

    raise RuntimeError(
        "Substate helper failed. "
        f"target=({target_label}/{target_value}), "
        f"actual_text={last[0]}, actual_value={last[1]}, g_form={last[2]}"
    )


def set_state_robust(scope, page, target_label: str = "In stock") -> str:
    target_label = target_label.strip()
    # Live inspection showed "In stock" uses value "6" in this ServiceNow form.
    target_value = "6" if target_label.lower() == "in stock" else target_label

    state = scope.locator("select[name='alm_hardware.install_status']").first
    if state.count() == 0:
        state = scope.locator("#alm_hardware\\.install_status").first
    if state.count() == 0:
        state = scope.locator("select[name='install_status']").first
    if state.count() == 0:
        raise RuntimeError("State dropdown not found.")

    js_ctx = scope

    def read_state():
        txt = (state.locator("option:checked").inner_text() or "").strip()
        val = (state.input_value() or "").strip()
        g = (js_ctx.evaluate(
            """() => {
                if (typeof g_form === 'undefined' || !g_form.getValue) return '';
                return (g_form.getValue('install_status') || g_form.getValue('alm_hardware.install_status') || '').toString();
            }"""
        ) or "").strip()
        return txt, val, g

    def apply_once():
        try:
            state.select_option(label=target_label)
        except Exception:
            state.select_option(value=target_value)

        js_ctx.evaluate(
            """(value, label) => {
                const sel = document.querySelector("select[name='alm_hardware.install_status']")
                    || document.querySelector("#alm_hardware\\\\.install_status")
                    || document.querySelector("select[name='install_status']")
                    || document.querySelector("#install_status");
                if (sel) {
                    sel.value = value;
                    sel.dispatchEvent(new Event('input', { bubbles: true }));
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                    sel.dispatchEvent(new Event('blur', { bubbles: true }));
                }
                if (typeof g_form !== 'undefined' && g_form.setValue) {
                    try { g_form.setValue('install_status', value, label); } catch (e) {}
                    try { g_form.setValue('alm_hardware.install_status', value, label); } catch (e) {}
                }
            }""",
            target_value,
            target_label,
        )

    last = ("", "", "")
    for _ in range(8):
        apply_once()
        page.wait_for_timeout(500)
        last = read_state()
        txt_ok = last[0].lower() == target_label.lower()
        val_ok = last[1].lower() == target_value.lower()
        g_ok = last[2].lower() == target_value.lower()
        if txt_ok and val_ok and g_ok:
            return last[0]
        page.wait_for_timeout(500)

    raise RuntimeError(
        "State helper failed. "
        f"target=({target_label}/{target_value}), "
        f"actual_text={last[0]}, actual_value={last[1]}, g_form={last[2]}"
    )


def apply_state_and_substate_no_save(scope, page, substate_label: str) -> str:
    # Shared stable path used by "Substate Only" and main Apply flow.
    set_state_robust(scope, page, "In stock")
    page.wait_for_timeout(1200)
    return set_substate_robust(scope, page, substate_label)


def apply_substate_only_no_save(instance: str, asset_tag: str, substate_label: str):
    def _run(browser):
        page = find_snow_page(browser)

        # Open target record from current asset tag.
        page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)
        frame = page.frame(name="gsft_main")
        scope = frame if frame else page
        loc = scope.locator(f"a.linked:has-text('{asset_tag}')").first
        if loc.count() == 0:
            loc = scope.locator(f"table tbody tr td a:has-text('{asset_tag}')").first
        if loc.count() == 0 and asset_tag.startswith("PF"):
            loc = scope.locator(f"a.linked:has-text('GB{asset_tag}')").first
        if loc.count() == 0:
            raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
        loc.click()
        page.wait_for_timeout(1800)

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page

        # Use the original live-verified sequence directly here.
        state = scope.locator("select[name='alm_hardware.install_status']").first
        sub = scope.locator("select[name='alm_hardware.substatus']").first
        if state.count() == 0 or sub.count() == 0:
            raise RuntimeError("State/Substate dropdown not found.")

        js = frame if frame else page
        target_label = substate_label.strip()
        target_value = "available" if target_label.lower() == "available" else "pending_disposal"

        state.select_option(label="In stock")
        page.wait_for_timeout(1200)

        sub.select_option(label=target_label)
        js.evaluate(
            """(value) => {
                if (typeof g_form !== 'undefined' && g_form.setValue) {
                    g_form.setValue('substatus', value);
                    g_form.setValue('alm_hardware.substatus', value);
                }
            }""",
            target_value,
        )
        page.wait_for_timeout(700)

        chosen_text = (sub.locator("option:checked").inner_text() or "").strip()
        chosen_value = (sub.input_value() or "").strip()
        gform_value = (js.evaluate(
            """() => {
                if (typeof g_form === 'undefined' || !g_form.getValue) return '';
                return (g_form.getValue('substatus') || g_form.getValue('alm_hardware.substatus') || '').toString();
            }"""
        ) or "").strip()

        if (
            chosen_text.lower() != target_label.lower()
            or chosen_value.lower() != target_value.lower()
            or gform_value.lower() != target_value.lower()
        ):
            raise RuntimeError(
                "Apply Substate Only failed. "
                f"target=({target_label}/{target_value}), "
                f"actual_text={chosen_text}, actual_value={chosen_value}, g_form={gform_value}"
            )

        chosen_substate = chosen_text
        return safe_page_title(page), page.url, chosen_substate

    return with_browser(_run)


def set_field_value(scope, field_name: str, field_value: str) -> bool:
    def set_field_value_by_label(field_label: str, value_to_set: str) -> bool:
        try:
            meta = scope.evaluate(
                """(labelText) => {
                    const clean = (v) => (v || '').toString().trim();
                    const labels = Array.from(document.querySelectorAll('label, span, div'));
                    const wanted = clean(labelText).toLowerCase();
                    for (const lb of labels) {
                        const text = clean(lb.textContent || lb.innerText || '').toLowerCase();
                        if (!text) continue;
                        if (text !== wanted && !text.startsWith(wanted + ' ')) continue;
                        const boxes = [];
                        if (lb.closest) {
                            const box = lb.closest('.question-container, .form-group, .row, td, tr, section, .sn-form-field');
                            if (box) boxes.push(box);
                        }
                        if (lb.parentElement) boxes.push(lb.parentElement);
                        for (const box of boxes) {
                            const fields = Array.from(box.querySelectorAll('input, textarea, select'));
                            for (const field of fields) {
                                if (!field) continue;
                                const type = clean(field.getAttribute('type')).toLowerCase();
                                if (type === 'hidden') continue;
                                const style = window.getComputedStyle(field);
                                const rect = field.getBoundingClientRect();
                                if (style.display === 'none' || style.visibility === 'hidden' || rect.width <= 0 || rect.height <= 0) continue;
                                return {
                                    id: clean(field.id),
                                    name: clean(field.getAttribute('name')),
                                    tag: clean(field.tagName).toLowerCase(),
                                };
                            }
                        }
                    }
                    return null;
                }""",
                field_label,
            )
        except Exception:
            meta = None
        if not meta:
            return False
        selectors = []
        if meta.get("id"):
            selectors.append(f"#{meta['id'].replace('.', '\\\\.')}")
            selectors.append(f"[id='{meta['id']}']")
        if meta.get("name"):
            selectors.append(f"[name='{meta['name']}']")
        for sel in selectors:
            loc = scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if not loc.is_visible():
                    continue
                tag = (loc.evaluate("el => el.tagName") or "").lower()
                if tag == "select":
                    loc.select_option(label=value_to_set)
                else:
                    loc.click()
                    loc.fill("")
                    loc.type(value_to_set, delay=25)
                return True
            except Exception:
                continue
        return False

    candidates = [
        f"[name='{field_name}']",
        f"#{field_name}",
        f"#sys_display\\.{field_name}",
        f"[name='sys_display.{field_name}']",
    ]
    for sel in candidates:
        loc = scope.locator(sel).first
        if loc.count() == 0:
            continue
        try:
            if not loc.is_visible():
                continue
            tag = (loc.evaluate("el => el.tagName") or "").lower()
            if tag == "select":
                loc.select_option(label=field_value)
            else:
                loc.click()
                loc.fill("")
                loc.type(field_value, delay=25)
            return True
        except Exception:
            continue
    if " " in field_name and set_field_value_by_label(field_name, field_value):
        return True
    return False


def click_save(scope) -> bool:
    selectors = [
        "#sysverb_update",
        "button#sysverb_update",
        "[name='sysverb_update']",
        "#sysverb_insert_and_stay",
    ]
    for sel in selectors:
        loc = scope.locator(sel).first
        if loc.count() > 0:
            try:
                if loc.is_visible():
                    loc.click()
                    return True
            except Exception:
                continue
    return False


def update_field_and_save(instance: str, asset_tag: str, field_name: str, field_value: str):
    def _run(browser):
        page = find_snow_page(browser)

        if "alm_hardware.do?sys_id=" not in (page.url or ""):
            page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1200)
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            loc = scope.locator(f"a.linked:has-text('{asset_tag}')").first
            if loc.count() == 0:
                loc = scope.locator(f"table tbody tr td a:has-text('{asset_tag}')").first
            if loc.count() == 0 and asset_tag.startswith("PF"):
                loc = scope.locator(f"a.linked:has-text('GB{asset_tag}')").first
            if loc.count() == 0:
                raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
            loc.click()
            page.wait_for_timeout(2000)

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page

        ok = set_field_value(scope, field_name, field_value)
        if not ok:
            raise RuntimeError(f"Field not found or not editable: {field_name}")

        if not click_save(scope):
            raise RuntimeError("Save/Update button not found.")

        page.wait_for_timeout(2200)
        return safe_page_title(page), page.url

    return with_browser(_run)


def set_state_in_stock_no_save(instance: str, asset_tag: str):
    def _run(browser):
        page = find_snow_page(browser)

        # Reuse open-record behavior by asset tag.
        if "alm_hardware.do?sys_id=" not in (page.url or ""):
            page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1200)
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            loc = scope.locator(f"a.linked:has-text('{asset_tag}')").first
            if loc.count() == 0:
                loc = scope.locator(f"table tbody tr td a:has-text('{asset_tag}')").first
            if loc.count() == 0 and asset_tag.startswith("PF"):
                loc = scope.locator(f"a.linked:has-text('GB{asset_tag}')").first
            if loc.count() == 0:
                raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
            loc.click()
            page.wait_for_timeout(2000)

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page

        selectors = [
            "select[name='alm_hardware.install_status']",
            "select[name='install_status']",
            "#alm_hardware\\.install_status",
            "#install_status",
        ]
        dropdown = None
        for sel in selectors:
            loc = scope.locator(sel).first
            if loc.count() > 0:
                try:
                    if loc.is_visible():
                        dropdown = loc
                        break
                except Exception:
                    continue

        if dropdown is None:
            raise RuntimeError("State dropdown not found.")

        # Try label first, then common value fallback.
        try:
            dropdown.select_option(label="In stock")
        except Exception:
            dropdown.select_option(value="in_stock")

        page.wait_for_timeout(700)
        return safe_page_title(page), page.url

    return with_browser(_run)


def apply_stock_comment_location_no_save(
    instance: str,
    asset_tag: str,
    substate_label: str,
    do_save: bool = False,
    comment_template: str = DEFAULT_COMMENT_TEXT,
    clear_assigned_to: bool = True,
    update_comments: bool = True,
    update_location: bool = True,
    update_state: bool = True,
    update_substate: bool = True,
):
    def _run(browser):
        def wait_record_form_ready(curr_scope, timeout_ms: int = 12000):
            candidates = [
                "select[name='alm_hardware.install_status']",
                "#alm_hardware\\.install_status",
                "select[name='install_status']",
            ]
            last_err = None
            for sel in candidates:
                try:
                    curr_scope.locator(sel).first.wait_for(state="visible", timeout=timeout_ms)
                    return
                except Exception as exc:
                    last_err = exc
            raise RuntimeError(f"Record form not ready. ({last_err})")

        def wait_select_value(select_locator, expected_values: list[str], timeout_ms: int = 1800):
            end_t = time.monotonic() + (timeout_ms / 1000.0)
            expected = {v.lower() for v in expected_values if v}
            while time.monotonic() < end_t:
                try:
                    chosen = (select_locator.input_value() or "").strip().lower()
                    if chosen in expected:
                        return
                except Exception:
                    pass
                page.wait_for_timeout(80)

        page = find_snow_page(browser)

        # Required flow only:
        # 1) open asset list search page by asset tag
        # 2) open the target asset record
        # 3) edit fields
        page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
        frame = page.frame(name="gsft_main")
        scope = frame if frame else page
        loc = scope.locator(f"a.linked:has-text('{asset_tag}')").first
        if loc.count() == 0:
            loc = scope.locator(f"table tbody tr td a:has-text('{asset_tag}')").first
        if loc.count() == 0 and asset_tag.startswith("PF"):
            loc = scope.locator(f"a.linked:has-text('GB{asset_tag}')").first
        if loc.count() == 0:
            raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
        loc.click()

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page
        wait_record_form_ready(scope, timeout_ms=15000)

        target_substate = (substate_label or "").strip() or "Pending disposal"
        target_substate_value = "available" if target_substate.lower() == "available" else "pending_disposal"
        if update_state:
            # 1) State = In stock first
            state = scope.locator("select[name='alm_hardware.install_status']").first
            if state.count() == 0:
                state = scope.locator("#alm_hardware\\.install_status").first
            if state.count() == 0:
                raise RuntimeError("State dropdown not found.")
            try:
                state.select_option(label="In stock")
            except Exception:
                state.select_option(value="6")
            wait_select_value(state, ["6", "in_stock"], timeout_ms=1800)

        if update_substate:
            # 2) Substate = UI click box value right after State change
            sub = scope.locator("select[name='alm_hardware.substatus']").first
            if sub.count() == 0:
                sub = scope.locator("#alm_hardware\\.substatus").first
            if sub.count() == 0:
                raise RuntimeError("Substate dropdown not found.")
            try:
                sub.select_option(label=target_substate)
            except Exception:
                sub.select_option(value=target_substate_value)
            if frame:
                frame.evaluate(
                    """(value) => {
                        if (typeof g_form !== 'undefined' && g_form.setValue) {
                            g_form.setValue('substatus', value);
                            g_form.setValue('alm_hardware.substatus', value);
                        }
                    }""",
                    target_substate_value,
                )
            else:
                page.evaluate(
                    """(value) => {
                        if (typeof g_form !== 'undefined' && g_form.setValue) {
                            g_form.setValue('substatus', value);
                            g_form.setValue('alm_hardware.substatus', value);
                        }
                    }""",
                    target_substate_value,
                )
            wait_select_value(sub, [target_substate_value], timeout_ms=1800)

        # 3) Comments += "dd.mm.yyyy {template} Assigned to"
        assigned_to_selectors = [
            "[name='sys_display.alm_hardware.assigned_to']",
            "#sys_display\\.alm_hardware\\.assigned_to",
            "[name='alm_hardware.assigned_to']",
            "#alm_hardware\\.assigned_to",
            "input[name*='assigned_to']",
        ]
        assigned_to_value = ""
        for sel in assigned_to_selectors:
            loc = scope.locator(sel).first
            if loc.count() > 0:
                try:
                    if loc.is_visible():
                        assigned_to_value = (loc.input_value() or "").strip()
                        if assigned_to_value:
                            break
                except Exception:
                    continue
        if not assigned_to_value:
            assigned_to_value = "Assigned to"

        template_text = (comment_template or DEFAULT_COMMENT_TEXT).strip()
        comment_line = f"{datetime.now().strftime('%d.%m.%Y')} {template_text} {assigned_to_value}"
        if update_comments:
            comments_selectors = [
                "textarea[name='alm_hardware.comments']",
                "textarea[name='comments']",
                "#alm_hardware\\.comments",
                "#comments",
                "textarea[id*='comments']",
                "textarea[name*='comments']",
            ]
            comments = None
            for sel in comments_selectors:
                loc = scope.locator(sel).first
                if loc.count() > 0:
                    try:
                        if loc.is_visible() and loc.is_editable():
                            comments = loc
                            break
                    except Exception:
                        continue
            if comments is None:
                raise RuntimeError("Comments field not found.")
            current_comments = comments.input_value()
            new_comments = (current_comments + "\n" if current_comments else "") + comment_line
            comments.click()
            comments.fill(new_comments)

        # 4) Assigned to = clear after capturing it in the comment, if option enabled.
        if clear_assigned_to:
            assigned_to_cleared = False
            for sel in assigned_to_selectors:
                loc = scope.locator(sel).first
                if loc.count() == 0:
                    continue
                try:
                    input_type = (loc.get_attribute("type") or "").lower()
                    if input_type == "hidden":
                        continue
                    if loc.is_visible() and loc.is_editable():
                        loc.click()
                        loc.fill("")
                        assigned_to_cleared = True
                        break
                except Exception:
                    continue
            js_ctx = frame if frame else page
            js_ctx.evaluate(
                """() => {
                    if (typeof g_form !== 'undefined' && g_form.setValue) {
                        try { g_form.setValue('assigned_to', ''); } catch (e) {}
                        try { g_form.setValue('alm_hardware.assigned_to', ''); } catch (e) {}
                    }
                    const display = document.querySelector("[name='sys_display.alm_hardware.assigned_to']")
                        || document.querySelector("#sys_display\\\\.alm_hardware\\\\.assigned_to")
                        || document.querySelector("input[name*='assigned_to']:not([type='hidden'])");
                    if (display) {
                        display.value = '';
                        display.dispatchEvent(new Event('input', { bubbles: true }));
                        display.dispatchEvent(new Event('change', { bubbles: true }));
                        display.dispatchEvent(new Event('blur', { bubbles: true }));
                    }
                }"""
            )
            page.wait_for_timeout(500)
            if not assigned_to_cleared:
                assigned_to_value_after_clear = (js_ctx.evaluate(
                    """() => {
                        if (typeof g_form === 'undefined' || !g_form.getValue) return '';
                        return (g_form.getValue('assigned_to') || g_form.getValue('alm_hardware.assigned_to') || '').toString();
                    }"""
                ) or "").strip()
                if assigned_to_value_after_clear:
                    raise RuntimeError("Assigned to field not found or not cleared.")

        if update_location:
            # 5) Location = configured Hardware Location
            location_selectors = [
                "[name='sys_display.alm_hardware.location']",
                "#sys_display\\.alm_hardware\\.location",
            ]
            location = None
            for sel in location_selectors:
                loc = scope.locator(sel).first
                if loc.count() > 0:
                    try:
                        input_type = (loc.get_attribute("type") or "").lower()
                        if input_type == "hidden":
                            continue
                        if loc.is_visible() and loc.is_editable():
                            location = loc
                            break
                    except Exception:
                        continue
            if location is None:
                raise RuntimeError("Visible Location input field not found.")
            location_ok = set_reference_display_value(
                scope,
                page,
                location_selectors,
                CURRENT_HARDWARE_LOCATION,
                gform_fields=["location", "alm_hardware.location"],
            )
            if not location_ok:
                actual_location = ""
                try:
                    actual_location = (location.input_value() or "").strip()
                except Exception:
                    actual_location = ""
                raise RuntimeError(
                    "Location update failed. "
                    f"target={CURRENT_HARDWARE_LOCATION}; actual={actual_location or '(blank)'}; "
                    "Location reference could not be confirmed."
                )

        # 6) Read Model and return it to helper/UI.
        model_selectors = [
            "[name='sys_display.alm_hardware.model']",
            "#sys_display\\.alm_hardware\\.model",
            "[name='alm_hardware.model']",
            "#alm_hardware\\.model",
            "[name='sys_display.model']",
            "#sys_display\\.model",
            "[name='model']",
            "#model",
            "input[name*='model']",
        ]
        model_text = ""
        for sel in model_selectors:
            loc = scope.locator(sel).first
            if loc.count() > 0:
                try:
                    if loc.is_visible():
                        tag = (loc.evaluate("el => (el.tagName || '').toLowerCase()") or "").strip()
                        if tag in ("input", "textarea", "select"):
                            model_text = (loc.input_value() or "").strip()
                        else:
                            model_text = (loc.inner_text() or "").strip()
                        if model_text:
                            break
                except Exception:
                    continue

        # Fallback via ServiceNow g_form/display box and label-near DOM lookup.
        if not model_text:
            js_ctx = frame if frame else page
            try:
                model_text = (js_ctx.evaluate(
                    """() => {
                        const clean = (v) => (v || '').toString().trim();
                        if (typeof g_form !== 'undefined') {
                            try {
                                if (g_form.getDisplayValue) {
                                    const dv = clean(g_form.getDisplayValue('model'));
                                    if (dv) return dv;
                                }
                            } catch (e) {}
                            try {
                                if (g_form.getDisplayBox) {
                                    const box = g_form.getDisplayBox('model');
                                    if (box) {
                                        const v = clean(box.value || box.textContent || box.innerText);
                                        if (v) return v;
                                    }
                                }
                            } catch (e) {}
                            try {
                                if (g_form.getValue) {
                                    const v = clean(g_form.getValue('model'));
                                    if (v) return v;
                                }
                            } catch (e) {}
                        }

                        const ids = [
                            'sys_display.alm_hardware.model',
                            'alm_hardware.model',
                            'sys_display.model',
                            'model',
                        ];
                        for (const id of ids) {
                            const escaped = id.replace(/[.#:[\\]]/g, '\\\\$&');
                            const el = document.querySelector('#' + escaped) || document.getElementById(id);
                            if (el) {
                                const v = clean(el.value || el.textContent || el.innerText);
                                if (v) return v;
                            }
                        }

                        const labels = Array.from(document.querySelectorAll('label'));
                        for (const lb of labels) {
                            const t = clean(lb.textContent).toLowerCase();
                            if (t === 'model' || t.startsWith('model ')) {
                                const fid = lb.getAttribute('for');
                                if (fid) {
                                    const field = document.getElementById(fid);
                                    if (field) {
                                        const v = clean(field.value || field.textContent || field.innerText);
                                        if (v) return v;
                                    }
                                }
                            }
                        }
                        return '';
                    }"""
                ) or "").strip()
            except Exception:
                model_text = ""
        if not model_text:
            model_text = "(Model not found)"

        if do_save:
            if not click_save(scope):
                raise RuntimeError("Update button not found.")
            page.wait_for_timeout(500)

        page.wait_for_timeout(180)
        return safe_page_title(page), page.url, comment_line, model_text, assigned_to_value

    return with_browser(_run)


def edit_field_in_record_no_save(instance: str, asset_tag: str, field_name: str, field_value: str):
    def _run(browser):
        page = find_snow_page(browser)

        # If not already on a record page, reuse Open Record flow first.
        if "alm_hardware.do?sys_id=" not in (page.url or ""):
            page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1200)
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            loc = scope.locator(f"a.linked:has-text('{asset_tag}')").first
            if loc.count() == 0:
                loc = scope.locator(f"table tbody tr td a:has-text('{asset_tag}')").first
            if loc.count() == 0 and asset_tag.startswith("PF"):
                loc = scope.locator(f"a.linked:has-text('GB{asset_tag}')").first
            if loc.count() == 0:
                raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
            loc.click()
            page.wait_for_timeout(2000)

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page

        # No-save edit mode: keep old content and append a new line.
        candidates = [
            f"[name='{field_name}']",
            f"#{field_name}",
            f"#sys_display\\.{field_name}",
            f"[name='sys_display.{field_name}']",
        ]
        target = None
        for sel in candidates:
            loc = scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if loc.is_visible() and loc.is_editable():
                    target = loc
                    break
            except Exception:
                continue

        if target is None:
            raise RuntimeError(f"Field not found or not editable: {field_name}")

        current = target.input_value()
        to_add = field_value if field_value.strip() else datetime.now().strftime("%d.%m.%Y")
        new_value = (current + "\n" if current else "") + to_add
        target.click()
        target.fill(new_value)

        page.wait_for_timeout(700)
        return safe_page_title(page), page.url

    return with_browser(_run)


def set_assigned_to_reference(scope, email: str, gpid: str = ""):
    def lookup(field, value):
        return scope.evaluate(
        """({field, value}) => new Promise((resolve) => {
            let done = false;
            const finish = (result) => {
                if (done) return;
                done = true;
                clearTimeout(timer);
                resolve(result);
            };
            const timer = setTimeout(() => finish({error: 'User lookup timed out'}), 15000);
            try {
                if (typeof GlideRecord === 'undefined' || typeof g_form === 'undefined') {
                    finish({error: 'ServiceNow reference lookup is unavailable'});
                    return;
                }
                const users = new GlideRecord('sys_user');
                users.addQuery(field, value);
                users.addQuery('active', true);
                users.query((records) => {
                    try {
                        const matches = [];
                        while (records.next()) {
                            const id = String(records.getValue('sys_id') || '');
                            const name = String(records.getValue('name') || '');
                            const actual = String(records.getValue(field) || '').trim();
                            if (actual.toLowerCase() === value.toLowerCase()) matches.push({id, name});
                        }
                        if (matches.length !== 1 || !/^[a-f0-9]{32}$/i.test(matches[0].id)) {
                            finish({error: 'Expected one active user for ' + field + '; found ' + matches.length});
                            return;
                        }
                        const user = matches[0];
                        finish(user);
                    } catch (error) { finish({error: String(error)}); }
                });
            } catch (error) { finish({error: String(error)}); }
        })""",
        {"field": field, "value": value.strip()},
        )
    result = lookup("email", email) if email.strip() else {"error": "Email is empty"}
    if result.get("error") and gpid.strip():
        if not re.fullmatch(r"\d+", gpid.strip()):
            raise RuntimeError("Assigned to GPID fallback rejected: GPID must contain digits only.")
        # GPID may be stored as the login ID or employee number. Compare exactly.
        matches = {}
        errors = []
        for field in ("user_name", "employee_number"):
            candidate = lookup(field, gpid)
            if candidate.get("error"):
                errors.append(candidate["error"])
            else:
                matches[candidate["id"]] = candidate
        if len(matches) == 1 and all(error.endswith("found 0") for error in errors):
            result = next(iter(matches.values()))
        else:
            result = {"error": "GPID fallback did not find one unambiguous active user. " + "; ".join(errors)}
    if result.get("error"):
        raise RuntimeError(f"Assigned to reference lookup failed for '{email}' (GPID: {gpid or 'not provided'}): {result['error']}")
    scope.evaluate("""(user) => g_form.setValue('assigned_to', user.id, user.name)""", result)
    scope.wait_for_function(
        """(user) => {
            const display = document.getElementById('sys_display.alm_hardware.assigned_to');
            const hidden = document.getElementById('alm_hardware.assigned_to');
            return typeof g_form !== 'undefined'
                && g_form.getValue('assigned_to') === user.id
                && hidden && hidden.value === user.id
                && display && display.value === user.name
                && display.getAttribute('aria-invalid') !== 'true';
        }""",
        arg=result,
        timeout=10000,
    )


def set_field_in_record_no_save(instance: str, asset_tag: str, field_name: str, field_value: str, gpid: str = ""):
    def _run(browser):
        page = find_snow_page(browser)

        if "alm_hardware.do?sys_id=" not in (page.url or ""):
            page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1200)
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            loc = scope.locator(f"a.linked:has-text('{asset_tag}')").first
            if loc.count() == 0:
                loc = scope.locator(f"table tbody tr td a:has-text('{asset_tag}')").first
            if loc.count() == 0 and asset_tag.startswith("PF"):
                loc = scope.locator(f"a.linked:has-text('GB{asset_tag}')").first
            if loc.count() == 0:
                raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
            loc.click()
            page.wait_for_timeout(2000)

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page

        if field_name == "alm_hardware.assigned_to" and (field_value.strip() or gpid.strip()):
            set_assigned_to_reference(scope, field_value, gpid=gpid)
            return safe_page_title(page), page.url

        ok = set_field_value(scope, field_name, field_value)
        if not ok:
            raise RuntimeError(f"Field not found or not editable: {field_name}")

        page.wait_for_timeout(700)
        return safe_page_title(page), page.url

    return with_browser(_run)


def get_field_in_record_text(instance: str, asset_tag: str, field_name: str) -> str:
    def _run(browser):
        page = find_snow_page(browser)

        if "alm_hardware.do?sys_id=" not in (page.url or ""):
            page.goto(list_url(instance, asset_tag), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1200)
            frame = page.frame(name="gsft_main")
            scope = frame if frame else page
            loc = scope.locator(f"a.linked:has-text('{asset_tag}')").first
            if loc.count() == 0:
                loc = scope.locator(f"table tbody tr td a:has-text('{asset_tag}')").first
            if loc.count() == 0 and asset_tag.startswith("PF"):
                loc = scope.locator(f"a.linked:has-text('GB{asset_tag}')").first
            if loc.count() == 0:
                raise RuntimeError(f"Asset tag '{asset_tag}' record not found.")
            loc.click()
            page.wait_for_timeout(2000)

        frame = page.frame(name="gsft_main")
        scope = frame if frame else page

        candidates = [
            f"[name='{field_name}']",
            f"#{field_name}",
            f"#sys_display\\.{field_name}",
            f"[name='sys_display.{field_name}']",
        ]
        for sel in candidates:
            loc = scope.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                if not loc.is_visible():
                    continue
                tag = ((loc.evaluate("el => el.tagName") or "")).lower()
                if tag in ("input", "textarea", "select"):
                    if tag == "select":
                        return (loc.locator("option:checked").inner_text() or "").strip()
                    return (loc.input_value() or "").strip()
                return (loc.inner_text() or "").strip()
            except Exception:
                continue
        return ""

    return with_browser(_run)


class App:
    def __init__(self, root: tk.Tk):
        load_runtime_settings()
        self.root = root
        self.root.title(f"ServiceNow Asset Helper ({APP_VERSION})")
        height = min(890, max(400, self.root.winfo_screenheight() - 120))
        self.root.geometry(f"900x{height}")
        self._return_ticket_cache = ReturnTicketSessionCache()
        self._return_cache_window = None

        self.instance_var = tk.StringVar(value=CURRENT_INSTANCE_URL)
        self.asset_var = tk.StringVar(value="PF50MNR5")
        self.assigned_to_user_var = tk.StringVar(value="")
        self.substate_choice_var = tk.StringVar(value="Pending disposal")
        self.excel_sheet_choice_var = tk.StringVar(value="Black Cupboard (Good Equipment)")
        self.settings_excel_sheet_vars = {
            choice: tk.StringVar(value=name)
            for choice, name in EXCEL_TARGET_SHEETS.items()
        }
        self.last_model_var = tk.StringVar(value="-")
        self.last_returned_user_var = tk.StringVar(value="")
        self.new_start_serial_var = tk.StringVar(value="")
        self.new_start_ticket_var = tk.StringVar(value="")
        self.new_start_ups_number_var = tk.StringVar(value="")
        self.send_workflow_email_var = tk.BooleanVar(value=True)
        self.walkup_name_var = tk.StringVar(value="")
        self.walkup_description_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="Ready.")
        self.settings_excel_link_var = tk.StringVar(value=CURRENT_BUILD_ROOM_STOCK_URL)
        self.settings_walkup_excel_link_var = tk.StringVar(value=CURRENT_WALKUP_EXCEL_URL)
        self.settings_walkup_excel_sheet_var = tk.StringVar(value=CURRENT_WALKUP_EXCEL_SHEET)
        self.settings_inc_create_link_var = tk.StringVar(value=CURRENT_INC_CREATE_URL)
        self.settings_instance_url_var = tk.StringVar(value=CURRENT_INSTANCE_URL)
        self.settings_snow_link_var = tk.StringVar(value=CURRENT_HARDWARE_HOME_URL)
        self.settings_hardware_location_var = tk.StringVar(value=CURRENT_HARDWARE_LOCATION)
        self.settings_my_task_link_var = tk.StringVar(value=CURRENT_MY_TASK_LIST_URL)
        self.settings_comment_text_var = tk.StringVar(value=CURRENT_COMMENT_TEXT)
        self.settings_new_starter_comment_text_var = tk.StringVar(value=CURRENT_NEW_STARTER_COMMENT_TEXT)
        self.settings_new_starter_refresh_check_text_var = tk.StringVar(value=CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT)
        self.settings_return_excel_note_var = tk.StringVar(value=CURRENT_RETURN_EXCEL_NOTE)
        self.settings_new_kit_issued_by_var = tk.StringVar(value=CURRENT_NEW_KIT_ISSUED_BY)
        self.option_clear_return_assigned_to_var = tk.BooleanVar(value=CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO)
        self.option_update_return_comments_var = tk.BooleanVar(value=CURRENT_OPTION_UPDATE_RETURN_COMMENTS)
        self.option_update_return_location_var = tk.BooleanVar(value=CURRENT_OPTION_UPDATE_RETURN_LOCATION)
        self.option_update_return_state_var = tk.BooleanVar(value=CURRENT_OPTION_UPDATE_RETURN_STATE)
        self.option_update_return_substate_var = tk.BooleanVar(value=CURRENT_OPTION_UPDATE_RETURN_SUBSTATE)
        self.option_auto_return_update_excel_var = tk.BooleanVar(value=CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL)
        self.option_new_starter_write_work_notes_var = tk.BooleanVar(value=CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES)
        self.option_new_starter_update_ticket_var = tk.BooleanVar(value=CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET)
        self.option_new_starter_update_new_kit_excel_var = tk.BooleanVar(value=CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL)
        self.option_new_starter_set_state_in_use_var = tk.BooleanVar(value=CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE)
        self.option_new_starter_set_assigned_to_var = tk.BooleanVar(value=CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO)
        self.option_new_starter_set_deployment_locale_var = tk.BooleanVar(value=CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE)
        self.option_new_starter_write_asset_comments_var = tk.BooleanVar(value=CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS)

        self.build_top_bar()
        self.build_ui()
        self.on_substate_changed()
        self._ui_queue = queue.Queue()
        self.root.report_callback_exception = self._report_ui_error
        self._action_context = threading.local()
        self._active_actions = set()
        self._background_variables = []
        for name, value in list(vars(self).items()):
            if isinstance(value, tk.Variable):
                proxy = BackgroundVariable(self, value)
                setattr(self, name, proxy)
                self._background_variables.append(proxy)
            elif isinstance(value, dict):
                for key, variable in list(value.items()):
                    if isinstance(variable, tk.Variable):
                        proxy = BackgroundVariable(self, variable)
                        value[key] = proxy
                        self._background_variables.append(proxy)
        self.root.after(50, self._drain_ui_queue)

    def _drain_ui_queue(self):
        for _ in range(100):
            try:
                callback = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            callback()
        self.root.after(50, self._drain_ui_queue)

    def build_top_bar(self):
        menubar = tk.Menu(self.root)
        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Open Settings", command=self.open_settings_dialog)
        settings_menu.add_command(
            label="Open Return stock update Option",
            command=self.open_option_dialog,
        )
        settings_menu.add_command(
            label="Open New Starter Option",
            command=self.open_new_starter_option_dialog,
        )
        menubar.add_cascade(label="Settings", menu=settings_menu)
        input_menu = tk.Menu(menubar, tearoff=0)
        input_menu.add_command(label="Open Input", command=self.open_input_dialog)
        menubar.add_cascade(label="Input", menu=input_menu)
        email_menu = tk.Menu(menubar, tearoff=0)
        email_menu.add_command(label="Refresh: Collection", command=lambda: self.open_email_template("collection"))
        email_menu.add_command(label="Refresh: UPS Delivery", command=lambda: self.open_email_template("delivery"))
        email_menu.add_command(label="New Start: Collection", command=lambda: self.open_new_start_email_template(False))
        email_menu.add_command(label="New Start: UPS Delivery", command=lambda: self.open_new_start_email_template(True))
        email_menu.add_separator()
        email_menu.add_command(label="Strike 0 (content pending)", state="disabled")
        for kind in STRIKE_TEMPLATES:
            email_menu.add_command(label=kind, command=lambda selected=kind: self.open_email_template(selected))
        email_menu.add_separator()
        email_menu.add_command(label="Offboarding Process", command=self.open_offboarding_email_template)
        menubar.add_cascade(label="Email Templates", menu=email_menu)
        reference_menu = tk.Menu(menubar, tearoff=0)
        reference_menu.add_command(
            label="Deployment Locale 對應表",
            command=self.open_deployment_locale_reference_dialog,
        )
        reference_menu.add_command(
            label="Common Location 對應表",
            command=self.open_common_location_reference_dialog,
        )
        menubar.add_cascade(label="對應表", menu=reference_menu)
        admin_menu = tk.Menu(menubar, tearoff=0)
        system_dir = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
        admin_tools = (
            ("CM Remote Control", r"C:\Program Files\CMRemoteControl\CmRcViewer.exe", ""),
            ("Remote Desktop", str(system_dir / "mstsc.exe"), ""),
            ("Computer Management", str(system_dir / "mmc.exe"), '"' + str(system_dir / "compmgmt.msc") + '"'),
            ("Active Directory Users and Computers", str(system_dir / "mmc.exe"), '"' + str(system_dir / "dsa.msc") + '"'),
        )
        for label, executable, arguments in admin_tools:
            admin_menu.add_command(label=label,
                command=lambda name=label, exe=executable, args=arguments: self.launch_admin_tool(name, exe, args))
        menubar.add_cascade(label="Admin Tools", menu=admin_menu)
        menubar.add_command(label="Return Ticket List", command=self.open_return_ticket_cache)
        menubar.add_command(label="Clear Inputs", command=self.clear_main_inputs)
        self.root.config(menu=menubar)

    def clear_main_inputs(self):
        def clear_entries(parent):
            for widget in parent.winfo_children():
                if isinstance(widget, tk.Toplevel):
                    continue
                if isinstance(widget, (tk.Entry, ttk.Entry)) and not isinstance(widget, ttk.Combobox):
                    variable = str(widget.cget("textvariable"))
                    if variable and variable == str(self.instance_var):
                        continue
                    if variable:
                        self.root.setvar(variable, "")
                    elif str(widget.cget("state")) == "normal":
                        widget.delete(0, "end")
                else:
                    clear_entries(widget)
        clear_entries(self.root)
        self.append("Main input fields cleared.")

    def _return_cache_source(self, instance=None):
        return ((instance or self.instance_var.get()).strip().rstrip("/"), RETURN_TICKET_FILTER)

    def _get_return_ticket_cache(self, instance, force=False):
        return self._return_ticket_cache.get_or_load(
            self._return_cache_source(instance),
            lambda: read_return_ticket_session_rows_rest(instance), force=force,
        )

    def _return_cache_summary(self, snapshot):
        if snapshot is None:
            return "Not loaded | Session memory only; cleared when Helper closes."
        rows = snapshot["rows"]
        stamp = datetime.fromtimestamp(snapshot["updated_at"]).strftime("%d/%m/%Y %H:%M:%S")
        missing = sum(not row["serial"] for row in rows)
        age = time.time() - snapshot["updated_at"]
        stale = " | Older than 30 minutes - refresh recommended" if age > 1800 else ""
        return f"Last updated: {stamp} | Records: {len(rows)} | Serial unavailable: {missing}{stale} | Session memory only"

    def _build_return_cache_table(self, parent):
        box = ttk.Frame(parent)
        box.pack(fill="both", expand=True, padx=12, pady=8)
        columns = ("number", "assigned_to", "serial", "requested_for")
        table = ttk.Treeview(box, columns=columns, show="headings")
        for key, label in zip(columns, ("Ticket Number", "Assigned to", "Old Serial Number", "Requested for")):
            table.heading(key, text=label)
            table.column(key, width=190)
        scroll = ttk.Scrollbar(box, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(fill="both", expand=True)
        return table

    def open_return_ticket_cache(self):
        win = self._return_cache_window
        if win is not None and win.winfo_exists():
            win.lift()
            self._paint_return_ticket_cache()
            return
        win = tk.Toplevel(self.root)
        self._return_cache_window = win
        win.title("Return Ticket List - Session Cache (Read Only)")
        win.geometry("850x550")
        win.transient(self.root)
        ttk.Label(win, text="UK Field Support | Active Year Refresh tickets | All assignees | Read only").pack(anchor="w", padx=12, pady=8)
        self._return_cache_label = ttk.Label(win, wraplength=810)
        self._return_cache_label.pack(anchor="w", padx=12)
        self._return_cache_table = self._build_return_cache_table(win)
        self._return_cache_refresh_button = ttk.Button(win, text="Refresh List", command=self.on_refresh_return_ticket_cache)
        self._return_cache_refresh_button.pack(anchor="e", padx=12, pady=(0, 12))
        self._paint_return_ticket_cache()
        if self._return_ticket_cache.snapshot(self._return_cache_source()) is None:
            self.on_refresh_return_ticket_cache()

    def _paint_return_ticket_cache(self):
        if self._return_cache_window is None or not self._return_cache_window.winfo_exists():
            return
        snapshot = self._return_ticket_cache.snapshot(self._return_cache_source())
        self._return_cache_label.configure(text=self._return_cache_summary(snapshot))
        table = self._return_cache_table
        children = table.get_children()
        if children:
            table.delete(*children)
        for row in snapshot["rows"] if snapshot else []:
            table.insert("", "end", values=tuple(row[key] or "(unavailable)" for key in ReturnTicketSessionCache.fields))

    def on_refresh_return_ticket_cache(self):
        self.run_action("Refreshing session Return Ticket List (REST GET only)...", self._refresh_return_ticket_cache)

    def _refresh_return_ticket_cache(self):
        started = time.monotonic()
        self._ui_queue.put(lambda: self._set_return_cache_refresh_enabled(False))
        try:
            snapshot = self._get_return_ticket_cache(self.instance_var.get().strip(), force=True)
            self.append(f"Return Ticket List refreshed: {len(snapshot['rows'])} records ({time.monotonic() - started:.1f}s). Stored in session memory only.")
        finally:
            self._ui_queue.put(self._paint_return_ticket_cache)
            self._ui_queue.put(lambda: self._set_return_cache_refresh_enabled(True))

    def _set_return_cache_refresh_enabled(self, enabled):
        if self._return_cache_window is not None and self._return_cache_window.winfo_exists():
            self._return_cache_refresh_button.configure(state="normal" if enabled else "disabled")

    def open_new_start_email_template(self, shipping: bool):
        win = tk.Toplevel(self.root)
        win.title("New Start: UPS Delivery" if shipping else "New Start: Collection")
        win.geometry("820x760")
        win.transient(self.root)
        win.columnconfigure(1, weight=1)
        win.rowconfigure(8, weight=1)
        details = getattr(self, "last_new_start_email_details", {})
        recipient = tk.StringVar(value=details.get("email", ""))
        manager = tk.StringVar(value=details.get("manager", ""))
        ticket = tk.StringVar(value=self.new_start_ticket_var.get())
        first = tk.StringVar()
        full = tk.StringVar()
        site = tk.StringVar(value=details.get("site_location", "") if shipping else private_value('servicenow_asset_ui_py_5495_1a97cdec', '[Configure local site]'))
        subject = tk.StringVar()
        for row, (label, variable) in enumerate((
            ("To", recipient), ("CC - Requestor manager", manager), ("Ticket number", ticket),
            ("User first name", first), ("User full name", full),
            ("Site Location of User", site), ("Subject", subject),
        )):
            ttk.Label(win, text=label).grid(row=row, column=0, sticky="w", padx=12, pady=5)
            ttk.Entry(win, textvariable=variable).grid(row=row, column=1, sticky="we", padx=12, pady=5)
        ttk.Label(win, text="Content is editable. Preview / Refresh regenerates subject and content.").grid(
            row=7, column=0, columnspan=2, sticky="w", padx=12, pady=5
        )
        body = tk.Text(win, wrap="word", padx=10, pady=10)
        body.grid(row=8, column=0, columnspan=2, sticky="nsew", padx=12, pady=8)
        def preview():
            subject.set(f"{ticket.get().strip() or '{ticket number}'} - New Machine Standard request [{full.get().strip() or '{user full name}'}]")
            body.delete("1.0", "end")
            body.insert("1.0", new_start_email_body(
                first.get().strip() or "{user first name}", full.get().strip() or "{user full name}",
                site.get().strip() or "{Site Location of User}",
                shipping=shipping,
                manager_first_name=manager.get().strip().split()[0] if manager.get().strip() else "{Requestor manager first name}",
            ))
        def draft():
            text = body.get("1.0", "end-1c")
            if not recipient.get().strip() or not manager.get().strip() or not subject.get().strip() or any(
                token in text + subject.get() for token in ("{ticket number}", "{user full name}", "{user first name}", "{Requestor manager first name}", "{Site Location of User}")
            ):
                self.append("ERROR: Complete recipient, Requestor manager, ticket, name and site before opening draft.")
                return
            values = (recipient.get().strip(), subject.get().strip(), text)
            cc_value = manager.get().strip()
            def create_new_start_draft():
                open_outlook_draft(*values, cc=cc_value)
                self.append("New Start Outlook draft opened with Requestor manager in CC.")
            self.run_action("Opening New Start email draft...", create_new_start_draft)
        buttons = ttk.Frame(win)
        buttons.grid(row=9, column=0, columnspan=2, sticky="e", padx=12, pady=10)
        ttk.Button(buttons, text="Preview / Refresh", command=preview).pack(side="left", padx=6)
        ttk.Button(buttons, text="Open Outlook Draft", command=draft).pack(side="left", padx=6)
        ttk.Button(buttons, text="Close", command=win.destroy).pack(side="left", padx=6)
        preview()

    def open_offboarding_email_template(self):
        win = tk.Toplevel(self.root)
        win.title("Offboarding Process")
        win.geometry("860x820")
        win.transient(self.root)
        win.columnconfigure(1, weight=1)
        win.rowconfigure(8, weight=1)
        recipient = tk.StringVar()
        cc = tk.StringVar()
        leaver = tk.StringVar()
        leave_date = tk.StringVar()
        manager = tk.StringVar()
        subject = tk.StringVar(value=OFFBOARDING_SUBJECT)
        for row, (label, variable) in enumerate((
            ("To", recipient), ("CC (separate addresses with ;)", cc), ("Leaver Name", leaver),
            ("Leave date (e.g. 23 December 2026)", leave_date), ("Line Manager", manager), ("Subject", subject),
        )):
            ttk.Label(win, text=label).grid(row=row, column=0, sticky="w", padx=12, pady=5)
            ttk.Entry(win, textvariable=variable).grid(row=row, column=1, sticky="we", padx=12, pady=5)
        ttk.Label(win, text="Equipment (one item per line)").grid(row=6, column=0, sticky="nw", padx=12, pady=5)
        equipment = tk.Text(win, height=4, wrap="none")
        equipment.grid(row=6, column=1, sticky="we", padx=12, pady=5)
        ttk.Label(win, text="Content is editable. Preview / Refresh regenerates content from the fields above.").grid(
            row=7, column=0, columnspan=2, sticky="w", padx=12, pady=5
        )
        body = tk.Text(win, wrap="word", padx=10, pady=10)
        body.grid(row=8, column=0, columnspan=2, sticky="nsew", padx=12, pady=8)
        placeholders = ("[Leaver Name]", "[Leave Date]", "[Line Manager]", "[Equipment]")
        def preview():
            body.delete("1.0", "end")
            body.insert("1.0", offboarding_email_body(
                leaver.get().strip() or "[Leaver Name]",
                leave_date.get().strip() or "[Leave Date]",
                equipment.get("1.0", "end-1c").splitlines(),
                manager.get().strip() or "[Line Manager]",
            ))
        def draft():
            text = body.get("1.0", "end-1c")
            if not recipient.get().strip() or not subject.get().strip() or not text.strip() or any(token in text for token in placeholders):
                self.append("ERROR: Fill To, Leaver Name, Leave date, Line Manager and Equipment before opening draft.")
                return
            values = (recipient.get().strip(), subject.get().strip(), text)
            cc_value = cc.get().strip()
            def create_offboarding_draft():
                open_outlook_draft(*values, cc=cc_value)
                self.append("Offboarding Outlook draft opened. Review and send in Outlook.")
            self.run_action("Opening Offboarding email draft...", create_offboarding_draft)
        buttons = ttk.Frame(win)
        buttons.grid(row=9, column=0, columnspan=2, sticky="e", padx=12, pady=10)
        ttk.Button(buttons, text="Preview / Refresh", command=preview).pack(side="left", padx=6)
        ttk.Button(buttons, text="Open Outlook Draft", command=draft).pack(side="left", padx=6)
        ttk.Button(buttons, text="Close", command=win.destroy).pack(side="left", padx=6)
        preview()

    def open_email_template(self, kind: str):
        is_strike = kind in STRIKE_TEMPLATES
        win = tk.Toplevel(self.root)
        win.title(kind if is_strike else "Refresh: Collection" if kind == "collection" else "Refresh: UPS Delivery")
        win.geometry("820x720")
        win.transient(self.root)
        win.columnconfigure(1, weight=1)
        win.rowconfigure(4, weight=1)
        recipient = tk.StringVar()
        cc = tk.StringVar()
        first_name = tk.StringVar()
        site = tk.StringVar()
        subject = tk.StringVar(value=STRIKE_SUBJECTS[kind] if is_strike else f"Laptop refresh - ready for collection - {self.new_start_ticket_var.get().strip() or '{ticket number}'}" if kind == "collection" else "Laptop refresh - UPS delivery")
        for row, (label, variable) in enumerate((("To", recipient), ("First name", first_name), ("Return Deadline" if is_strike else "Site", site), ("Subject", subject))):
            ttk.Label(win, text=label).grid(row=row, column=0, padx=12, pady=6, sticky="w")
            entry = ttk.Entry(win, textvariable=variable)
            entry.grid(row=row, column=1, padx=12, pady=6, sticky="we")
            if (row == 2 and kind == "collection") or (row == 1 and is_strike):
                entry.configure(state="disabled")
        body = tk.Text(win, wrap="word", padx=10, pady=10)
        ttk.Label(win, text="CC (separate addresses with ;)").grid(row=6, column=0, padx=12, pady=6, sticky="w")
        ttk.Entry(win, textvariable=cc).grid(row=6, column=1, padx=12, pady=6, sticky="we")
        body.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=12, pady=8)
        def preview():
            body.delete("1.0", "end")
            text = strike_email_body(kind, site.get().strip() or "[Date]") if is_strike else refresh_email_body(kind, first_name.get().strip() or "{user_first}", site.get().strip() or "{site}")
            body.insert("1.0", text)
        def draft():
            text = body.get("1.0", "end-1c")
            if not recipient.get().strip() or not subject.get().strip() or "{ticket number}" in subject.get() or not text.strip() or "{user_first}" in text or "{site}" in text or (is_strike and "[Date]" in text):
                self.append("ERROR: Fill recipient, subject and template placeholders before opening draft.")
                return
            values = (recipient.get().strip(), subject.get().strip(), text)
            cc_value = cc.get().strip()
            def create_email_draft():
                open_outlook_draft(*values, cc=cc_value, high_importance=is_strike)
                self.append("Outlook draft opened. Review and send in Outlook.")
            self.run_action("Opening Outlook draft...", create_email_draft)
        buttons = ttk.Frame(win)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", padx=12, pady=10)
        ttk.Button(buttons, text="Preview / Refresh", command=preview).pack(side="left", padx=6)
        ttk.Button(buttons, text="Open Outlook Draft", command=draft).pack(side="left", padx=6)
        ttk.Button(buttons, text="Close", command=win.destroy).pack(side="left", padx=6)
        preview()

    def build_ui(self):
        pad = {"padx": 10, "pady": 8}
        container = ttk.Frame(self.root)
        container.pack(fill="both", expand=True)
        self._main_container = container
        self.main_canvas = tk.Canvas(container, highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.main_canvas.yview)
        self.main_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.main_canvas.pack(side="left", fill="both", expand=True)
        frame = ttk.Frame(self.main_canvas)
        content = self.main_canvas.create_window((0, 0), window=frame, anchor="nw")

        def resize_content(event=None):
            self.main_canvas.itemconfigure(
                content, width=self.main_canvas.winfo_width(),
                height=max(frame.winfo_reqheight(), self.main_canvas.winfo_height()),
            )
            self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all"))
        frame.bind("<Configure>", resize_content)
        self.main_canvas.bind("<Configure>", resize_content)

        def scroll_main(event):
            # Keep text logs and dropdowns in control of their own wheel events.
            if event.widget.winfo_toplevel() != self.root or isinstance(event.widget, (tk.Text, ttk.Combobox)):
                return
            if frame.winfo_reqheight() > self.main_canvas.winfo_height() and event.delta:
                steps = max(1, abs(event.delta) // 120)
                self.main_canvas.yview_scroll(-steps if event.delta > 0 else steps, "units")
                return "break"
        self.root.bind("<MouseWheel>", scroll_main, add="+")

        search_box = ttk.LabelFrame(frame, text="Search")
        search_box.grid(row=0, column=0, columnspan=4, sticky="we", padx=10, pady=(10, 6))
        search_box.columnconfigure(1, weight=1)
        search_box.columnconfigure(3, weight=1)

        ttk.Label(search_box, text="Asset Tag").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(search_box, textvariable=self.asset_var, width=30).grid(row=0, column=1, sticky="we", **pad)
        ttk.Label(search_box, text="Assigned To").grid(row=0, column=2, sticky="w", **pad)
        ttk.Entry(search_box, textvariable=self.assigned_to_user_var, width=35).grid(row=0, column=3, sticky="we", **pad)

        ttk.Button(search_box, text="Check CDP", command=self.on_check_cdp).grid(row=1, column=0, sticky="we", **pad)
        tk.Button(
            search_box,
            text="Start Edge CDP",
            command=self.on_start_cdp,
            bg="#1f6feb",
            fg="white",
            activebackground="#1757b3",
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
        ).grid(row=1, column=1, sticky="we", **pad)
        ttk.Button(search_box, text="Search by User OR Tag", command=self.on_search_user_tag).grid(row=1, column=2, sticky="we", **pad)
        ttk.Button(search_box, text="Open Record", command=self.on_open_record).grid(row=1, column=3, sticky="we", **pad)

        excel_box = ttk.LabelFrame(frame, text="Excel Update")
        excel_box.grid(row=2, column=0, columnspan=4, sticky="we", padx=10, pady=6)
        excel_box.columnconfigure(0, weight=1)
        excel_box.columnconfigure(1, weight=1)
        excel_box.columnconfigure(2, weight=1)
        excel_box.columnconfigure(3, weight=1)

        ttk.Radiobutton(
            excel_box,
            text="Black",
            variable=self.excel_sheet_choice_var,
            value="Black Cupboard (Good Equipment)",
        ).grid(row=0, column=0, sticky="w", padx=10, pady=6)
        ttk.Radiobutton(
            excel_box,
            text="White",
            variable=self.excel_sheet_choice_var,
            value="White Cupboard (Scrap Machines)",
        ).grid(row=0, column=1, sticky="w", padx=10, pady=6)
        ttk.Radiobutton(
            excel_box,
            text="Shelf (Scrap Desktop)",
            variable=self.excel_sheet_choice_var,
            value="Shelf (Scrap Desktop)",
        ).grid(row=0, column=2, sticky="w", padx=10, pady=6)
        ttk.Button(excel_box, text="Update Excel", command=self.on_excel_testing).grid(row=0, column=3, sticky="e", padx=10, pady=6)

        return_actions = ttk.Frame(frame)
        return_actions.grid(row=3, column=0, columnspan=4, pady=(2, 8))
        tk.Button(
            return_actions,
            text="Return stock update final",
            command=self.on_apply_combo_save,
            width=24,
            bg="#1f6feb",
            fg="white",
            activebackground="#1757b3",
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=8,
            pady=5,
        ).pack(ipady=6)

        new_start_box = ttk.LabelFrame(frame, text="New Starter")
        new_start_box.grid(row=4, column=0, columnspan=4, sticky="we", padx=10, pady=6)
        new_start_box.columnconfigure(1, weight=1)
        new_start_box.columnconfigure(3, weight=1)

        ttk.Label(new_start_box, text="Serial Number").grid(row=0, column=0, sticky="w", padx=10, pady=6)
        ttk.Entry(new_start_box, textvariable=self.new_start_serial_var, width=30).grid(
            row=0, column=1, sticky="we", padx=10, pady=6
        )
        ttk.Label(new_start_box, text="Ticket Num").grid(row=0, column=2, sticky="w", padx=10, pady=6)
        ttk.Entry(new_start_box, textvariable=self.new_start_ticket_var, width=30).grid(
            row=0, column=3, sticky="we", padx=10, pady=6
        )
        starter_actions = ttk.Frame(new_start_box)
        starter_actions.grid(row=2, column=2, sticky="e", padx=10, pady=6)
        tk.Button(
            starter_actions,
            text="New Starter",
            command=self.on_new_start,
            bg="#1f6feb",
            fg="white",
            activebackground="#1757b3",
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            starter_actions,
            text="Refresh",
            command=self.on_refresh,
            bg="#1f6feb",
            fg="white",
            activebackground="#1757b3",
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
        ).pack(side="left")
        ttk.Button(new_start_box, text="Test Rset API", command=self.on_test_rest_api).grid(
            row=2, column=3, sticky="e", padx=10, pady=6
        )
        email_actions = ttk.Frame(new_start_box)
        email_actions.grid(
            row=2, column=0, columnspan=2, sticky="w", padx=10, pady=6
        )
        ttk.Button(email_actions, text="Check Email", command=self.on_check_email).pack(side="left")
        ttk.Checkbutton(email_actions, text="Send Email (Refresh / New Starter)",
                        variable=self.send_workflow_email_var).pack(side="left", padx=(10, 0))
        ttk.Button(new_start_box, text="Check device list", command=self.on_check_refresh_list).grid(
            row=3, column=0, columnspan=2, sticky="w", padx=10, pady=6
        )
        ttk.Label(new_start_box, text="UPS number").grid(row=1, column=0, sticky="w", padx=10, pady=6)
        ttk.Entry(new_start_box, textvariable=self.new_start_ups_number_var).grid(
            row=1, column=1, sticky="we", padx=10, pady=6
        )

        walkup_box = ttk.LabelFrame(frame, text="Walk-up Update")
        walkup_box.grid(row=5, column=0, columnspan=4, sticky="we", padx=10, pady=6)
        walkup_box.columnconfigure(1, weight=1)
        walkup_box.columnconfigure(3, weight=1)

        ttk.Label(walkup_box, text="Name").grid(row=0, column=0, sticky="w", padx=10, pady=6)
        ttk.Entry(walkup_box, textvariable=self.walkup_name_var, width=30).grid(
            row=0, column=1, sticky="we", padx=10, pady=6
        )
        ttk.Label(walkup_box, text="Descriptions").grid(row=0, column=2, sticky="w", padx=10, pady=6)
        ttk.Entry(walkup_box, textvariable=self.walkup_description_var, width=30).grid(
            row=0, column=3, sticky="we", padx=10, pady=6
        )
        tk.Button(
            walkup_box,
            text="Walk-up Update",
            command=self.on_walkup_update,
            bg="#1f6feb",
            fg="white",
            activebackground="#1757b3",
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
        ).grid(
            row=1, column=0, sticky="we", padx=10, pady=6
        )
        tk.Button(
            walkup_box,
            text="INC Create",
            command=self.on_inc_create,
            bg="#1f6feb",
            fg="white",
            activebackground="#1757b3",
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
        ).grid(
            row=1, column=1, sticky="we", padx=10, pady=6
        )
        tk.Button(
            walkup_box,
            text="Walk-up & INC",
            command=self.on_walkup_and_inc,
            bg="#1f6feb",
            fg="white",
            activebackground="#1757b3",
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
        ).grid(
            row=1, column=2, columnspan=2, sticky="we", padx=10, pady=6
        )

        open_excel_box = ttk.LabelFrame(frame, text="Open Excel")
        open_excel_box.grid(row=6, column=0, columnspan=4, sticky="we", padx=10, pady=6)
        open_excel_box.columnconfigure(0, weight=1)
        open_excel_box.columnconfigure(1, weight=1)
        tk.Button(open_excel_box, text="Walk-up", command=self.on_open_walkup_excel,
                  bg="#238636", fg="white", activebackground="#196c2e", activeforeground="white",
                  relief="flat", bd=0, padx=12, pady=6).grid(
            row=0, column=0, sticky="we", padx=10, pady=6
        )
        tk.Button(open_excel_box, text="Build room", command=self.on_open_build_room_excel,
                  bg="#238636", fg="white", activebackground="#196c2e", activeforeground="white",
                  relief="flat", bd=0, padx=12, pady=6).grid(
            row=0, column=1, sticky="we", padx=10, pady=6
        )

        update_box = ttk.LabelFrame(frame, text="Update")
        update_box.grid(row=1, column=0, columnspan=4, sticky="we", padx=10, pady=6)
        update_box.columnconfigure(0, weight=1)
        update_box.columnconfigure(1, weight=1)
        update_box.columnconfigure(2, weight=1)
        update_box.columnconfigure(3, weight=1)

        ttk.Label(update_box, text="Substate").grid(row=0, column=0, sticky="w", padx=10, pady=6)
        ttk.Radiobutton(
            update_box,
            text="Available",
            variable=self.substate_choice_var,
            value="Available",
            command=self.on_substate_changed,
        ).grid(
            row=0, column=1, sticky="w", padx=10, pady=6
        )
        ttk.Radiobutton(
            update_box,
            text="Pending disposal",
            variable=self.substate_choice_var,
            value="Pending disposal",
            command=self.on_substate_changed,
        ).grid(
            row=0, column=2, sticky="w", padx=10, pady=6
        )
        ttk.Button(update_box, text="stock return (No Save, No Excel)", command=self.on_apply_combo_no_save).grid(
            row=0, column=3, sticky="e", padx=10, pady=6
        )
        ttk.Label(update_box, text="Model (last update)").grid(row=1, column=0, sticky="w", padx=10, pady=(0, 8))
        ttk.Entry(update_box, textvariable=self.last_model_var).grid(
            row=1, column=1, columnspan=2, sticky="we", padx=10, pady=(0, 8)
        )

        self.progress_box = ttk.LabelFrame(frame, text="Execution Progress")
        self.progress_box.grid(row=7, column=0, columnspan=4, sticky="we", padx=10, pady=6)
        self._progress_cards = {}
        ttk.Label(self.progress_box, text="New Starter / Refresh progress appears here.").pack(anchor="w", padx=8, pady=4)
        ttk.Label(frame, text="Status").grid(row=8, column=0, sticky="nw", **pad)
        self.status = tk.Text(frame, height=9, wrap="word")
        self.status.grid(row=8, column=1, columnspan=3, sticky="nsew", **pad)
        self.status.tag_configure("status_normal", foreground="black")
        self.status.tag_configure("status_error", foreground="red")
        self.status.insert("1.0", f"Ready. {APP_VERSION}\n", ("status_normal",))
        self.status.configure(state="disabled")

        frame.columnconfigure(0, weight=0)
        frame.columnconfigure(1, weight=1)
        frame.columnconfigure(2, weight=1)
        frame.columnconfigure(3, weight=1)
        frame.rowconfigure(8, weight=1)

    def _render_progress(self, key, title, states, message):
        if key not in self._progress_cards:
            card = ttk.LabelFrame(self.progress_box, text=title)
            card.pack(fill="x", padx=6, pady=4)
            labels = {}
            for index, name in enumerate(states):
                label = tk.Label(card, anchor="w", padx=6, pady=3)
                label.grid(row=index // 4, column=index % 4, sticky="we")
                card.columnconfigure(index % 4, weight=1)
                labels[name] = label
            summary = tk.Label(card, anchor="w", justify="left", wraplength=820)
            summary.grid(row=(len(states) + 3) // 4, column=0, columnspan=4, sticky="we", padx=6, pady=3)
            self._progress_cards[key] = (card, labels, summary)
        card, labels, summary = self._progress_cards[key]
        card.configure(text=title)
        styles = {
            "pending": ("\u25cb", "#777777"), "running": ("\u25cf", "#1769aa"),
            "done": ("\u2713", "#237a35"), "failed": ("\u2717", "#b3261e"),
            "skipped": ("-", "#777777"),
        }
        for name, state in states.items():
            marker, color = styles[state]
            labels[name].configure(text=f"{marker} {name}" + (" (skipped)" if state == "skipped" else ""),
                                   fg=color, bg="#e5f0fc" if state == "running" else self.root.cget("background"))
        summary.configure(text=message, fg="#b3261e" if message.startswith("Failed:") else "#237a35")

    def progress_step(self, name, state="running"):
        progress = getattr(self._action_context, "progress", None)
        if progress:
            progress.step(name, state)

    def launch_admin_tool(self, name: str, executable: str, arguments: str):
        if not Path(executable).is_file():
            self.append(f"ERROR: {name} executable not found: {executable}")
            return
        if arguments and not Path(arguments.strip('"')).is_file():
            self.append(f"ERROR: {name} is not installed. Install the relevant Windows administration tools (RSAT).")
            return
        shell_execute = ctypes.windll.shell32.ShellExecuteW
        shell_execute.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                                  ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
        shell_execute.restype = ctypes.c_void_p
        result = shell_execute(None, "runas", executable, arguments or None, str(Path(executable).parent), 1)
        if not result or result <= 32:
            self.append(f"ERROR: {name} admin launch cancelled or failed (code {result}).")
        else:
            self.append(f"Opened as administrator: {name}")

    def build_deployment_locale_reference_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        ttk.Label(parent, text="Deployment Locale 對應表").grid(row=0, column=0, sticky="w", padx=12, pady=(12, 6))

        tree = ttk.Treeview(parent, columns=("source", "target"), show="headings", height=18)
        tree.heading("source", text="Site / Function")
        tree.heading("target", text="Site Code")
        tree.column("source", width=420, anchor="w")
        tree.column("target", width=240, anchor="w")
        tree.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

        scroll = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        scroll.grid(row=1, column=1, sticky="ns", pady=(0, 12))
        tree.configure(yscrollcommand=scroll.set)

        for keys, deployment_locale in DEPLOYMENT_LOCALE_RULES:
            for raw_key in keys:
                label = re.sub(r"\s+", " ", (raw_key or "").strip())
                if not label:
                    continue
                tree.insert("", "end", values=(label, deployment_locale))

    def build_common_location_reference_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        ttk.Label(parent, text="Common Location 對應表").grid(row=0, column=0, sticky="w", padx=12, pady=(12, 6))

        text = tk.Text(parent, wrap="word", height=20)
        text.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        for item in sorted(COMMON_AUTO_LOCATIONS):
            text.insert("end", item + "\n")
        text.configure(state="disabled")

    def open_deployment_locale_reference_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Deployment Locale 對應表")
        win.geometry("760x560")
        win.minsize(680, 420)
        win.transient(self.root)
        container = ttk.Frame(win)
        container.pack(fill="both", expand=True)
        self.build_deployment_locale_reference_tab(container)

    def open_common_location_reference_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Common Location 對應表")
        win.geometry("760x560")
        win.minsize(680, 420)
        win.transient(self.root)
        container = ttk.Frame(win)
        container.pack(fill="both", expand=True)
        self.build_common_location_reference_tab(container)

    def append(self, message: str):
        if threading.current_thread() is not threading.main_thread():
            self._ui_queue.put(lambda: self.append(message))
            return
        self.status_var.set(message)
        self.status.configure(state="normal")
        self.status.insert("end", message + "\n", (self._status_tag_for_message(message),))
        self.status.see("end")
        self.status.configure(state="disabled")
        if self._status_tag_for_message(message) == "status_error":
            self._show_error_popup(message)

    def _show_error_popup(self, message: str):
        if not self.root.winfo_exists():
            return
        summary = message if len(message) <= 1200 else message[:1200] + "\n\nFull error details are available in Status."
        messagebox.showerror("ServiceNow Asset Helper - Error", summary, parent=self.root)

    def _report_ui_error(self, exc_type, exc_value, traceback):
        self.append(f"ERROR: {exc_type.__name__}: {exc_value}")

    def _status_tag_for_message(self, message: str) -> str:
        text = (message or "").strip().lower()
        if text.startswith("error:"):
            return "status_error"
        if "-> error:" in text:
            return "status_error"
        if " failed" in text or text.startswith("failed"):
            return "status_error"
        return "status_normal"

    def on_check_cdp(self):
        self.run_action("Checking CDP...", self._check_cdp)

    def _check_cdp(self):
        if not cdp_alive():
            self.append("CDP not ready. Click 'Start Edge CDP'.")
            return
        def _run(browser):
            return len(browser.contexts)
        contexts = with_browser(_run)
        self.append(f"CDP connected. contexts={contexts}")

    def on_start_cdp(self):
        self.run_action("Starting Edge CDP...", self._start_cdp)

    def _start_cdp(self):
        start_edge_cdp()
        if cdp_alive():
            self.append("Edge CDP is ready at 127.0.0.1:9222")
        else:
            self.append("Edge CDP did not start. Please close Edge and click 'Start Edge CDP' again.")

    def on_new_start(self):
        self.run_action("Opening New Starter ticket...", self._new_start)

    def _new_start(self):
        result = self._run_new_starter_flow(click_update_after_fill=True)
        self._append_new_starter_flow_result(result, testing_mode=False)

    def on_refresh(self):
        self.run_action("Opening Refresh ticket...", self._refresh)

    def _refresh(self):
        result = self._run_new_starter_flow(click_update_after_fill=True, refresh_mode=True)
        self._append_new_starter_flow_result(result, testing_mode=False)

    def _confirm_refresh_warranty(self, serial_number: str, record: dict, devices: dict | None = None) -> bool:
        expiry, status, _not_expired = classify_asset_warranty(record)
        self.append(f"Old asset {serial_number} | Warranty expiration: {expiry} | {status}")
        devices = devices or {"error": "Device list was not read.", "rows": []}
        if devices.get("error"):
            self.append("ERROR: User device list unavailable (not zero devices): " + devices["error"])
        else:
            self.append(f"Requested for {devices.get('user_name') or '-'}: {len(devices['rows'])} assigned hardware record(s).")
        self.append("Waiting for Approve / Stop in the right-side Refresh Approval panel...")
        decided = threading.Event()
        answer = {"proceed": False}
        def show():
            if not self.root.winfo_exists():
                decided.set()
                return
            self._show_refresh_approval_panel(serial_number, expiry, status, devices, answer, decided)
        self._ui_queue.put(show)
        decided.wait()
        self.append("Refresh approval: " + ("Approved - continuing." if answer["proceed"] else "Stopped - nothing updated."))
        return answer["proceed"]

    def _show_refresh_approval_panel(self, serial_number, expiry, status, devices, answer, decided):
        self.root.update_idletasks()
        width, height = self.root.winfo_width(), self.root.winfo_height()
        panel = ttk.LabelFrame(self.root, text=f"Refresh Approval - {devices.get('ticket') or ''}")
        panel.pack(side="right", fill="both", padx=(0, 8), pady=8, before=self._main_container)
        self.root.geometry(f"{max(width, min(width + 620, self.root.winfo_screenwidth() - 40))}x{height}")
        old_key = normalize_serial_number(serial_number)
        rows = devices.get("rows") or []
        if devices.get("error"):
            summary = f"Device list unavailable - this is NOT zero devices.\n{devices['error']}"
        else:
            summary = f"Requested for: {devices.get('user_name') or '-'} | Devices assigned: {len(rows)}"
        ttk.Label(panel, text=summary, wraplength=580, justify="left").pack(anchor="w", padx=8, pady=(6, 2))
        ttk.Label(panel, text=f"Old asset (ticket): {serial_number} | Warranty expiration: {expiry} | {status}",
                  wraplength=580, justify="left").pack(anchor="w", padx=8, pady=2)
        warnings = []
        if not devices.get("error"):
            if old_key not in {normalize_serial_number(r.get("serial")) for r in rows}:
                warnings.append("Old asset Serial Number is not assigned to this user.")
            others = [r for r in rows if normalize_serial_number(r.get("serial")) != old_key]
            if others:
                warnings.append(f"{len(others)} other device(s) assigned - check for unreturned devices from earlier replacements.")
        for text in warnings:
            tk.Label(panel, text="! " + text, fg="#9c5700", anchor="w", justify="left", wraplength=580).pack(anchor="w", padx=8, pady=1)
        box = ttk.Frame(panel)
        box.pack(fill="both", expand=True, padx=8, pady=6)
        columns = ("asset_tag", "serial", "category", "model", "state", "warranty", "warranty_status")
        table = ttk.Treeview(box, columns=columns, show="headings", height=12)
        for key, label, col_width in zip(columns,
                ("Asset tag", "Serial Number", "Category", "Model", "State", "Warranty exp.", "Warranty status"),
                (90, 95, 80, 120, 80, 80, 110)):
            table.heading(key, text=label)
            table.column(key, width=col_width, stretch=key == "model")
        table.tag_configure("old_asset", background="#fff2cc")
        for row in rows:
            try:
                row_expiry, row_status, _ = classify_asset_warranty(row)
            except RuntimeError:
                row_expiry, row_status = "(no date)", "No warranty date"
            state = row.get("state") or ""
            if row.get("substate"):
                state += f" / {row['substate']}"
            is_old = normalize_serial_number(row.get("serial")) == old_key
            table.insert("", "end", values=(row.get("asset_tag") or "", row.get("serial") or "", row.get("category") or "",
                                            row.get("model") or "", state, row_expiry, row_status + (" (ticket old asset)" if is_old else "")),
                         tags=("old_asset",) if is_old else ())
        xscroll = ttk.Scrollbar(box, orient="horizontal", command=table.xview)
        yscroll = ttk.Scrollbar(box, orient="vertical", command=table.yview)
        table.configure(xscrollcommand=xscroll.set, yscrollcommand=yscroll.set)
        yscroll.pack(side="right", fill="y")
        xscroll.pack(side="bottom", fill="x")
        table.pack(fill="both", expand=True)
        def finish(proceed):
            if decided.is_set():
                return
            answer["proceed"] = proceed
            panel.destroy()
            if self.root.winfo_exists():
                self.root.geometry(f"{width}x{self.root.winfo_height()}")
            decided.set()
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Label(buttons, text="Stop = nothing updated, no email.").pack(side="left")
        ttk.Button(buttons, text="Stop", command=lambda: finish(False)).pack(side="right", padx=(6, 0))
        ttk.Button(buttons, text="Approve", command=lambda: finish(True)).pack(side="right")

    def _run_new_starter_flow(self, click_update_after_fill: bool, refresh_mode: bool = False):
        instance = self.instance_var.get().strip().rstrip("/")
        send_email_enabled = bool(self.send_workflow_email_var.get())
        serial_number = self.new_start_serial_var.get().strip()
        ticket_num = self.new_start_ticket_var.get().strip()
        flow_name = "Refresh" if refresh_mode else "New Starter"
        steps = ["Validate Inputs", "Read Ticket"] + (["Save Old Asset"] if refresh_mode else []) + [
            "Update Excel", "Save Ticket", "Edit New Asset", "Save New Asset", "Submit Email", "Save Notification Status",
        ]
        def publish(title, states, message):
            self._ui_queue.put(lambda: self._render_progress(flow_name, title, states, message))
        self._action_context.progress = ExecutionProgress(f"{flow_name} - {ticket_num}", steps, publish)
        self.progress_step("Validate Inputs")
        if not serial_number:
            raise RuntimeError("Serial Number is required.")
        if not ticket_num:
            raise RuntimeError("Ticket Num is required.")
        self.progress_step("Validate Inputs", "done")
        self.progress_step("Read Ticket")
        ticket_update_enabled = bool(click_update_after_fill and CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET)
        requester_details = {}
        ups_number = self.new_start_ups_number_var.get().strip()
        excel_result = {"target": ""}
        def update_new_kit_excel(description_note, old_asset_saved):
            self.progress_step("Update Excel")
            if not CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL:
                self.progress_step("Update Excel", "skipped")
                return
            try:
                excel_result["target"] = _run_excel_new_kit_update(
                    serial_number,
                    ticket_num,
                    description_note,
                    CURRENT_NEW_KIT_ISSUED_BY,
                    ups_number=ups_number,
                )
            except Exception as exc:
                done = "Old asset Comments already saved. " if old_asset_saved else ""
                raise RuntimeError(
                    f"New Kit Excel update failed. {done}Ticket NOT saved, new asset NOT updated, no email sent. "
                    "Check the Excel row before rerunning. " + str(exc)
                ) from exc
            self.progress_step("Update Excel", "done")
        ticket_title, ticket_url, work_note_text, description_note, _description_user, refresh_check_text, refresh_check_matched, requester_serial_number, requester_serial_number_debug, refresh_asset_comment_line, refresh_asset_title, refresh_asset_url, requester_email, requester_location, requester_job_function, requester_job_function_debug = open_my_task_ticket_and_fill_work_notes(
            ticket_num,
            CURRENT_MY_TASK_LIST_URL,
            serial_number,
            CURRENT_NEW_STARTER_COMMENT_TEXT,
            instance,
            update_work_notes=CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES,
            click_update_after_fill=ticket_update_enabled,
            ups_number=ups_number,
            refresh_mode=refresh_mode,
            requester_details=requester_details,
            progress=self.progress_step,
            confirm_old_asset_warranty=self._confirm_refresh_warranty if refresh_mode else None,
            resolve_manager_email=send_email_enabled,
            before_save_ticket=update_new_kit_excel,
        )
        excel_target = excel_result["target"]
        self.last_new_start_email_details = {
            "email": requester_email,
            "manager": requester_details.get("manager", ""),
            "manager_email": requester_details.get("manager_email", ""),
            "site_location": requester_details.get("site_location", ""),
            "full_name": requester_details.get("full_name", ""),
            "gpid": requester_details.get("gpid", ""),
        }
        self.progress_step("Edit New Asset")
        record_title, record_url = open_asset_record(instance, serial_number)
        asset_location_after_assigned = ""
        deployment_locale_value, deployment_locale_reason = resolve_deployment_locale(
            requester_location,
            requester_job_function,
        )
        if CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE:
            record_title, record_url = set_field_in_record_no_save(
                instance,
                serial_number,
                "alm_hardware.install_status",
                "In use",
            )
        if CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO and (requester_email or requester_details.get("gpid")):
            record_title, record_url = set_field_in_record_no_save(
                instance,
                serial_number,
                "alm_hardware.assigned_to",
                requester_email,
                gpid=requester_details.get("gpid", ""),
            )
            asset_location_after_assigned = get_field_in_record_text(
                instance,
                serial_number,
                "alm_hardware.location",
            )
        if CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE and deployment_locale_value:
            record_title, record_url = set_field_in_record_no_save(
                instance,
                serial_number,
                "Deployment Locale",
                deployment_locale_value,
            )
        asset_comment_line = f"{datetime.now().strftime('%d.%m.%Y')} - {ticket_num} - {description_note}"
        if CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS:
            record_title, record_url = edit_field_in_record_no_save(
                instance,
                serial_number,
                "alm_hardware.comments",
                asset_comment_line,
            )
        self.progress_step("Edit New Asset", "done")
        self.progress_step("Save New Asset", "running" if click_update_after_fill else "skipped")
        if click_update_after_fill:
            def save_new_asset(browser):
                page = find_snow_page(browser)
                scope = page.frame(name="gsft_main") or page
                serial = scope.locator("[name='alm_hardware.serial_number']").first
                tag = scope.locator("[name='alm_hardware.asset_tag']").first
                serial_matches = serial.count() > 0 and serial.input_value().strip().casefold() == serial_number.casefold()
                tag_matches = tag.count() > 0 and tag.input_value().strip().casefold() in {serial_number.casefold(), ('GB' + serial_number).casefold()}
                if not (serial_matches or tag_matches):
                    raise RuntimeError("New asset does not match the requested Serial Number; save stopped.")
                with page.expect_navigation(wait_until="domcontentloaded", timeout=30000):
                    if not click_save(scope):
                        raise RuntimeError("New asset Update button not found.")
                return safe_page_title(page), page.url
            record_title, record_url = with_browser(save_new_asset)
            self.progress_step("Save New Asset", "done")
        email_sent = False
        if click_update_after_fill and send_email_enabled:
            self.progress_step("Submit Email")
            full_name = requester_details.get("full_name", "").strip()
            manager = requester_details.get("manager", "").strip()
            manager_email = requester_details.get("manager_email", "").strip()
            site = requester_details.get("site_location", "").strip()
            shipping = bool(ups_number)
            gpid = requester_details.get("gpid", "").strip()
            missing = []
            if refresh_mode and not requester_email.strip(): missing.append("Requester Email")
            if not full_name or not full_name.split()[0][0].isalpha():
                missing.append("valid Requested for / Requestor name (numeric names are rejected)")
            if not refresh_mode and not manager: missing.append("Requestor manager")
            if not refresh_mode and not manager_email: missing.append("Requestor manager Email")
            if shipping and not site: missing.append("Site Location of User")
            if missing:
                raise RuntimeError("New asset saved, but email was not sent: missing " + ", ".join(missing) + ". Do not rerun the update just to resend email; use Email Templates.")
            first_name = full_name.split()[0]
            if refresh_mode:
                subject = "Laptop refresh - UPS delivery" if shipping else f"Laptop refresh - ready for collection - {ticket_num}"
                email_body = refresh_email_body("delivery" if shipping else "collection", first_name, site)
            else:
                subject = f"{ticket_num} - New Machine Standard request [{full_name}]"
                email_body = new_start_email_body(first_name, full_name, site if shipping else private_value('servicenow_asset_ui_py_6202_1a97cdec', '[Configure local site]'), shipping=shipping, manager_first_name=manager.split()[0])
            email_to = requester_email if refresh_mode else manager_email
            email_cc = ""
            self.append("New asset saved. Sending email to " + email_to + "; CC: " + (email_cc or "none"))
            try:
                receipt = open_outlook_draft(email_to, subject, email_body, send=True, cc=email_cc)
                self.append(receipt)
            except Exception as exc:
                raise RuntimeError("New asset saved, but email failed. Use Email Templates to retry email only. " + str(exc)) from exc
            email_sent = True
            self.progress_step("Submit Email", "done")
            self.append("Email submitted to Outlook: " + subject)
            if refresh_mode:
                self.progress_step("Save Notification Status")
                try:
                    updated_description = update_refresh_strike_description(
                        CURRENT_MY_TASK_LIST_URL, ticket_num, "",
                        record_url=requester_details.get("ticket_record_url", ""),
                        device_status="Shipping" if shipping else "Await Collection",
                    )
                    self.append("Ticket Description saved: " + updated_description)
                    self.progress_step("Save Notification Status", "done")
                    self.append("Strike 1 deferred until receipt/collection is confirmed in Check device list.")
                except Exception as exc:
                    raise RuntimeError("Refresh notification already sent; ticket status update failed. Do not rerun the full flow. " + str(exc)) from exc
            elif not shipping:
                self.progress_step("Save Notification Status")
                notification_note = "Email send to Requestor manager for collection"
                try:
                    update_refresh_strike_description(
                        CURRENT_MY_TASK_LIST_URL, ticket_num, "",
                        record_url=requester_details.get("ticket_record_url", ""),
                        notification_note=notification_note,
                    )
                    self.append("Ticket Work notes saved: " + notification_note)
                    self.progress_step("Save Notification Status", "done")
                except Exception as exc:
                    raise RuntimeError("New Starter Collection email already submitted; Work notes save failed. Do not resend email or rerun the full flow. " + str(exc)) from exc
        elif click_update_after_fill:
            self.progress_step("Submit Email", "skipped")
            self.progress_step("Save Notification Status", "skipped")
            self.append("Send Email is unchecked: email and post-email notification updates skipped. Data updates completed.")
        return {
            "email_sent": email_sent,
            "flow_name": "Refresh" if refresh_mode else "New Starter",
            "requester_manager": requester_details.get("manager", ""),
            "requester_gpid": requester_details.get("gpid", ""),
            "site_location_of_user": requester_details.get("site_location", ""),
            "new_asset_saved": bool(click_update_after_fill),
            "serial_number": serial_number,
            "ticket_num": ticket_num,
            "ticket_title": ticket_title,
            "ticket_url": ticket_url,
            "work_note_text": work_note_text,
            "description_note": description_note,
            "refresh_check_text": refresh_check_text,
            "refresh_check_matched": refresh_check_matched,
            "requester_serial_number": requester_serial_number,
            "requester_serial_number_debug": requester_serial_number_debug,
            "refresh_asset_comment_line": refresh_asset_comment_line,
            "refresh_asset_title": refresh_asset_title,
            "refresh_asset_url": refresh_asset_url,
            "requester_email": requester_email,
            "requester_location": requester_location,
            "requester_job_function": requester_job_function,
            "requester_job_function_debug": requester_job_function_debug,
            "asset_state_value": "In use",
            "deployment_locale_value": deployment_locale_value,
            "deployment_locale_reason": deployment_locale_reason,
            "asset_location_after_assigned": asset_location_after_assigned,
            "excel_target": excel_target,
            "new_kit_issued_by": CURRENT_NEW_KIT_ISSUED_BY,
            "record_title": record_title,
            "record_url": record_url,
            "asset_comment_line": asset_comment_line,
            "work_notes_updated": CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES,
            "ticket_update_clicked": ticket_update_enabled,
            "new_kit_excel_updated": CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL,
            "asset_state_updated": CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE,
            "assigned_to_updated": bool(CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO and (requester_email or requester_details.get("gpid"))),
            "assigned_to_option_enabled": CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO,
            "deployment_locale_updated": bool(CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE and deployment_locale_value),
            "deployment_locale_option_enabled": CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE,
            "asset_comments_updated": CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS,
        }

    def _append_new_starter_flow_result(self, result: dict, testing_mode: bool):
        mode_label = "Testing open SN" if testing_mode else result.get("flow_name", "New Starter")
        self.append(f"Requestor manager = {result.get('requester_manager') or '-'}")
        if result.get("flow_name") == "New Starter":
            self.append(f"GPID = {result.get('requester_gpid') or '-'}")
        self.append(f"Site Location of User (before -GBR) = {result.get('site_location_of_user') or '-'}")
        self.append(f"{mode_label}: Serial Number = {result['serial_number']}")
        if result.get("new_asset_saved"):
            self.append("New asset: Update clicked and saved.")
        self.append(f"Opened New Starter ticket: {result['ticket_num']}")
        if result["work_notes_updated"]:
            work_note_label = "Edited (not updated): Work notes" if testing_mode else "Edited: Work notes"
            self.append(f"{work_note_label} = {result['work_note_text']}")
        else:
            self.append("Skipped: Work notes update disabled")
        if result["ticket_update_clicked"]:
            self.append("Clicked: Update on New Starter ticket")
        elif testing_mode:
            self.append("No update: New Starter ticket page not updated")
        else:
            self.append("Skipped: New Starter ticket Update disabled")
        self.append(f"Stored data: Description = {result['description_note']}")
        self.append(
            "Stored data: Refresh checking = "
            f"{result['refresh_check_text'] or '-'} "
            f"({'Yes' if result['refresh_check_matched'] else 'No'})"
        )
        if result.get("flow_name") == "Refresh" and result["refresh_check_matched"]:
            self.append(f"Stored data: Requestor Information Serial Number = {result['requester_serial_number'] or '-'}")
            self.append(result["requester_serial_number_debug"])
            self.append(f"Opened Refresh asset record: {result['requester_serial_number'] or '-'}")
            self.append(f"Updated: Refresh Asset Comments += {result['refresh_asset_comment_line'] or '-'}")
            self.append("Clicked: Update on Refresh asset record")
            self.append(f"Refresh Asset Title: {result['refresh_asset_title'] or '-'}")
            self.append(f"Refresh Asset URL: {result['refresh_asset_url'] or '-'}")
        self.append(f"Stored data: Requester Email = {result['requester_email'] or '-'}")
        self.append(f"Stored data: Requester Location = {result['requester_location'] or '-'}")
        self.append(f"Stored data: Job Function = {result['requester_job_function'] or '-'}")
        self.append(result["requester_job_function_debug"])
        if result["asset_state_updated"]:
            self.append(f"Edited (not saved): State = {result['asset_state_value']}")
        else:
            self.append("Skipped: State update disabled")
        self.append(f"Stored data: Deployment Locale = {result['deployment_locale_value'] or '-'}")
        self.append(f"Deployment Locale match: {result['deployment_locale_reason']}")
        self.append(f"Stored data: Assigned to = {result['requester_email'] or '-'}")
        self.append(f"Stored data: Location = {result['asset_location_after_assigned'] or '-'}")
        if result["assigned_to_updated"]:
            self.append(f"Edited (not saved): Assigned to = {result['requester_email']}")
        elif not result["assigned_to_option_enabled"]:
            self.append("Skipped: Assigned to update disabled")
        elif not result["requester_email"]:
            self.append("Skipped: Assigned to not updated because requester email is empty")
        if result["deployment_locale_value"]:
            if result["deployment_locale_updated"]:
                self.append(f"Edited (not saved): Deployment Locale = {result['deployment_locale_value']}")
            else:
                self.append("Skipped: Deployment Locale update disabled")
        else:
            self.append("Skipped: Deployment Locale not updated because no mapping matched")
        if result["asset_location_after_assigned"]:
            self.append(f"Auto-updated Location after Assigned to = {result['asset_location_after_assigned']}")
            if result["asset_location_after_assigned"].strip().upper() == "UNITED KINGDOM":
                self.append("Skipped: Location update not needed because auto-updated value is UNITED KINGDOM")
            elif not is_common_auto_location(result["asset_location_after_assigned"]):
                self.append("Skipped: Location update not needed because auto-updated value is not in common location list")
            else:
                self.append("Matched: Auto-updated Location is in common location list")
        elif not result["assigned_to_option_enabled"]:
            self.append("Skipped: Auto Location not available because Assigned to update is disabled")
        elif not result["requester_email"]:
            self.append("Skipped: Auto Location not available because requester email is empty")
        else:
            self.append("Skipped: Auto Location not available after Assigned to update")
        if result["new_kit_excel_updated"]:
            self.append(f"Excel New Kit matched Serial Number in column B: {result['serial_number']}")
            self.append(f"Excel New Kit updated: {result['excel_target']}")
            self.append(f"Excel New Kit Issued By = {result['new_kit_issued_by'] or '-'}")
        else:
            self.append("Skipped: New Kit Excel update disabled")
        self.append(f"Opened SN record from New Starter SN: {result['serial_number']}")
        if result["asset_comments_updated"]:
            self.append(f"Edited (not saved): Asset Comments += {result['asset_comment_line']}")
        else:
            self.append("Skipped: Asset Comments update disabled")
        self.append(f"Ticket Title: {result['ticket_title']}")
        self.append(f"Ticket URL: {result['ticket_url']}")
        self.append(f"Record Title: {result['record_title']}")
        self.append(f"Record URL: {result['record_url']}")

    def on_check_refresh_list(self):
        self.run_action("Checking device list: Await return / Shipping / Await Collection...", self._check_refresh_list)

    def _check_refresh_list(self):
        results = check_refresh_ticket_list(CURRENT_MY_TASK_LIST_URL)
        self._match_device_excel(results)
        self._ui_queue.put(lambda: self.show_refresh_list(results))
        self.append(f"Refresh tickets found: {len(results)}")

    def _match_device_excel(self, results):
        awaiting = [item for item in results if device_list_stage(item["description"]) == "return"]
        if not awaiting:
            return
        try:
            self._device_excel_serials = read_build_room_serials()
            for item in awaiting:
                item["match_excel"] = self._device_excel_match(item.get("serial", ""))
        except Exception as exc:
            self._device_excel_serials = None
            for item in awaiting:
                item["match_excel"] = "Unavailable"
            self.append(f"ERROR: Excel matching unavailable: {exc}")

    def _device_excel_match(self, serial):
        serials = getattr(self, "_device_excel_serials", None)
        if serials is None:
            return "Unavailable"
        return "Match" if normalize_serial_number(serial) and normalize_serial_number(serial) in serials else ""

    def show_refresh_list(self, results):
        win = tk.Toplevel(self.root)
        win.title("Check device list")
        win.geometry("1250x850")
        win.transient(self.root)
        return_box = ttk.LabelFrame(win, text="1. Await return")
        return_box.pack(fill="both", expand=True, padx=10, pady=6)
        pending_box = ttk.LabelFrame(win, text="2. Shipping / Await Collection - Send Email confirms receipt/collection")
        pending_box.pack(fill="both", expand=True, padx=10, pady=6)
        refresh_returns = self._build_device_list_section(return_box, results, False)
        self._build_device_list_section(pending_box, results, True, refresh_returns.add_ticket_row)

    def _build_device_list_section(self, win, results, pending=False, on_transition=None):
        stage = "pending" if pending else "return"
        results = [item for item in results if device_list_stage(item["description"]) == stage]
        count_label = ttk.Label(win, text=f"Tickets: {len(results)}")
        count_label.pack(anchor="w", padx=12, pady=4)
        display_columns = ("number", "requested_for", "serial", "description", "send") if pending else (
            "number", "requested_for", "serial", "match_excel", "strike", "remind", "end", "description", "send")
        table = ttk.Treeview(win, columns=("number", "strike", "remind", "end", "description", "serial", "send", "requested_for", "match_excel"),
                             displaycolumns=display_columns, show="headings")
        table.configure(height=5)
        table.heading("number", text="Ticket Number")
        table.heading("description", text="Description")
        table.heading("strike", text="Strike state")
        table.heading("remind", text="Days Remaining")
        table.heading("end", text="End Date")
        table.heading("send", text="Action")
        table.heading("serial", text="Serial Number")
        table.heading("requested_for", text="Requested for")
        table.heading("match_excel", text="Match Excel")
        # Display-only sorting; blank/unreadable values always stay at the bottom.
        heading_text = {col: table.heading(col, "text") for col in table["columns"]}
        sort_state = {"column": None, "reverse": False}
        def sort_key(col, values):
            if col == "strike":
                match = re.search(r"\d+", values[1])
                return int(match[0]) if match else None
            if col in ("remind", "end"):
                try:
                    return datetime.strptime(values[3], "%d/%m/%Y").date()
                except ValueError:
                    return None
            index = table["columns"].index(col)
            text = str(values[index]).strip()
            return text.casefold() if text and text != "(unavailable)" else None
        def apply_sort():
            col = sort_state["column"]
            if col is None or not table.winfo_exists():
                return
            keyed = [(sort_key(col, table.item(row, "values")), row) for row in table.get_children()]
            present = sorted((item for item in keyed if item[0] is not None), key=lambda item: item[0], reverse=sort_state["reverse"])
            missing = [item for item in keyed if item[0] is None]
            for index, (_, row) in enumerate(present + missing):
                table.move(row, "", index)
        def sort_by(col):
            sort_state["reverse"] = not sort_state["reverse"] if sort_state["column"] == col else False
            sort_state["column"] = col
            for name, text in heading_text.items():
                arrow = (" ▼" if sort_state["reverse"] else " ▲") if name == col else ""
                table.heading(name, text=text + arrow)
            apply_sort()
        for col in table["columns"]:
            table.heading(col, command=lambda selected=col: sort_by(selected))
        table.column("match_excel", width=95, stretch=False)
        table.column("requested_for", width=155, stretch=False)
        table.column("serial", width=125, stretch=False)
        table.column("send", width=110, stretch=False, anchor="center")
        table.column("number", width=140, stretch=False)
        table.column("strike", width=100, stretch=False)
        table.column("remind", width=170, stretch=False)
        table.column("end", width=110, stretch=False)
        table.column("description", width=400)
        table.pack(fill="both", expand=True, padx=12)
        table.tag_configure("deadline_warning", background="#fff2cc", foreground="#594600")
        for item in results:
            strike, remind_date, end_date = parse_refresh_description(item["description"])
            remaining = refresh_days_remaining(end_date)
            tags = refresh_warning_tags(strike, end_date)
            table.insert("", "end", values=(item["number"], strike, remaining, end_date, item["description"], item.get("serial") or "(unavailable)", "Send Email", item.get("requested_for") or "(unavailable)", item.get("match_excel", "")), tags=tags)
        def update_countdowns():
            if not table.winfo_exists():
                return
            for row in table.get_children():
                values = table.item(row, "values")
                table.set(row, "remind", refresh_days_remaining(values[3]))
                table.item(row, tags=refresh_warning_tags(values[1], values[3]))
            win.after(60000, update_countdowns)
        win.after(60000, update_countdowns)
        detail = tk.Text(win, height=2, wrap="word")
        detail.pack(fill="x", padx=12, pady=10)
        detail.configure(state="disabled")
        def selected(event):
            selection = table.selection()
            if selection:
                detail.configure(state="normal")
                detail.delete("1.0", "end")
                values = table.item(selection[0], "values")
                detail.insert("1.0", f"Ticket Number: {values[0]} | Requested for: {values[7]} | Serial Number: {values[5]}\n{values[4]}")
                detail.configure(state="disabled")
        table.bind("<<TreeviewSelect>>", selected)
        sent_in_window = set()
        sending = set()
        controls = ttk.Frame(win)
        controls.pack(fill="x", padx=12, pady=(0, 10))
        ttk.Label(controls, text="Send Email = confirmed received/collected -> Strike 1 + 30 days" if pending else "Strike 1 -> 2: <14 days; Strike 2 -> 3: <0 days; Strike 3: no send.").pack(side="left")
        def reload_list():
            if sending:
                self.append("List refresh is unavailable while an email action is running.")
                return
            refresh_button.configure(state="disabled")
            def load_refresh_rows():
                try:
                    fresh = [item for item in check_refresh_ticket_list(CURRENT_MY_TASK_LIST_URL) if device_list_stage(item["description"]) == stage]
                    if not pending:
                        self._match_device_excel(fresh)
                    def replace_rows():
                        if not table.winfo_exists():
                            return
                        children = table.get_children()
                        if children:
                            table.delete(*children)
                        detail.configure(state="normal")
                        detail.delete("1.0", "end")
                        detail.configure(state="disabled")
                        for item in fresh:
                            state, _, end_date = parse_refresh_description(item["description"])
                            action = "Submitted" if item["number"] in sent_in_window else "Send Email"
                            table.insert("", "end", values=(item["number"], state, refresh_days_remaining(end_date), end_date, item["description"], item.get("serial") or "(unavailable)", action, item.get("requested_for") or "(unavailable)", item.get("match_excel", "")), tags=refresh_warning_tags(state, end_date))
                        count_label.configure(text=f"Tickets: {len(fresh)}")
                        apply_sort()
                        self.append(f"Refresh ticket list updated: {len(fresh)} tickets")
                    self._ui_queue.put(replace_rows)
                finally:
                    def enable_refresh():
                        if refresh_button.winfo_exists():
                            refresh_button.configure(state="normal")
                    self._ui_queue.put(enable_refresh)
            load_refresh_rows.__name__ = "reload_device_" + stage
            self.run_action("Refreshing device list...", load_refresh_rows)
        refresh_button = ttk.Button(controls, text="Refresh", command=reload_list)
        refresh_button.pack(side="right")
        def add_ticket_row(number, description, serial="", requested_for=""):
            if not table.winfo_exists():
                return
            strike, _, end_date = parse_refresh_description(description)
            values = (number, strike, refresh_days_remaining(end_date), end_date, description, serial or "(unavailable)", "Submitted", requested_for or "(unavailable)", self._device_excel_match(serial))
            row = next((item for item in table.get_children() if table.item(item, "values")[0] == number), None)
            if row:
                table.item(row, values=values, tags=refresh_warning_tags(strike, end_date))
            else:
                table.insert("", "end", values=values, tags=refresh_warning_tags(strike, end_date))
            sent_in_window.add(number)
            count_label.configure(text=f"Tickets: {len(table.get_children())}")
            apply_sort()
            self.append(f"Device list updated locally: {number} -> {strike}")
        refresh_button.add_ticket_row = add_ticket_row
        def send_selected():
            if str(refresh_button.cget("state")) == "disabled":
                self.append("Wait for the ticket list refresh to finish before sending email.")
                return
            selection = table.selection()
            if not selection:
                self.append("ERROR: Select a refresh ticket first.")
                return
            row = selection[0]
            values = table.item(row, "values")
            number = values[0]
            target_strike = next_strike_number(values[1])
            if not target_strike:
                self.append("ERROR: No further email is configured after Strike 3 or for an unknown Strike state.")
                return
            if number in sent_in_window or number in sending:
                self.append("ERROR: Email is already submitted or in progress for this ticket in this window. Reload the list before advancing again.")
                return
            sending.add(number)
            table.set(row, "send", "Sending...")
            def send_refresh_list_email():
                try:
                    data = read_strike_email_preview_rest(self.instance_var.get().strip(), number, for_send=True)
                    if device_list_stage(data["description"]) != stage:
                        raise RuntimeError("Ticket status changed; reload device list. Email was not sent.")
                    strike, _, end_date = parse_refresh_description(data["description"])
                    if strike != values[1]:
                        raise RuntimeError("Ticket Strike state changed; email was not sent. Reload the list.")
                    if pending or not end_date:
                        if strike:
                            raise RuntimeError("Existing Strike has no valid End Date. Email was not sent.")
                        end = datetime.now() + timedelta(days=30)
                        end_date = f"{end.day}/{end.month}/{end.year}"
                    if strike in {"Strike 1", "Strike 2"}:
                        days_left = (datetime.strptime(end_date, "%d/%m/%Y").date() - datetime.now().date()).days
                        threshold = 14 if strike == "Strike 1" else 0
                        if days_left >= threshold:
                            confirmed = threading.Event()
                            answer = {"proceed": False}
                            def confirm_early_email():
                                try:
                                    if win.winfo_exists():
                                        answer["proceed"] = messagebox.askyesno(
                                            "Confirm early Strike email",
                                            f"Ticket: {number}\n{strike}: {days_left} days remaining.\n"
                                            f"The next email is normally sent below {threshold} days.\n\n"
                                            f"Send Strike {target_strike} now and save the ticket Description/Work notes?",
                                            parent=win, default=messagebox.NO,
                                        )
                                finally:
                                    confirmed.set()
                            # Tk dialogs must run on the UI thread, not the email worker.
                            self._ui_queue.put(confirm_early_email)
                            confirmed.wait()
                            if not answer["proceed"]:
                                self.append(f"{number}: Cancelled; nothing was sent or updated.")
                                return
                    template = f"Strike {target_strike}"
                    body = strike_email_body(template, end_date, data["serial"], ticket_number=number, manager_name=data["manager_name"])
                    cc = data["manager_email"] if target_strike == 3 else ""
                    receipt = open_outlook_draft(data["email"], STRIKE_SUBJECTS[template], body, send=True, cc=cc, high_importance=True)
                    self.append(f"{template} submitted to Outlook: {number}, To: {data['email']}, End: {end_date}")
                    if receipt:
                        self.append(str(receipt))
                    def mark_sent():
                        sent_in_window.add(number)
                        if table.winfo_exists():
                            table.set(row, "send", "Submitted")
                    self._ui_queue.put(mark_sent)
                    try:
                        updated = update_refresh_strike_description(
                            CURRENT_MY_TASK_LIST_URL, number, end_date,
                            record_url=data["record_url"], strike_number=target_strike,
                        )
                    except Exception as exc:
                        raise RuntimeError(f"{template} already submitted. Ticket Description/Work notes update failed; do not resend email. " + str(exc)) from exc
                    self.append("Ticket Description saved: " + updated)
                    def refresh_row():
                        if table.winfo_exists():
                            strike_state, _, saved_end = parse_refresh_description(updated)
                            if pending:
                                table.delete(row)
                                count_label.configure(text=f"Tickets: {len(table.get_children())}")
                                if on_transition:
                                    on_transition(number, updated, data["serial"], values[7])
                            else:
                                table.item(row, values=(number, strike_state, refresh_days_remaining(saved_end), saved_end, updated, data["serial"], "Submitted", values[7], self._device_excel_match(data["serial"])), tags=refresh_warning_tags(strike_state, saved_end))
                                apply_sort()
                    self._ui_queue.put(refresh_row)
                finally:
                    def finished():
                        sending.discard(number)
                        if table.winfo_exists() and table.exists(row) and number not in sent_in_window:
                            table.set(row, "send", "Send Email")
                    self._ui_queue.put(finished)
            self.run_action(f"Loading {number} and sending Strike {target_strike}...", send_refresh_list_email)
        def click_action(event):
            if table.identify_region(event.x, event.y) != "cell" or table.identify_column(event.x) != f"#{len(display_columns)}":
                return
            row = table.identify_row(event.y)
            if row:
                table.selection_set(row)
                send_selected()
        table.bind("<ButtonRelease-1>", click_action)
        return refresh_button

    def on_test_rest_api(self):
        self.run_action("Reading ticket data via REST API (GET only)...", self._test_rest_api)

    def _test_rest_api(self):
        number = self.new_start_ticket_var.get().strip().upper()
        started = time.monotonic()
        if not number:
            raise RuntimeError("Enter Ticket Num for Test Rset API. Return-device ticket matching runs after Return stock update final.")
        if number.startswith("INC"):
            record = read_ticket_rest_api(self.instance_var.get().strip(), number)
            self.append(f"REST API Work notes read: {number} ({time.monotonic() - started:.1f}s). No records updated; no email sent.")
            self._ui_queue.put(lambda: self.show_rest_ticket_result(number, record))
            return
        preview = read_strike_email_preview_rest(self.instance_var.get().strip(), number)
        elapsed = time.monotonic() - started
        self.append(f"REST API read successful: {number} ({elapsed:.1f}s). No records updated; no email sent.")
        self._ui_queue.put(lambda: self.show_rest_ticket_result(number, {"email_preview": preview, "elapsed": elapsed}))

    def show_group_refresh_tickets(self, rows, summary=""):
        win = tk.Toplevel(self.root)
        win.title("Refresh tickets - UK Field Support (Read Only)")
        win.geometry("1150x650")
        win.transient(self.root)
        ttk.Label(win, text="FIELD SUPPORT ENGINEERS UNITED KINGDOM | Description contains Year Refresh | Excludes Resolved / Closed Complete").pack(anchor="w", padx=12, pady=8)
        ttk.Label(win, text=f"Tickets: {len(rows)} | All assignees | Read only - no email or ticket updates").pack(anchor="w", padx=12)
        if summary:
            ttk.Label(win, text=summary, wraplength=1080).pack(anchor="w", padx=12, pady=4)
        box = ttk.Frame(win)
        box.pack(fill="both", expand=True, padx=12, pady=8)
        columns = ("number", "requested_for", "serial", "assigned_to", "state", "description")
        table = ttk.Treeview(box, columns=columns, show="headings")
        for key, title, width in zip(columns, ("Ticket Number", "Requested for", "Old Serial Number", "Assigned to", "State", "Description"), (145, 155, 140, 155, 125, 430)):
            table.heading(key, text=title)
            table.column(key, width=width, stretch=key == "description")
        vertical = ttk.Scrollbar(box, orient="vertical", command=table.yview)
        horizontal = ttk.Scrollbar(box, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        vertical.pack(side="right", fill="y")
        horizontal.pack(side="bottom", fill="x")
        table.pack(fill="both", expand=True)
        row_details = {}
        for row in rows:
            item = table.insert("", "end", values=tuple(row.get(key) or "(unavailable)" for key in columns))
            row_details[item] = row
        detail = tk.Text(win, height=5, wrap="word")
        detail.pack(fill="x", padx=12, pady=(0, 12))
        detail.configure(state="disabled")
        def selected(event=None):
            selection = table.selection()
            if not selection:
                return
            values = table.item(selection[0], "values")
            detail.configure(state="normal")
            detail.delete("1.0", "end")
            detail.insert("end", "\n".join(f"{label}: {value}" for label, value in zip(("Ticket Number", "Requested for", "Old Serial Number", "Assigned to", "State", "Description"), values)))
            warning = row_details[selection[0]].get("serial_warning", "")
            if warning:
                detail.insert("end", "\nSerial lookup details: " + warning)
            detail.configure(state="disabled")
        table.bind("<<TreeviewSelect>>", selected)

    def show_rest_ticket_result(self, number: str, record: dict):
        win = tk.Toplevel(self.root)
        win.title(f"Test Rset API - {number} (Read Only)")
        win.geometry("900x650")
        win.transient(self.root)
        is_asset = "asset_tag" in record
        heading = "Send Email preview" if "email_preview" in record else (
            "Asset Contracts / Warranty expiration" if is_asset else "Ticket and Variables / Requestor Information"
        )
        ttk.Label(win, text=f"ServiceNow REST GET result - {heading} (Read Only)").pack(anchor="w", padx=12, pady=8)
        box = ttk.Frame(win)
        box.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        output = tk.Text(box, wrap="word")
        scrollbar = ttk.Scrollbar(box, orient="vertical", command=output.yview)
        output.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        output.pack(fill="both", expand=True)
        if "email_preview" in record:
            output.insert("end", f"Send Email data preview (GET only, {record['elapsed']:.1f}s)\nNo email sent. No records updated.\n\n")
            for label, value in record["email_preview"].items():
                if value:
                    output.insert("end", f"{label}: {value}\n\n")
            output.configure(state="disabled")
            return
        fields = (("Asset tag", "asset_tag"), ("Serial Number", "serial_number"),
                  ("Model", "model"), ("Contracts > Warranty expiration", "warranty_expiration")) if is_asset else (("Ticket Number", "number"), ("Short Description", "short_description"),
                           ("Description", "description"), ("State", "state"),
                           ("Assigned To", "assigned_to"), ("Assignment Group", "assignment_group"),
                           ("Work Notes (API field)", "work_notes"))
        for label, key in fields:
            value = record.get(key, "(not returned)")
            if isinstance(value, dict):
                value = value.get("display_value", value.get("value", ""))
            if is_asset and key == "warranty_expiration":
                value = value or "(empty)"
            output.insert("end", f"{label}:\n{value}\n\n")
        if not is_asset:
            output.insert("end", "Variables / Requestor Information:\n\n")
        for variable in record.get("catalog_variables", []):
            output.insert("end", f"{variable['label']}:\n{variable['display_value'] or '(empty)'}\n\n")
            if variable.get("warning"):
                output.insert("end", "REST lookup warning: " + variable["warning"] + "\n\n")
        if record.get("variables_warning"):
            output.insert("end", record["variables_warning"] + "\n\n")
        output.insert("end", "Raw API Result:\n" + json.dumps(record, ensure_ascii=False, indent=2))
        output.configure(state="disabled")

    def on_new_start_stock_update(self):
        self.run_action("Testing open SN record...", self._new_start_stock_update)

    def _new_start_stock_update(self):
        result = self._run_new_starter_flow(click_update_after_fill=False)
        self._append_new_starter_flow_result(result, testing_mode=True)

    def on_check_email(self):
        self.run_action("Sending New Start UPS Delivery test email...", self._check_new_start_delivery_email)

    def _check_new_start_delivery_email(self):
        send_new_start_delivery_test_email()
        self.append(private_value('servicenow_asset_ui_py_6754_6e960a34', 'New Start UPS Delivery submitted to Outlook: SCTASK00000, Coventry, CC User'))

    def _check_collection_cc_email(self):
        open_outlook_draft(
            private_value('servicenow_asset_ui_py_6758_e8be23e3', 'user@example.invalid'),
            "Laptop refresh - ready for collection",
            refresh_email_body("collection", private_value('servicenow_asset_ui_py_6760_92bd8a60', 'User'), ""),
            send=True,
            cc=private_value('servicenow_asset_ui_py_6762_0d0b6346', 'User'),
        )
        self.append(private_value('servicenow_asset_ui_py_6764_d0aa1b9f', 'Refresh Collection submitted to Outlook; CC name resolved: User'))

    def _check_email(self):
        instance = self.instance_var.get().strip().rstrip("/")
        sheet_name, results, target = run_mailmerge_device_email_check(instance, MAILMERGE_DEVICE_EMAIL_PATH)
        self.append(f"Check Email workbook = {MAILMERGE_DEVICE_EMAIL_PATH}")
        self.append(f"Check Email sheet = {sheet_name}")
        self.append(f"Check Email rows processed = {len(results)}")
        success_count = 0
        for item in results:
            row_num = item.get("row")
            asset_tag = item.get("asset_tag") or "-"
            email = item.get("email") or "-"
            debug = item.get("debug") or ""
            error = item.get("error") or ""
            if email != "-":
                success_count += 1
                self.append(f"Check Email row {row_num}: {asset_tag} -> {email}")
            else:
                self.append(f"Check Email row {row_num}: {asset_tag} -> ERROR: {error or 'Email not found'}")
            if debug:
                self.append(debug)
        self.append(f"Check Email success count = {success_count}")
        self.append(f"MailMerge Excel updated target: {target}")

    def on_walkup_update(self):
        self.run_action("Updating Walk-up Excel...", self._walkup_update)

    def _walkup_update(self):
        name = self.walkup_name_var.get().strip()
        descriptions = self.walkup_description_var.get().strip()
        if not name:
            raise RuntimeError("Name is required.")
        if not descriptions:
            raise RuntimeError("Descriptions is required.")
        target = _run_walkup_excel_update(name, descriptions)
        self.append(f"Walk-up Update: Name = {name}")
        self.append(f"Walk-up Update: Descriptions = {descriptions}")
        self.append(f"Walk-up Excel updated target: {target}")

    def on_open_walkup_excel(self):
        self.run_action("Opening Walk-up Excel in desktop Excel...", self._open_walkup_excel)

    def _open_walkup_excel(self):
        result = _open_excel_workbook_desktop(CURRENT_WALKUP_EXCEL_URL, "Walk-Ups at BP.xlsx")
        self.append(result)

    def on_open_build_room_excel(self):
        self.run_action("Opening Build room Excel in desktop Excel...", self._open_build_room_excel)

    def _open_build_room_excel(self):
        result = _open_excel_workbook_desktop(CURRENT_BUILD_ROOM_STOCK_URL, "Build Room Stock.xlsx")
        self.append(result)

    def on_inc_create(self):
        self.run_action("Opening INC Create form...", self._inc_create)

    def _inc_create(self):
        descriptions = self.walkup_description_var.get().strip()
        title, url, short_description = open_inc_create_and_fill(CURRENT_INC_CREATE_URL, descriptions)
        self.append("INC Create: Channel = Walk-in")
        self.append("INC Create: Configuration item = LAPTOP")
        self.append("INC Create: Phone = 000000")
        self.append("INC Create: Assignment group = FIELD SUPPORT ENGINEERS UNITED KINGDOM")
        self.append(private_value('servicenow_asset_ui_py_6828_4c5797fb', 'INC Create: Assigned to = User'))
        self.append(f"INC Create: Short description = {short_description}")
        self.append("INC Create: No save/submit action performed")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")

    def on_walkup_and_inc(self):
        self.run_action("Walk-up & INC is not implemented yet...", self._walkup_and_inc)

    def _walkup_and_inc(self):
        name = self.walkup_name_var.get().strip()
        descriptions = self.walkup_description_var.get().strip()
        self.append(f"Walk-up & INC placeholder: Name = {name or '-'}")
        self.append(f"Walk-up & INC placeholder: Descriptions = {descriptions or '-'}")

    def on_search(self):
        self.run_action("Searching asset...", self._search)

    def _search(self):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        if not asset_tag:
            raise RuntimeError("Asset Tag is required.")
        title, url = search_asset(instance, asset_tag)
        self.append(f"Search done: {asset_tag}")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")

    def on_open_record(self):
        self.run_action("Opening record...", self._open_record)

    def _open_record(self):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        if not asset_tag:
            raise RuntimeError("Asset Tag is required.")
        title, url = open_asset_record(instance, asset_tag)
        self.append(f"Record opened: {asset_tag}")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")

    def on_search_user_tag(self):
        self.run_action("Searching by assigned user + asset tag...", self._search_user_tag)

    def _search_user_tag(self):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        username = self.assigned_to_user_var.get().strip()
        if not asset_tag and not username:
            raise RuntimeError("Enter Assigned To (username) or Asset Tag.")
        title, url = search_asset_by_user_or_tag(instance, username, asset_tag)
        self.append(f"Search done: assigned_to={username or '-'} OR asset_tag={asset_tag or '-'}")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")

    def on_substate_changed(self):
        substate = self.substate_choice_var.get().strip().lower()
        if substate == "available":
            self.excel_sheet_choice_var.set("Black Cupboard (Good Equipment)")
        elif substate == "pending disposal":
            self.excel_sheet_choice_var.set("White Cupboard (Scrap Machines)")

    def open_settings_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.geometry("820x760")
        win.minsize(760, 500)
        win.resizable(True, True)
        win.transient(self.root)

        pad = {"padx": 12, "pady": 8}
        ttk.Label(win, text="Link Settings").grid(row=0, column=0, sticky="w", **pad)
        ttk.Label(win, text="Excel file path/link").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_excel_link_var, width=96).grid(
            row=2, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="walk-up excel link").grid(row=3, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_walkup_excel_link_var, width=96).grid(
            row=4, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="INC Create Link").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_inc_create_link_var, width=96).grid(
            row=6, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="Instance URL").grid(row=7, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_instance_url_var, width=96).grid(
            row=8, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="SN Stock Link").grid(row=9, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_snow_link_var, width=96).grid(
            row=10, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="SN MyTask List Link").grid(row=11, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_my_task_link_var, width=96).grid(
            row=12, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        btn_row = ttk.Frame(win)
        sheet_box = ttk.LabelFrame(win, text="Build Room Stock - Excel Worksheets")
        sheet_box.grid(row=13, column=0, sticky="we", padx=12, pady=8)
        sheet_box.columnconfigure(1, weight=1)
        for row, (label, choice) in enumerate(zip(
            ("Black sheet", "White sheet", "Shelf sheet"),
            EXCEL_TARGET_SHEETS,
        )):
            ttk.Label(sheet_box, text=label).grid(row=row, column=0, padx=8, pady=6, sticky="w")
            ttk.Entry(sheet_box, textvariable=self.settings_excel_sheet_vars[choice]).grid(
                row=row, column=1, padx=8, pady=6, sticky="we"
            )
        walkup_box = ttk.LabelFrame(win, text="Walkup Excel Worksheet")
        walkup_box.grid(row=14, column=0, sticky="we", padx=12, pady=8)
        walkup_box.columnconfigure(1, weight=1)
        ttk.Label(walkup_box, text="Sheet name").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        ttk.Combobox(
            walkup_box,
            textvariable=self.settings_walkup_excel_sheet_var,
            values=(private_value('servicenow_asset_ui_py_6943_5433f88e', 'User'), private_value('servicenow_asset_ui_py_6943_14bc7e1a', 'User'), private_value('servicenow_asset_ui_py_6943_2ed93ba3', 'User')),
            state="normal",
        ).grid(row=0, column=1, padx=8, pady=6, sticky="we")
        location_box = ttk.LabelFrame(win, text="Hardware Location")
        location_box.grid(row=15, column=0, sticky="we", padx=12, pady=8)
        location_box.columnconfigure(0, weight=1)
        ttk.Entry(location_box, textvariable=self.settings_hardware_location_var).grid(
            row=0, column=0, sticky="we", padx=8, pady=8
        )
        btn_row.grid(row=16, column=0, sticky="e", padx=12, pady=(8, 10))
        ttk.Button(btn_row, text="Close", command=win.destroy).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btn_row, text="Apply Now", command=self.apply_settings_now).grid(row=0, column=1)

        win.columnconfigure(0, weight=1)

    def open_input_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Input")
        win.geometry("820x520")
        win.minsize(760, 500)
        win.resizable(True, True)
        win.transient(self.root)

        pad = {"padx": 12, "pady": 8}
        ttk.Label(win, text="Custom Input Settings").grid(row=0, column=0, sticky="w", **pad)
        ttk.Label(win, text="Walk-up Excel Sheet").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_walkup_excel_sheet_var, width=96).grid(
            row=2, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="Return Comment text").grid(row=3, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_comment_text_var, width=96).grid(
            row=4, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="SN New Starter Comment text").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_new_starter_comment_text_var, width=96).grid(
            row=6, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="Refresh checking").grid(row=7, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_new_starter_refresh_check_text_var, width=96).grid(
            row=8, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="Return excel Note").grid(row=9, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_return_excel_note_var, width=96).grid(
            row=10, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        ttk.Label(win, text="Issued By (New Kit)").grid(row=11, column=0, sticky="w", **pad)
        ttk.Entry(win, textvariable=self.settings_new_kit_issued_by_var, width=96).grid(
            row=12, column=0, sticky="we", padx=12, pady=(0, 8)
        )
        btn_row = ttk.Frame(win)
        btn_row.grid(row=13, column=0, sticky="e", padx=12, pady=(8, 10))
        ttk.Button(btn_row, text="Close", command=win.destroy).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btn_row, text="Apply Now", command=self.apply_input_now).grid(row=0, column=1)

        win.columnconfigure(0, weight=1)

    def _save_all_settings(self):
        save_runtime_settings(
            CURRENT_BUILD_ROOM_STOCK_URL,
            CURRENT_WALKUP_EXCEL_URL,
            CURRENT_WALKUP_EXCEL_SHEET,
            CURRENT_INC_CREATE_URL,
            CURRENT_INSTANCE_URL,
            CURRENT_HARDWARE_HOME_URL,
            CURRENT_MY_TASK_LIST_URL,
            CURRENT_COMMENT_TEXT,
            CURRENT_NEW_STARTER_COMMENT_TEXT,
            CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT,
            CURRENT_RETURN_EXCEL_NOTE,
            CURRENT_NEW_KIT_ISSUED_BY,
            CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO,
            CURRENT_OPTION_UPDATE_RETURN_COMMENTS,
            CURRENT_OPTION_UPDATE_RETURN_LOCATION,
            CURRENT_OPTION_UPDATE_RETURN_STATE,
            CURRENT_OPTION_UPDATE_RETURN_SUBSTATE,
            CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL,
            CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES,
            CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET,
            CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL,
            CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE,
            CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO,
            CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE,
            CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS,
            hardware_location=CURRENT_HARDWARE_LOCATION,
        )

    def open_option_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Return stock update Option")
        win.geometry("760x360")
        win.minsize(680, 320)
        win.resizable(True, True)
        win.transient(self.root)

        pad = {"padx": 12, "pady": 8}
        ttk.Label(win, text="Return stock update Options").grid(row=0, column=0, sticky="w", **pad)
        ttk.Checkbutton(
            win,
            text="Return stock update: clear Assigned to",
            variable=self.option_clear_return_assigned_to_var,
        ).grid(row=1, column=0, sticky="w", padx=12, pady=(4, 8))
        ttk.Checkbutton(
            win,
            text="Return stock update: update Comments",
            variable=self.option_update_return_comments_var,
        ).grid(row=2, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="Return stock update: update Location",
            variable=self.option_update_return_location_var,
        ).grid(row=3, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="Return stock update: update State",
            variable=self.option_update_return_state_var,
        ).grid(row=4, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="Return stock update: update Substate",
            variable=self.option_update_return_substate_var,
        ).grid(row=5, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="Return stock update final: auto Update Excel",
            variable=self.option_auto_return_update_excel_var,
        ).grid(row=6, column=0, sticky="w", padx=12, pady=4)
        ttk.Label(
            win,
            text="Untick any item to skip that step in Return stock update flow.",
        ).grid(row=7, column=0, sticky="w", padx=12, pady=(8, 12))
        btn_row = ttk.Frame(win)
        btn_row.grid(row=8, column=0, sticky="e", padx=12, pady=(8, 10))
        ttk.Button(btn_row, text="Close", command=win.destroy).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btn_row, text="Apply Now", command=self.apply_option_now).grid(row=0, column=1)

        win.columnconfigure(0, weight=1)

    def open_new_starter_option_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("New Starter Option")
        win.geometry("760x400")
        win.minsize(680, 360)
        win.resizable(True, True)
        win.transient(self.root)

        pad = {"padx": 12, "pady": 8}
        ttk.Label(win, text="New Starter Options").grid(row=0, column=0, sticky="w", **pad)
        ttk.Checkbutton(
            win,
            text="New Starter: write Work notes",
            variable=self.option_new_starter_write_work_notes_var,
        ).grid(row=1, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="New Starter: update ticket page",
            variable=self.option_new_starter_update_ticket_var,
        ).grid(row=2, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="New Starter: update New Kit Excel",
            variable=self.option_new_starter_update_new_kit_excel_var,
        ).grid(row=3, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="New Starter: set State = In use",
            variable=self.option_new_starter_set_state_in_use_var,
        ).grid(row=4, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="New Starter: set Assigned to = requester email",
            variable=self.option_new_starter_set_assigned_to_var,
        ).grid(row=5, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="New Starter: set Deployment Locale",
            variable=self.option_new_starter_set_deployment_locale_var,
        ).grid(row=6, column=0, sticky="w", padx=12, pady=4)
        ttk.Checkbutton(
            win,
            text="New Starter: write asset Comments",
            variable=self.option_new_starter_write_asset_comments_var,
        ).grid(row=7, column=0, sticky="w", padx=12, pady=4)
        ttk.Label(
            win,
            text="Untick any item to skip that step in New Starter flow.",
        ).grid(row=8, column=0, sticky="w", padx=12, pady=(8, 12))
        btn_row = ttk.Frame(win)
        btn_row.grid(row=9, column=0, sticky="e", padx=12, pady=(8, 10))
        ttk.Button(btn_row, text="Close", command=win.destroy).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btn_row, text="Apply Now", command=self.apply_new_starter_option_now).grid(row=0, column=1)

        win.columnconfigure(0, weight=1)

    def apply_settings_now(self):
        global CURRENT_HARDWARE_LOCATION
        hardware_location = self.settings_hardware_location_var.get().strip()
        if not hardware_location:
            self.append("ERROR: Hardware Location cannot be empty.")
            return
        global CURRENT_WALKUP_EXCEL_SHEET
        walkup_sheet = self.settings_walkup_excel_sheet_var.get().strip()
        if not walkup_sheet:
            self.append("ERROR: Walkup Excel worksheet name cannot be empty.")
            return
        CURRENT_WALKUP_EXCEL_SHEET = walkup_sheet
        sheet_mapping = {
            choice: var.get().strip()
            for choice, var in self.settings_excel_sheet_vars.items()
        }
        if not all(sheet_mapping.values()):
            self.append("ERROR: Excel worksheet names cannot be empty.")
            return
        EXCEL_TARGET_SHEETS.update(sheet_mapping)
        global CURRENT_BUILD_ROOM_STOCK_URL, CURRENT_WALKUP_EXCEL_URL
        global CURRENT_INC_CREATE_URL
        global CURRENT_HARDWARE_HOME_URL, CURRENT_INSTANCE_URL
        global CURRENT_MY_TASK_LIST_URL
        excel_link = self.settings_excel_link_var.get().strip()
        walkup_excel_link = self.settings_walkup_excel_link_var.get().strip()
        inc_create_link = self.settings_inc_create_link_var.get().strip()
        instance_url = self.settings_instance_url_var.get().strip().rstrip("/")
        snow_link = self.settings_snow_link_var.get().strip()
        my_task_link = self.settings_my_task_link_var.get().strip()
        if excel_link:
            CURRENT_BUILD_ROOM_STOCK_URL = excel_link
        if walkup_excel_link:
            CURRENT_WALKUP_EXCEL_URL = walkup_excel_link
        if inc_create_link:
            CURRENT_INC_CREATE_URL = inc_create_link
        if instance_url:
            CURRENT_INSTANCE_URL = instance_url
            self.instance_var.set(instance_url)
        if snow_link:
            CURRENT_HARDWARE_HOME_URL = snow_link
        if my_task_link:
            CURRENT_MY_TASK_LIST_URL = my_task_link
        CURRENT_HARDWARE_LOCATION = hardware_location
        self._save_all_settings()
        self.on_substate_changed()
        self.append("Settings applied and saved.")

    def apply_input_now(self):
        global CURRENT_WALKUP_EXCEL_SHEET
        global CURRENT_COMMENT_TEXT, CURRENT_NEW_STARTER_COMMENT_TEXT, CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT
        global CURRENT_RETURN_EXCEL_NOTE, CURRENT_NEW_KIT_ISSUED_BY
        walkup_excel_sheet = self.settings_walkup_excel_sheet_var.get().strip()
        comment_text = self.settings_comment_text_var.get().strip()
        new_starter_comment_text = self.settings_new_starter_comment_text_var.get().strip()
        new_starter_refresh_check_text = (
            self.settings_new_starter_refresh_check_text_var.get().strip()
            or DEFAULT_NEW_STARTER_REFRESH_CHECK_TEXT
        )
        return_excel_note = self.settings_return_excel_note_var.get().strip() or DEFAULT_RETURN_EXCEL_NOTE
        new_kit_issued_by = self.settings_new_kit_issued_by_var.get().strip() or DEFAULT_NEW_KIT_ISSUED_BY
        if walkup_excel_sheet:
            CURRENT_WALKUP_EXCEL_SHEET = walkup_excel_sheet
        if comment_text:
            CURRENT_COMMENT_TEXT = comment_text
        if new_starter_comment_text:
            CURRENT_NEW_STARTER_COMMENT_TEXT = new_starter_comment_text
        CURRENT_NEW_STARTER_REFRESH_CHECK_TEXT = new_starter_refresh_check_text
        CURRENT_RETURN_EXCEL_NOTE = return_excel_note
        CURRENT_NEW_KIT_ISSUED_BY = new_kit_issued_by
        self._save_all_settings()
        self.on_substate_changed()
        self.append("Input applied and saved.")

    def apply_option_now(self):
        global CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO
        global CURRENT_OPTION_UPDATE_RETURN_COMMENTS, CURRENT_OPTION_UPDATE_RETURN_LOCATION
        global CURRENT_OPTION_UPDATE_RETURN_STATE, CURRENT_OPTION_UPDATE_RETURN_SUBSTATE
        global CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL
        CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO = bool(self.option_clear_return_assigned_to_var.get())
        CURRENT_OPTION_UPDATE_RETURN_COMMENTS = bool(self.option_update_return_comments_var.get())
        CURRENT_OPTION_UPDATE_RETURN_LOCATION = bool(self.option_update_return_location_var.get())
        CURRENT_OPTION_UPDATE_RETURN_STATE = bool(self.option_update_return_state_var.get())
        CURRENT_OPTION_UPDATE_RETURN_SUBSTATE = bool(self.option_update_return_substate_var.get())
        CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL = bool(self.option_auto_return_update_excel_var.get())
        self._save_all_settings()
        self.append("Return stock update options applied and saved.")
        self.append(
            "Option: clear Assigned to = "
            f"{'ON' if CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO else 'OFF'}"
        )
        self.append(
            "Option: update Comments = "
            f"{'ON' if CURRENT_OPTION_UPDATE_RETURN_COMMENTS else 'OFF'}"
        )
        self.append(
            "Option: update Location = "
            f"{'ON' if CURRENT_OPTION_UPDATE_RETURN_LOCATION else 'OFF'}"
        )
        self.append(
            "Option: update State = "
            f"{'ON' if CURRENT_OPTION_UPDATE_RETURN_STATE else 'OFF'}"
        )
        self.append(
            "Option: update Substate = "
            f"{'ON' if CURRENT_OPTION_UPDATE_RETURN_SUBSTATE else 'OFF'}"
        )
        self.append(
            "Option: auto Update Excel = "
            f"{'ON' if CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL else 'OFF'}"
        )

    def apply_new_starter_option_now(self):
        global CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES, CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET
        global CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL, CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE
        global CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO, CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE
        global CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS
        CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES = bool(self.option_new_starter_write_work_notes_var.get())
        CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET = bool(self.option_new_starter_update_ticket_var.get())
        CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL = bool(self.option_new_starter_update_new_kit_excel_var.get())
        CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE = bool(self.option_new_starter_set_state_in_use_var.get())
        CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO = bool(self.option_new_starter_set_assigned_to_var.get())
        CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE = bool(self.option_new_starter_set_deployment_locale_var.get())
        CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS = bool(self.option_new_starter_write_asset_comments_var.get())
        self._save_all_settings()
        self.append("New Starter options applied and saved.")
        self.append(
            "Option: write Work notes = "
            f"{'ON' if CURRENT_OPTION_NEW_STARTER_WRITE_WORK_NOTES else 'OFF'}"
        )
        self.append(
            "Option: update ticket page = "
            f"{'ON' if CURRENT_OPTION_NEW_STARTER_UPDATE_TICKET else 'OFF'}"
        )
        self.append(
            "Option: update New Kit Excel = "
            f"{'ON' if CURRENT_OPTION_NEW_STARTER_UPDATE_NEW_KIT_EXCEL else 'OFF'}"
        )
        self.append(
            "Option: set State = In use = "
            f"{'ON' if CURRENT_OPTION_NEW_STARTER_SET_STATE_IN_USE else 'OFF'}"
        )
        self.append(
            "Option: set Assigned to = requester email = "
            f"{'ON' if CURRENT_OPTION_NEW_STARTER_SET_ASSIGNED_TO else 'OFF'}"
        )
        self.append(
            "Option: set Deployment Locale = "
            f"{'ON' if CURRENT_OPTION_NEW_STARTER_SET_DEPLOYMENT_LOCALE else 'OFF'}"
        )
        self.append(
            "Option: write asset Comments = "
            f"{'ON' if CURRENT_OPTION_NEW_STARTER_WRITE_ASSET_COMMENTS else 'OFF'}"
        )

    def on_set_state_in_stock(self):
        self.run_action("Setting State to In stock (no save)...", self._set_state_in_stock)

    def _set_state_in_stock(self):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        if not asset_tag:
            raise RuntimeError("Asset Tag is required.")
        title, url = set_state_in_stock_no_save(instance, asset_tag)
        self.append("Edited (not saved): State = In stock")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")

    def on_apply_combo_no_save(self):
        self.run_action("Applying stock return update (no save)...", self._apply_combo_no_save)

    def _apply_combo_no_save(self):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        substate = self.substate_choice_var.get().strip() or "Pending disposal"
        if not asset_tag:
            raise RuntimeError("Asset Tag is required.")
        title, url, comment_line, model_text, assigned_to_value = apply_stock_comment_location_no_save(
            instance,
            asset_tag,
            substate,
            do_save=False,
            comment_template=CURRENT_COMMENT_TEXT,
            clear_assigned_to=CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO,
            update_comments=CURRENT_OPTION_UPDATE_RETURN_COMMENTS,
            update_location=CURRENT_OPTION_UPDATE_RETURN_LOCATION,
            update_state=CURRENT_OPTION_UPDATE_RETURN_STATE,
            update_substate=CURRENT_OPTION_UPDATE_RETURN_SUBSTATE,
        )
        self.last_model_var.set(model_text)
        self.last_returned_user_var.set(assigned_to_value or "")
        if CURRENT_OPTION_UPDATE_RETURN_STATE:
            self.append("Edited: State = In stock")
        else:
            self.append("Skipped: State update disabled")
        if CURRENT_OPTION_UPDATE_RETURN_SUBSTATE:
            self.append(f"Edited: Substate = {substate}")
        else:
            self.append("Skipped: Substate update disabled")
        if CURRENT_OPTION_UPDATE_RETURN_COMMENTS:
            self.append(f"Edited: Comments += {comment_line}")
        else:
            self.append("Skipped: Comments update disabled")
        if CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO:
            self.append("Edited: Assigned to = (cleared)")
        else:
            self.append("Kept: Assigned to unchanged")
        if CURRENT_OPTION_UPDATE_RETURN_LOCATION:
            self.append(f"Edited: Location = {CURRENT_HARDWARE_LOCATION}")
        else:
            self.append("Skipped: Location update disabled")
        self.append("Kept: Deployment Locale unchanged")
        self.append(f"Model captured: {model_text}")
        self.append("No save: Update button not clicked")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")

    def on_apply_combo_save(self):
        self.run_action("Applying stock return update (save)...", self._apply_combo_save)

    def _apply_combo_save(self):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        substate = self.substate_choice_var.get().strip() or "Pending disposal"
        if not asset_tag:
            raise RuntimeError("Asset Tag is required.")
        title, url, comment_line, model_text, assigned_to_value = apply_stock_comment_location_no_save(
            instance,
            asset_tag,
            substate,
            do_save=True,
            comment_template=CURRENT_COMMENT_TEXT,
            clear_assigned_to=CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO,
            update_comments=CURRENT_OPTION_UPDATE_RETURN_COMMENTS,
            update_location=CURRENT_OPTION_UPDATE_RETURN_LOCATION,
            update_state=CURRENT_OPTION_UPDATE_RETURN_STATE,
            update_substate=CURRENT_OPTION_UPDATE_RETURN_SUBSTATE,
        )
        self.last_model_var.set(model_text)
        self.last_returned_user_var.set(assigned_to_value or "")
        if CURRENT_OPTION_UPDATE_RETURN_STATE:
            self.append("Edited: State = In stock")
        else:
            self.append("Skipped: State update disabled")
        if CURRENT_OPTION_UPDATE_RETURN_SUBSTATE:
            self.append(f"Edited: Substate = {substate}")
        else:
            self.append("Skipped: Substate update disabled")
        if CURRENT_OPTION_UPDATE_RETURN_COMMENTS:
            self.append(f"Edited: Comments += {comment_line}")
        else:
            self.append("Skipped: Comments update disabled")
        if CURRENT_OPTION_CLEAR_RETURN_ASSIGNED_TO:
            self.append("Edited: Assigned to = (cleared)")
        else:
            self.append("Kept: Assigned to unchanged")
        if CURRENT_OPTION_UPDATE_RETURN_LOCATION:
            self.append(f"Edited: Location = {CURRENT_HARDWARE_LOCATION}")
        else:
            self.append("Skipped: Location update disabled")
        self.append("Kept: Deployment Locale unchanged")
        self.append(f"Model captured: {model_text}")
        self.append("Update clicked: changes saved")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")
        if CURRENT_OPTION_AUTO_RETURN_UPDATE_EXCEL:
            self.append("Proceeding to Update Excel...")
            self._excel_testing()
        else:
            self.append("Skipped: Auto Update Excel disabled")
        self.append("Return stock update completed. Checking group Refresh tickets for this returned device (read only)...")
        try:
            self._lookup_return_device(instance, asset_tag)
        except Exception as exc:
            raise RuntimeError("Return stock update already completed, but return-ticket lookup failed. Do not rerun the stock update just to repeat this lookup. " + str(exc)) from exc

    def on_check_return_device_tickets(self):
        self.run_action("Checking returned device against group Refresh tickets (read only)...", self._check_return_device_tickets)

    def _check_return_device_tickets(self):
        asset_tag = self.asset_var.get().strip()
        if not asset_tag:
            raise RuntimeError("Asset tag / Serial Number is required for the return-ticket check.")
        self._lookup_return_device(self.instance_var.get().strip(), asset_tag)

    def _lookup_return_device(self, instance, asset_tag):
        started = time.monotonic()
        snapshot = self._get_return_ticket_cache(instance)
        self._ui_queue.put(self._paint_return_ticket_cache)
        result = find_return_device_tickets_rest(instance, asset_tag, ticket_rows=snapshot["rows"])
        result["cache_updated_at"] = snapshot["updated_at"]
        self.append(f"Return ticket check: {result['lookup_mode']} ({time.monotonic() - started:.1f}s).")
        self.append(f"Returned device {result['serial']}: {len(result['matches'])} matching ticket(s), {result['checked_count']} checked, {result['unavailable_count']} with unavailable Serial Number.")
        for row in result["matches"]:
            self.append(f"Return ticket match: {row['number']} | Requested for: {row.get('requested_for') or '(unavailable)'} | Assigned to: {row.get('assigned_to') or '(unassigned)'} | Old Serial Number: {row.get('serial') or '(unavailable)'}")
        self._ui_queue.put(lambda: self.show_return_device_matches(result))

    def show_return_device_matches(self, result):
        summary = f"Returned Serial Number: {result['serial']} | Checked tickets: {result['checked_count']}"
        if result.get("cache_updated_at"):
            stamp = datetime.fromtimestamp(result["cache_updated_at"]).strftime("%d/%m/%Y %H:%M:%S")
            summary += f" | Cache updated: {stamp}. Ticket status may have changed; use Return Ticket List > Refresh List to update."
        if result["unavailable_count"]:
            summary += f" | Incomplete: {result['unavailable_count']} ticket Serial Number(s) unavailable. More matches may exist."
        if result["matches"]:
            win = tk.Toplevel(self.root)
            win.title("Returned device - Matching tickets (Cached / Read Only)")
            win.geometry("850x400")
            win.transient(self.root)
            ttk.Label(win, text=summary, wraplength=810).pack(anchor="w", padx=12, pady=8)
            copy_text = "\n".join(
                f"{row.get('number') or '(unavailable)'} | Assigned to: {row.get('assigned_to') or '(unassigned)'}"
                for row in result["matches"]
            )
            copy_box = ttk.Frame(win)
            copy_box.pack(side="bottom", fill="x", padx=12, pady=(0, 12))
            copy_text_widget = tk.Text(copy_box, height=min(len(result["matches"]), 6), wrap="none")
            copy_text_widget.insert("1.0", copy_text)
            # Read-only, but still selectable for copy and paste.
            copy_text_widget.bind("<Key>", lambda event: None if (event.state & 0x4 and event.keysym.lower() in ("c", "a")) else "break")
            copy_text_widget.pack(side="left", fill="x", expand=True)

            def copy_matches():
                self.root.clipboard_clear()
                self.root.clipboard_append(copy_text)
                self.append("Copied matching Ticket Number / Assigned to to clipboard.")

            ttk.Button(copy_box, text="Copy", command=copy_matches).pack(side="right", padx=(8, 0))
            table = self._build_return_cache_table(win)
            for row in result["matches"]:
                table.insert("", "end", values=tuple(row.get(key) or "(unavailable)" for key in ReturnTicketSessionCache.fields))
        elif result["unavailable_count"]:
            messagebox.showwarning("Return ticket check - Incomplete", summary + "\nNo match in the tickets that could be read; this is not a confirmed no-match result.", parent=self.root)
        else:
            # Confirmed no-match: record in Status only, no popup.
            self.append("Return ticket check: no matching ticket found. " + summary)

    def on_excel_testing(self):
        self.run_action("Testing Excel web update...", self._excel_web_testing)

    def _excel_web_testing(self):
        self._excel_testing(use_web=True)

    def _excel_testing(self, use_web: bool = False):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        chosen_sheet = self.excel_sheet_choice_var.get().strip()
        target_sheet = EXCEL_TARGET_SHEETS.get(chosen_sheet, "Unknown")
        if target_sheet == "Unknown":
            raise RuntimeError("Unknown Excel selection.")
        if not asset_tag:
            raise RuntimeError("Asset Tag is required.")
        model_raw = self.last_model_var.get().strip()
        if not model_raw:
            model_raw = get_field_in_record_text(instance, asset_tag, "alm_hardware.model").strip()
            if model_raw:
                self.last_model_var.set(model_raw)
        asset_value = sanitize_model_for_excel(model_raw)
        serial_value = asset_tag
        returned_user = self.last_returned_user_var.get().strip()
        if not returned_user:
            returned_user = get_field_in_record_text(instance, asset_tag, "alm_hardware.assigned_to").strip()
            if returned_user:
                self.last_returned_user_var.set(returned_user)
        note_prefix = (CURRENT_RETURN_EXCEL_NOTE or DEFAULT_RETURN_EXCEL_NOTE).strip()
        note_value = f"{note_prefix} {returned_user}".strip() if returned_user else ""
        if not asset_value:
            asset_value = serial_value
        if use_web:
            confirmed = threading.Event()
            answer = {"proceed": False}
            def ask():
                try:
                    answer["proceed"] = messagebox.askyesno(
                        "Update Excel - Web Test",
                        f"Build Room Stock.xlsx\nSheet: {target_sheet}\nAsset: {asset_value}\n"
                        f"Serial Number: {serial_value}\nDate: {datetime.now().strftime('%d/%m/%Y')}\n"
                        f"Note: {note_value}\n\n"
                        "This will append one real row in Excel for the web.\n"
                        "Other users' cursor detection is not verified.\n"
                        "Only continue if this sheet is not being edited by another user.\n"
                        "No ServiceNow update or email will be performed. Continue?",
                        parent=self.root, default=messagebox.NO,
                    )
                finally:
                    confirmed.set()
            self._ui_queue.put(ask)
            confirmed.wait()
            if not answer["proceed"]:
                self.append("Excel web test cancelled; no Excel data written.")
                return
            from excel_web_update import append_build_room_web
            values = [asset_value, serial_value, datetime.now().strftime("%d/%m/%Y"), note_value]
            with _EXCEL_LOCK:
                result = with_browser(lambda browser: append_build_room_web(browser, target_sheet, values))
        else:
            result = _run_excel_testing_update(target_sheet, asset_value, serial_value, note_value)
        self.append(f"Excel updated: {chosen_sheet}")
        self.append(f"Asset value written: {asset_value}")
        self.append(f"Serial value written: {serial_value}")
        self.append(f"D note written: {note_value or '-'}")
        self.append(f"Write target: {result}")

    def on_apply_substate_only_no_save(self):
        self.run_action("Applying Substate only (no save)...", self._apply_substate_only_no_save)

    def _apply_substate_only_no_save(self):
        instance = self.instance_var.get().strip().rstrip("/")
        asset_tag = self.asset_var.get().strip()
        substate = self.substate_choice_var.get().strip() or "Pending disposal"
        if not asset_tag:
            raise RuntimeError("Asset Tag is required.")
        title, url, chosen_substate = apply_substate_only_no_save(instance, asset_tag, substate)
        self.append("Edited (not saved): State = In stock")
        self.append(f"Edited (not saved): Substate = {chosen_substate}")
        self.append(f"Title: {title}")
        self.append(f"URL: {url}")

    def run_action(self, start_msg: str, action):
        action_name = action.__name__
        if action_name in self._active_actions:
            self.append("This action is already running.")
            return
        values = {str(var.variable): var.get() for var in self._background_variables}
        self._active_actions.add(action_name)
        self.append(start_msg)
        def worker():
            self._action_context.values = values
            try:
                action()
                progress = getattr(self._action_context, "progress", None)
                if progress:
                    progress.finish()
            except Exception as exc:
                progress = getattr(self._action_context, "progress", None)
                if progress:
                    progress.fail(str(exc))
                self.append(f"ERROR: {exc}")
            finally:
                self._ui_queue.put(lambda: self._active_actions.discard(action_name))
                del self._action_context.values
        threading.Thread(target=worker, daemon=True).start()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
