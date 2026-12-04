import os
import re
import sys
import time
import requests
from urllib.parse import quote_plus, urlparse
from dotenv import load_dotenv
import gspread
from google.oauth2.service_account import Credentials
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

# Ensure UTF-8 output on Windows terminal
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

load_dotenv()

SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "1h0Yc_j7U3OgNGlRliMfLj5dWEmxwcjq-wOM8FjX2_cc")
WORKSHEET_NAME = None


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


def extract_clean_emails(text):
    """Extracts valid, non-system email addresses from raw text."""
    if not text:
        return []
    pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    found = re.findall(pattern, text)
    cleaned = []
    ignored_exts = ('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.css', '.js')
    ignored_domains = ('sentry.io', 'example.com', 'schema.org', 'w3.org', 'google.com', 'wixpress.com', 'gstatic.com', 'domain.com')
    
    for e in found:
        e_l = e.lower().strip()
        if "%22" in e_l or "%20" in e_l:
            continue
        if not any(e_l.endswith(ext) for ext in ignored_exts) and not any(d in e_l for d in ignored_domains):
            if e_l not in cleaned:
                cleaned.append(e_l)
    return cleaned


def start_enricher_driver():
    """Initializes headless Chrome for deep search enrichment."""
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--disable-notifications")
    chrome_options.add_argument("--disable-infobars")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--lang=en-US")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-logging"])

    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=chrome_options)


def find_email_for_business(driver, name, location, website=""):
    """Deep searches for business email via Website, Social pages, and Search Engine."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    
    # 1. Check existing website / links if present
    if website and str(website).strip().lower() not in ["none", "n/a", ""]:
        try:
            resp = requests.get(website, timeout=3.5, headers=headers)
            if resp.status_code == 200:
                emails = extract_clean_emails(resp.text)
                if emails:
                    return emails[0]
        except Exception:
            pass

    # Clean location (take city name)
    city = location.split(",")[0].strip() if location else ""
    clean_name = re.sub(r"[^\w\s]", "", name).strip()

    # 2. Search queries on Google/Bing
    queries = [
        f'"{clean_name}" "{city}" "@gmail.com" OR email',
        f'"{clean_name}" "{city}" contact info'
    ]

    for q in queries:
        try:
            url = f"https://www.google.com/search?q={quote_plus(q)}&hl=en"
            driver.get(url)
            time.sleep(1.8)

            search_container = driver.find_elements(By.ID, "search")
            text = search_container[0].text if search_container else driver.find_element(By.TAG_NAME, "body").text
            emails = extract_clean_emails(text)
            if emails:
                return emails[0]

            # Also check top 2 result link URLs for mailto/contact
            result_links = driver.find_elements(By.XPATH, '//div[@id="search"]//a[contains(@href, "http")]')
            for link_el in result_links[:2]:
                link_url = link_el.get_attribute("href") or ""
                if link_url and not any(ign in link_url for ign in ["google.com", "youtube.com", "wikipedia.org"]):
                    try:
                        resp = requests.get(link_url, timeout=3.0, headers=headers)
                        if resp.status_code == 200:
                            found = extract_clean_emails(resp.text)
                            if found:
                                return found[0]
                    except Exception:
                        continue

        except Exception:
            pass

    return ""


def get_val(row, *possible_keys):
    """Case-insensitive and whitespace-tolerant value lookup for row dictionaries."""
    normalized = {re.sub(r"[\s_]+", "", str(k).lower()): v for k, v in row.items()}
    for key in possible_keys:
        norm_k = re.sub(r"[\s_]+", "", key.lower())
        if norm_k in normalized and normalized[norm_k] is not None:
            return str(normalized[norm_k]).strip()
    return ""


def enrich_sheet_emails():
    """Goes through all rows in Google Sheet where Email is missing and enriches them."""
    print("=" * 68)
    print("        🔎 XWAKED SHEET EMAIL FINDER & ENRICHER ENGINE")
    print("=" * 68)

    print("\n[INFO] Connecting to Google Sheet...")
    sheet = get_sheet()
    rows = sheet.get_all_records()
    headers = sheet.row_values(1)
    print(f"[INFO] Loaded {len(rows)} leads from sheet.")

    # Locate dynamic 'Email' column index
    email_col_idx = 5
    for col_i, h in enumerate(headers, start=1):
        if str(h).strip().lower() == "email":
            email_col_idx = col_i
            break

    # Count pending rows needing email
    pending_indices = []
    for idx, row in enumerate(rows, start=2):
        email_val = get_val(row, "Email", "Email Address", "Mail")
        if not email_val or email_val.lower() in ["none", "n/a", "null", ""]:
            pending_indices.append((idx, row))

    if not pending_indices:
        print("\n🎉 [ALL DONE] All leads in your Google Sheet already have an Email address!")
        return 0

    print(f"\n[TARGET] Found {len(pending_indices)} leads with missing emails. Starting enrichment...")
    
    driver = start_enricher_driver()
    enriched_count = 0
    not_found_count = 0

    try:
        for idx, row in pending_indices:
            name = get_val(row, "Name", "Business Name", "Company", "Title")
            address = get_val(row, "Address", "Location", "City")
            website = get_val(row, "Website", "Site", "Web")

            if not name:
                continue

            print(f"\n[ENRICHING] Row {idx}: {name} ({address[:30]}...)...")
            found_email = find_email_for_business(driver, name, address, website)

            if found_email:
                sheet.update_cell(idx, email_col_idx, found_email)
                print(f"  [✓ FOUND EMAIL] {name} -> {found_email}")
                enriched_count += 1
            else:
                print(f"  [– NO EMAIL FOUND] {name} -> (No public email listed on web)")
                not_found_count += 1

            time.sleep(1.2)

    finally:
        driver.quit()

def enrich_db_leads(log_callback=None):
    """Scans local database leads where Email is missing and enriches them."""
    def log(msg):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    log("=" * 65)
    log("        🔎 XWAKED LOCAL DATABASE EMAIL ENRICHER")
    log("=" * 65)

    import db_manager
    leads = db_manager.get_all_leads()
    pending_leads = [l for l in leads if l["email"] in ["None", "N/A", "", None] or not l["email"]]

    if not pending_leads:
        log("\n🎉 [ALL DONE] All leads in local database already have an Email!")
        return 0

    log(f"\n[TARGET] Found {len(pending_leads)} leads with missing emails. Starting enrichment...")
    driver = start_enricher_driver()
    enriched = 0
    not_found = 0

    try:
        for l in pending_leads:
            lead_id = l["id"]
            name = l["name"]
            address = l["address"]
            website = l["website"]

            log(f"\n[ENRICHING] {name} ({address[:30]}...)...")
            found = find_email_for_business(driver, name, address, website)

            if found:
                conn = db_manager.get_connection()
                c = conn.cursor()
                c.execute("UPDATE leads SET email = ? WHERE id = ?", (found, lead_id))
                conn.commit()
                conn.close()
                log(f"  [✓ FOUND EMAIL] {name} -> {found}")
                enriched += 1
            else:
                log(f"  [– NO EMAIL FOUND] {name} -> (No public email listed on web)")
                not_found += 1

            time.sleep(1.2)
    finally:
        driver.quit()

    log("\n" + "=" * 65)
    log(f"🎉 [ENRICHMENT COMPLETE] Newly Found: {enriched} | Not Found: {not_found}")
    log("=" * 65)
    return enriched


if __name__ == "__main__":
    enrich_sheet_emails()
