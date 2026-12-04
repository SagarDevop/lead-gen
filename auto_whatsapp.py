import os
import re
import sys
import time
import random

# Ensure UTF-8 output on Windows terminal for emojis
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

from dotenv import load_dotenv
import gspread
from google.oauth2.service_account import Credentials
import db_manager
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from webdriver_manager.chrome import ChromeDriverManager

load_dotenv()

# Configuration
SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "1h0Yc_j7U3OgNGlRliMfLj5dWEmxwcjq-wOM8FjX2_cc")
WORKSHEET_NAME = None


def cleanup_corrupted_profile(profile_path):
    """Removes 0-byte preference or JSON files that cause Chrome startup failures."""
    if not os.path.exists(profile_path):
        return
    for root, _, files in os.walk(profile_path):
        for file in files:
            file_lower = file.lower()
            if file_lower in ["preferences", "secure preferences", "local state"] or file_lower.endswith(".json"):
                full_path = os.path.join(root, file)
                try:
                    if os.path.isfile(full_path) and os.path.getsize(full_path) == 0:
                        os.remove(full_path)
                except Exception:
                    pass


def start_driver():
    """Initializes and returns an optimized Chrome WebDriver session."""
    chrome_options = Options()
    profile_path = os.path.abspath("chrome_profile")
    cleanup_corrupted_profile(profile_path)

    chrome_options.add_argument(f"--user-data-dir={profile_path}")
    chrome_options.add_argument("--disable-notifications")
    chrome_options.add_argument("--disable-infobars")
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-logging"])

    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=chrome_options)


def get_sheet():
    """Authenticates and loads the target Google Sheet."""
    service_account_file = "service_account.json"
    if not os.path.exists(service_account_file):
        raise FileNotFoundError(
            f"Missing '{service_account_file}' in {os.path.abspath('.')}.\n"
            "Please place your Google Cloud Service Account credentials JSON file named 'service_account.json' in this folder."
        )

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(service_account_file, scopes=scopes)
    client = gspread.authorize(creds)

    if WORKSHEET_NAME:
        return client.open_by_key(SHEET_ID).worksheet(WORKSHEET_NAME)
    return client.open_by_key(SHEET_ID).sheet1


def clean_phone_number(raw_number, default_country_code="91"):
    """Sanitizes and validates phone numbers:
    - Strips all non-numeric characters.
    - If 10 digits starting with [6-9], prepends 91 -> 918400491371.
    - If 11 digits starting with 0[6-9], replaces leading 0 with 91.
    - If 12 digits starting with 91[6-9], keeps intact.
    - Rejects landlines and invalid numbers.
    """
    cleaned = re.sub(r"[^\d]", "", str(raw_number).strip())
    if not cleaned:
        return ""
    
    # 10 digit check: must start with 6, 7, 8, or 9
    if len(cleaned) == 10:
        if cleaned[0] in "6789":
            return f"{default_country_code}{cleaned}"
        return ""
        
    # 11 digit with leading 0 check (084004...)
    elif len(cleaned) == 11 and cleaned.startswith("0"):
        core = cleaned[1:]
        if core[0] in "6789":
            return f"{default_country_code}{core}"
        return ""

    # 12 digit with country code check (9184004...)
    elif len(cleaned) == 12 and cleaned.startswith(default_country_code):
        core = cleaned[2:]
        if core[0] in "6789":
            return cleaned
        return ""

    return ""


def spin_text(text):
    """Parses Spintax syntax {opt1|opt2|opt3} recursively into unique, human-like variations."""
    if not text:
        return ""
    pattern = re.compile(r'\{([^{}]+)\}')
    while True:
        match = pattern.search(text)
        if not match:
            break
        choices = match.group(1).split('|')
        text = text[:match.start()] + random.choice(choices) + text[match.end():]
    return text


