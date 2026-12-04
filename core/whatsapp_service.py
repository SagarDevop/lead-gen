"""Client-scoped WhatsApp sending service reusing auto_whatsapp.py."""

import random
import threading
import time
from typing import Callable, Dict, Optional

import auto_whatsapp
from core.database import Database
from core.template_engine import validate_rendered_message


def run_client_campaign(
    db: Database,
    client_id: int,
    campaign_id: int,
    on_log: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[int, int], None]] = None,
    wait_for_qr_confirmation: Optional[Callable[[str], bool]] = None,
    stop_event: Optional[threading.Event] = None,
    check_replies: bool = False,
) -> Dict[str, int]:
    """Sends approved messages for a campaign using the existing Selenium WhatsApp Web engine."""

    def log(msg: str) -> None:
        if on_log:
            on_log(msg)

    campaign = db.get_campaign(client_id, campaign_id)
    if not campaign:
        raise ValueError("Campaign not found for this client.")

    recipients = [
        r for r in db.get_campaign_recipients(campaign_id)
        if r.get("is_approved", 1) == 1 and r.get("status") in ("Pending", "Failed")
    ]

    if not recipients:
        log("No approved pending recipients found in this campaign.")
        return {"sent": 0, "replied": 0, "failed": 0}

    min_delay = int(db.get_setting("anti_ban_min_delay", "6") or 6)
    max_delay = int(db.get_setting("anti_ban_max_delay", "10") or 10)
    if max_delay < min_delay:
        max_delay = min_delay

    db.update_campaign_status(client_id, campaign_id, "Running")
    log(f"Launching Chrome WebDriver for {len(recipients)} approved recipients...")
    driver = auto_whatsapp.start_driver()

    sent_count = 0
    replied_count = 0
    failed_count = 0

    try:
        driver.get("https://web.whatsapp.com")
        if wait_for_qr_confirmation:
            proceed = wait_for_qr_confirmation(
                "WhatsApp Web is open in Chrome. Confirm once you are logged in (scan QR if needed) to start sending."
            )
            if not proceed:
                db.update_campaign_status(client_id, campaign_id, "Paused")
                log("Campaign paused before sending.")
                return {"sent": 0, "replied": 0, "failed": 0}

        total = len(recipients)
        for idx, rec in enumerate(recipients, start=1):
            if stop_event and stop_event.is_set():
                db.update_campaign_status(client_id, campaign_id, "Paused")
                log("Campaign stopped by user.")
                break

            phone = auto_whatsapp.clean_phone_number(rec.get("phone", ""))
            if not phone:
                err = "Invalid mobile number"
                db.record_recipient_result(
                    client_id, campaign_id, rec["id"], rec["contact_id"],
                    rec["rendered_message"], "Failed", err
                )
                failed_count += 1
                log(f"[{idx}/{total}] SKIP {rec['contact_name']}: {err}")
                if on_progress:
                    on_progress(idx, total)
                continue

            msg = rec["rendered_message"]
            ok_valid, valid_err = validate_rendered_message(msg)
            if not ok_valid:
                db.record_recipient_result(
                    client_id, campaign_id, rec["id"], rec["contact_id"],
                    msg, "Failed", valid_err
                )
                failed_count += 1
                log(f"[{idx}/{total}] BLOCKED {rec['contact_name']}: {valid_err}")
                if on_progress:
                    on_progress(idx, total)
                continue

            log(f"[{idx}/{total}] Sending to {rec['contact_name']} ({phone})...")
            success, info = auto_whatsapp.send_whatsapp_message(
                driver, phone, msg, is_followup=check_replies
            )

            if info == "SESSION_LOGGED_OUT" and wait_for_qr_confirmation:
                log("WhatsApp Web session logged out. Waiting for QR re-login...")
                if wait_for_qr_confirmation("WhatsApp Web logged out. Scan the QR code in Chrome, then click Continue."):
                    success, info = auto_whatsapp.send_whatsapp_message(
                        driver, phone, msg, is_followup=check_replies
                    )

            if success:
                db.record_recipient_result(
                    client_id, campaign_id, rec["id"], rec["contact_id"],
                    msg, "Sent", ""
                )
                sent_count += 1
                log(f"  [SENT] {rec['contact_name']}")
                if idx < total and not (stop_event and stop_event.is_set()):
                    delay = random.randint(min_delay, max_delay)
                    log(f"  Waiting {delay}s (anti-ban delay)...")
                    for _ in range(delay):
                        if stop_event and stop_event.is_set():
                            break
                        time.sleep(1)
            elif info == "LEAD_REPLIED":
                db.record_recipient_result(
                    client_id, campaign_id, rec["id"], rec["contact_id"],
                    msg, "Replied", ""
                )
                replied_count += 1
                log(f"  [REPLIED] {rec['contact_name']} already replied in chat.")
            else:
                db.record_recipient_result(
                    client_id, campaign_id, rec["id"], rec["contact_id"],
                    msg, "Failed", info
                )
                failed_count += 1
                log(f"  [FAILED] {rec['contact_name']}: {info}")

            if on_progress:
                on_progress(idx, total)

        if not (stop_event and stop_event.is_set()):
            db.update_campaign_status(client_id, campaign_id, "Completed")

    finally:
        try:
            driver.quit()
        except Exception:
            pass

    return {"sent": sent_count, "replied": replied_count, "failed": failed_count}