def generate_initial_message(category, name, address, rating="", reviews="", lead_tag=""):
    """Formats hyper-personalized initial outreach with Smart Mini-Audit hook + Spintax rotation."""
    category_clean = category.strip() if category else "your industry"
    name_clean = name.strip() if name else "your business"
    location_clean = address.strip() if address else "your area"

    # Build Smart Mini-Audit Observations
    audit_points = []
    
    # 1. Rating & Reputation observation
    if rating and rating not in ["N/A", "", "None", "0"]:
        try:
            r_val = float(rating)
            if r_val >= 4.0:
                rev_txt = f" with {reviews} Google reviews" if reviews and reviews not in ["0", "N/A", ""] else ""
                audit_points.append(f"{{Impressive|Great|Stellar}} {rating}★ rating{rev_txt} on Maps")
        except ValueError:
            pass

    # 2. Digital Presence / Website Status observation
    tag_lower = (lead_tag or "").lower()
    if "instagram" in tag_lower:
        audit_points.append("{Currently using only an Instagram link on your Maps profile|Only an Instagram page linked instead of a dedicated website}")
    elif "facebook" in tag_lower:
        audit_points.append("{Only a Facebook page linked on your Maps listing|Using Facebook instead of a dedicated website}")
    elif "zomato" in tag_lower or "justdial" in tag_lower:
        audit_points.append("{Currently only directory links on your Maps listing|No dedicated website linked to your Maps profile}")
    elif "free" in tag_lower or "wix" in tag_lower or "wordpress" in tag_lower:
        audit_points.append("{Website appears to be on a free builder domain|Currently using a free subdomain site}")
    elif "broken" in tag_lower:
        audit_points.append("{Website link on Google Maps appears inactive or having loading issues|Maps website link seems broken}")
    else:
        audit_points.append("{No dedicated website linked on Google Maps to showcase your services & capture enquiries|No official website on your Maps profile to convert visitors}")

def render_custom_message(template_str, name, category, address, phone="", rating="N/A", reviews="0", lead_tag="", sender_name=""):
    """Replaces all dynamic tags in the template and evaluates Spintax."""
    if not sender_name:
        sender_name = db_manager.get_setting("sender_name", "Xwaked Web Agency")

    name_clean = name.strip() if name else "there"
    category_clean = category.strip() if category else "your business"
    location_clean = address.strip() if address else "your area"
    rating_clean = rating.strip() if rating and rating != "N/A" else "4.9"
    reviews_clean = reviews.strip() if reviews and reviews != "0" else "many"

    rendered = (
        template_str
        .replace("{name}", name_clean)
        .replace("{category}", category_clean)
        .replace("{location}", location_clean)
        .replace("{phone}", str(phone))
        .replace("{rating}", rating_clean)
        .replace("{reviews}", reviews_clean)
        .replace("{lead_tag}", str(lead_tag))
        .replace("{sender_name}", sender_name)
    )
    return spin_text(rendered)


def generate_initial_message(category, name, address, rating="N/A", reviews="0", lead_tag="🔥 No Website", custom_template=None):
    """Generates Initial Pitch using saved custom template or default."""
    if not custom_template:
        custom_template = db_manager.get_template("template_wa_initial")
    return render_custom_message(custom_template, name, category, address, rating=rating, reviews=reviews, lead_tag=lead_tag)


def generate_followup_1(category, name, address, custom_template=None):
    """Formats Follow-Up 1 using saved custom template or default."""
    if not custom_template:
        custom_template = db_manager.get_template("template_wa_followup_1")
    return render_custom_message(custom_template, name, category, address)


def generate_followup_2(category, name, address, custom_template=None):
    """Formats Follow-Up 2 using saved custom template or default."""
    if not custom_template:
        custom_template = db_manager.get_template("template_wa_followup_2")
    return render_custom_message(custom_template, name, category, address)


def is_whatsapp_logged_out(driver):
    """Checks if WhatsApp Web was logged out or returned to QR screen."""
    try:
        qr = driver.find_elements(By.XPATH, '//canvas[@aria-label="Scan this QR code"] | //div[contains(text(), "Log out") or contains(text(), "Logged out")]')
        return len(qr) > 0
    except Exception:
        return False


def check_if_lead_replied(driver):
    """Smart Reply Detector:
    Scans the conversation window. If the contact has sent ANY incoming message
    (class 'message-in'), returns True so the bot never sends an automated follow-up.
    Returns None when the chat cannot be inspected safely.
    """
    try:
        # The chat input can render before the message history finishes loading.
        # Check more than one WhatsApp DOM shape before allowing a follow-up.
        time.sleep(2.0)
        incoming_selectors = [
            '//*[contains(concat(" ", normalize-space(@class), " "), " message-in ")] ',
            '//*[@data-testid="msg-container" and contains(@class, "message-in")]',
            '//*[@data-testid="msg-container"]//*[contains(@class, "message-in")]',
        ]
        for selector in incoming_selectors:
            if driver.find_elements(By.XPATH, selector.strip()):
                return True

        return False
    except Exception:
        return None


def send_whatsapp_message(driver, phone, message, is_followup=False):
    """Opens a chat dynamically and sends the formatted multiline message.
    Includes smart retry, extended grace period, and multi-selector DOM detection.
    """
    url = f"https://web.whatsapp.com/send?phone={phone}&type=phone_number"
    
    for attempt in range(2):  # Try twice if temporary timeout occurs
        driver.get(url)
        try:
            start_wait = time.time()
            msg_box = None

            while time.time() - start_wait < 22:
                # 1. Check for session logout
                if is_whatsapp_logged_out(driver):
                    return False, "SESSION_LOGGED_OUT"

                # 2. Check for invalid number / not on WhatsApp popup
                invalid_popups = driver.find_elements(
                    By.XPATH,
                    '//div[contains(text(), "Phone number shared via url is invalid") or contains(text(), "URL is invalid") or contains(text(), "couldn\'t find")]'
                )
                if invalid_popups:
                    try:
                        ok_btn = driver.find_element(By.XPATH, '//button//div[contains(text(), "OK")] | //button[contains(.,"OK")] | //div[@role="button"][contains(.,"OK")]')
                        ok_btn.click()
                    except Exception:
                        pass
                    return False, "Number not registered on WhatsApp"

                # 3. Check for chat input box across all WhatsApp Web DOM variations
                selectors = [
                    '//div[@contenteditable="true"][@data-tab="10"]',
                    '//div[@contenteditable="true"][@data-tab="6"]',
                    '//footer//div[@contenteditable="true"]',
                    '//div[@title="Type a message"]',
                    '//div[@role="textbox"][@contenteditable="true"]',
                    '//div[contains(@class, "lexical-rich-text-input")]//div[@contenteditable="true"]',
                    '//footer//p[contains(@class, "selectable-text")]/..'
                ]
                for sel in selectors:
                    boxes = driver.find_elements(By.XPATH, sel)
                    if boxes and boxes[0].is_displayed():
                        msg_box = boxes[0]
                        break

                if msg_box:
                    break

                time.sleep(0.6)

            if not msg_box:
                if is_whatsapp_logged_out(driver):
                    return False, "SESSION_LOGGED_OUT"
                
                # If first attempt timed out, retry once
                if attempt == 0:
                    time.sleep(1.5)
                    continue
                return False, "Chat box did not load (timeout)"

            # SMART REPLY DETECTION FOR FOLLOW-UPS
            if is_followup:
                reply_state = check_if_lead_replied(driver)
                if reply_state is True:
                    return False, "LEAD_REPLIED"
                if reply_state is None:
                    return False, "Reply check failed; message not sent"

            msg_box.click()
            time.sleep(0.3)

            # Type message with proper Shift+Enter for clean WhatsApp newlines
            lines = message.split("\n")
            for i, line in enumerate(lines):
                if line:
                    msg_box.send_keys(line)
                if i < len(lines) - 1:
                    msg_box.send_keys(Keys.SHIFT, Keys.ENTER)
                time.sleep(0.02)

            time.sleep(0.4)
            msg_box.send_keys(Keys.ENTER)
            time.sleep(1.2)

            return True, "Message sent"

        except Exception as e:
            if attempt == 1:
                return False, str(e)
            time.sleep(1.5)

    return False, "Chat box did not load (timeout)"


def get_val(row, *possible_keys):
    """Case-insensitive and whitespace-tolerant value lookup for row dictionaries."""
    normalized = {re.sub(r"[\s_]+", "", str(k).lower()): v for k, v in row.items()}
    for key in possible_keys:
        norm_k = re.sub(r"[\s_]+", "", key.lower())
        if norm_k in normalized and normalized[norm_k] is not None:
            return str(normalized[norm_k]).strip()
    return ""


def run_whatsapp_campaign(campaign_mode="INITIAL"):
    """Runs WhatsApp outreach with Smart Reply Detection:
    - 'INITIAL': Sends initial pitch to leads where WhatsApp Status is empty/pending.
    - 'FOLLOWUP_1': Checks chat for replies. If no reply, sends Follow-Up 1 to leads marked 'Sent'.
    - 'FOLLOWUP_2': Checks chat for replies. If no reply, sends Follow-Up 2 to leads marked 'Follow-Up 1 Sent'.
    """
    print("=" * 68)
    if campaign_mode == "INITIAL":
        print("     💬 XWAKED WHATSAPP BOT: INITIAL OUTREACH CAMPAIGN")
    elif campaign_mode == "FOLLOWUP_1":
        print("     🔄 XWAKED WHATSAPP BOT: SMART FOLLOW-UP 1 (WITH REPLY DETECTION)")
    elif campaign_mode == "FOLLOWUP_2":
        print("     🔥 XWAKED WHATSAPP BOT: FINAL FOLLOW-UP 2 (WITH REPLY DETECTION)")
    print("=" * 68)

    print("[INFO] Loading Google Sheet...")
    sheet = get_sheet()
    rows = sheet.get_all_records()
    headers = sheet.row_values(1)
    print(f"[INFO] Loaded {len(rows)} leads from sheet.")

    # Find dynamic WhatsApp Status column index
    status_col_idx = 10 if len(headers) >= 10 else 5
    for col_i, h in enumerate(headers, start=1):
        h_l = str(h).lower()
        if "whatsapp status" in h_l or ("status" in h_l and "email" not in h_l):
            status_col_idx = col_i
            break

    # Target lead qualification based on campaign mode
    target_rows = []
    for idx, row in enumerate(rows, start=2):
        status = get_val(row, "WhatsApp Status", "Whatsapp Status", "Status").lower()
        
        # Always skip leads already flagged as Replied, Converted, or DND
        if any(ign in status for ign in ["replied", "converted", "dnd", "not interested", "booked"]):
            continue

        if campaign_mode == "INITIAL":
            # Target leads with no status yet or 'pending'
            if status in ["", "pending", "failed", "failed: invalid/landline", "no email found"]:
                if "failed" not in status:
                    target_rows.append((idx, row, "INITIAL"))
        elif campaign_mode == "FOLLOWUP_1":
            # Target leads who received initial message ('sent')
            if status == "sent":
                target_rows.append((idx, row, "FOLLOWUP_1"))
        elif campaign_mode == "FOLLOWUP_2":
            # Target leads who received follow-up 1
            if "follow-up 1" in status or "followup 1" in status:
                target_rows.append((idx, row, "FOLLOWUP_2"))

    if not target_rows:
        print(f"\n[INFO] No qualifying leads found for '{campaign_mode}' campaign in sheet.")
        if campaign_mode == "FOLLOWUP_1":
            print("👉 (Tip: Run Initial Outreach first to mark leads as 'Sent' before sending Follow-Up 1).")
        return 0

    print(f"\n[TARGET] Found {len(target_rows)} leads ready for {campaign_mode} campaign.")

    driver = start_driver()
    print("[INFO] Chrome launched. Loading WhatsApp Web...")

    driver.get("https://web.whatsapp.com")
    input("\n>>> Press ENTER when WhatsApp Web is fully loaded & logged in: ")

    success_count = 0
    replied_count = 0
    fail_count = 0
    is_followup = campaign_mode in ["FOLLOWUP_1", "FOLLOWUP_2"]

    try:
        for idx, row, c_type in target_rows:
            category = get_val(row, "Category", "Business Category", "Type")
            name = get_val(row, "Name", "Business Name", "Company", "Title")
            address = get_val(row, "Address", "Location", "City")
            raw_phone = get_val(row, "WhatsApp Number", "Whatsapp Number", "whatsApp Number", "Phone", "Mobile", "Number", "Contact")
            rating = get_val(row, "Rating", "Google Rating", "Stars")
            reviews = get_val(row, "Reviews", "Review Count", "Total Reviews")
            lead_tag = get_val(row, "Lead Tag", "Tag", "Status Tag")
            phone = clean_phone_number(raw_phone)

            if not phone:
                print(f"[WARNING] Row {idx} ({name}) has invalid mobile ({raw_phone}). Skipping.")
                sheet.update_cell(idx, status_col_idx, "Failed: Invalid Mobile")
                fail_count += 1
                continue

            # Generate appropriate message
            if c_type == "INITIAL":
                message = generate_initial_message(category, name, address, rating=rating, reviews=reviews, lead_tag=lead_tag)
                next_status = "Sent"
            elif c_type == "FOLLOWUP_1":
                message = generate_followup_1(category, name, address)
                next_status = "Follow-Up 1 Sent"
            elif c_type == "FOLLOWUP_2":
                message = generate_followup_2(category, name, address)
                next_status = "Follow-Up 2 Sent"

            print(f"\n[SENDING {c_type}] Row {idx}: {name} ({phone})")
            success, info = send_whatsapp_message(driver, phone, message, is_followup=is_followup)

            if success:
                sheet.update_cell(idx, status_col_idx, next_status)
                print(f"  [SUCCESS ✓] Row {idx}: {next_status}!")
                success_count += 1
                
                # Anti-ban human delay (6 to 10 seconds)
                delay = random.randint(6, 10)
                print(f"  [DELAY] Waiting {delay}s before next message...")
                time.sleep(delay)

            elif info == "LEAD_REPLIED":
                sheet.update_cell(idx, status_col_idx, "🟢 Replied")
                print(f"  [🟢 ALERT] {name} has already replied in chat! Skipped follow-up & updated Sheet to '🟢 Replied'.")
                replied_count += 1
                time.sleep(1.5)

            elif info == "SESSION_LOGGED_OUT":
                print("\n" + "!" * 60)
                print("⚠️ [ALERT] WhatsApp Web logged out or disconnected!")
                print("👉 Please scan the QR code on the browser to log back in.")
                input(">>> Press ENTER once you are logged back into WhatsApp Web: ")
                
                # Retry
                print(f"[RETRYING] Row {idx}: {name}...")
                s_retry, info_retry = send_whatsapp_message(driver, phone, message, is_followup=is_followup)
                if s_retry:
                    sheet.update_cell(idx, status_col_idx, next_status)
                    print(f"  [SUCCESS ✓] Row {idx}: {next_status} on Retry!")
                    success_count += 1
                elif info_retry == "LEAD_REPLIED":
                    sheet.update_cell(idx, status_col_idx, "🟢 Replied")
                    print(f"  [🟢 ALERT] {name} has replied! Updated Sheet to '🟢 Replied'.")
                    replied_count += 1
                else:
                    sheet.update_cell(idx, status_col_idx, f"Failed: {info_retry[:50]}")
                    fail_count += 1
            else:
                sheet.update_cell(idx, status_col_idx, f"Failed: {info[:50]}")
                print(f"  [FAILED ✗] Row {idx}: {info}")
                fail_count += 1
                time.sleep(2)

    finally:
        print("\n" + "=" * 68)
        print(f"🎉 [{campaign_mode} FINISHED] Sent: {success_count} | 🟢 Replied Leads Flagged: {replied_count} | Failed: {fail_count}")
        print("=" * 68)
        driver.quit()

    return success_count


def run_whatsapp_db_campaign(campaign_mode="INITIAL"):
    """Runs WhatsApp outreach directly from local SQLite database leads."""
    leads = db_manager.get_pending_whatsapp_leads(campaign_mode)
    if not leads:
        print(f"\n[INFO] No qualifying leads found in local database for '{campaign_mode}' campaign.")
        if campaign_mode == "FOLLOWUP_1":
            print("👉 (Tip: Run Initial Outreach first to mark leads as 'Sent' before sending Follow-Up 1).")
        return 0

    print(f"\n[TARGET] Found {len(leads)} leads in local database ready for {campaign_mode} campaign.")
    driver = start_driver()
    print("[INFO] Chrome launched. Loading WhatsApp Web...")
    driver.get("https://web.whatsapp.com")
    input("\n>>> Press ENTER when WhatsApp Web is fully loaded & logged in: ")

    sent_count = 0
    replied_count = 0
    fail_count = 0

    try:
        for lead in leads:
            lead_id = lead["id"]
            name = lead["name"]
            category = lead["category"]
            address = lead["address"]
            phone = lead["phone"]
            rating = lead.get("rating", "N/A")
            reviews = lead.get("reviews", "0")
            lead_tag = lead.get("lead_tag", "🔥 No Website")

            if campaign_mode in ["INITIAL", "RETRY_FAILED"]:
                msg = generate_initial_message(category, name, address, rating=rating, reviews=reviews, lead_tag=lead_tag)
                next_status = "Sent"
                is_follow = False
            elif campaign_mode == "FOLLOWUP_1":
                msg = generate_followup_1(category, name, address)
                next_status = "Follow-Up 1 Sent"
                is_follow = True
            else:
                msg = generate_followup_2(category, name, address)
                next_status = "Follow-Up 2 Sent"
                is_follow = True

            print(f"\n[SENDING] {name} ({phone})...")
            success, info = send_whatsapp_message(driver, phone, msg, is_followup=is_follow)

            if success:
                db_manager.update_whatsapp_status(lead_id, next_status)
                print(f"  [SUCCESS ✓] {name}: {next_status}!")
                sent_count += 1
                delay = random.randint(8, 14)
                print(f"  [SAFE DELAY] Waiting {delay}s before next message...")
                time.sleep(delay)
            elif info == "LEAD_REPLIED":
                db_manager.update_whatsapp_status(lead_id, "🟢 Replied")
                print(f"  [🟢 ALERT] {name} has already replied! Marked as '🟢 Replied'.")
                replied_count += 1
                time.sleep(1.5)
            elif info == "SESSION_LOGGED_OUT":
                print("\n⚠️ [ALERT] WhatsApp Web logged out! Please scan QR code...")
                input(">>> Press ENTER once logged back in: ")
                s_retry, inf_retry = send_whatsapp_message(driver, phone, msg, is_followup=is_follow)
                if s_retry:
                    db_manager.update_whatsapp_status(lead_id, next_status)
                    print(f"  [SUCCESS ✓] {name}: {next_status} on Retry!")
                    sent_count += 1
                elif inf_retry == "LEAD_REPLIED":
                    db_manager.update_whatsapp_status(lead_id, "🟢 Replied")
                    replied_count += 1
                else:
                    db_manager.update_whatsapp_status(lead_id, f"Failed: {inf_retry[:35]}")
                    fail_count += 1
            else:
                db_manager.update_whatsapp_status(lead_id, f"Failed: {info[:35]}")
                print(f"  [FAILED ✗] {name}: {info}")
                fail_count += 1
                time.sleep(2)
    finally:
        print("\n" + "=" * 68)
        print(f"🎉 [{campaign_mode} CAMPAIGN FINISHED] Delivered: {sent_count} | Replied: {replied_count} | Failed: {fail_count}")
        print("=" * 68)
        driver.quit()

    return sent_count


def main():
    """Interactive CLI menu for WhatsApp Campaign Selection."""
    print("=" * 68)
    print("     💬 XWAKED WHATSAPP CAMPAIGN SELECTOR (GOOGLE SHEET)")
    print("=" * 68)
    print("Select WhatsApp Outreach Stage:")
    print("  1️⃣  💬 Initial Pitch Outreach (To Pending Leads in Sheet)")
    print("  2️⃣  🔄 Smart Follow-Up 1 (To 'Sent' Leads with Reply-Detection)")
    print("  3️⃣  🔥 Final Follow-Up 2 (To 'Follow-Up 1 Sent' Leads)")
    print("-" * 68)
    choice = input("Enter choice (1/2/3, default 1): ").strip()

    if choice == "2":
        run_whatsapp_campaign("FOLLOWUP_1")
    elif choice == "3":
        run_whatsapp_campaign("FOLLOWUP_2")
    else:
        run_whatsapp_campaign("INITIAL")


if __name__ == "__main__":
    main()


