import os
import re
import sys
import time
import requests
from urllib.parse import urlparse
from dotenv import load_dotenv
import gspread
from google.oauth2.service_account import Credentials
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

# Ensure UTF-8 output on Windows terminal
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

load_dotenv()

SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "1h0Yc_j7U3OgNGlRliMfLj5dWEmxwcjq-wOM8FjX2_cc")
WORKSHEET_NAME = None

STANDARDIZED_HEADERS = [
    "Category",
    "Name",
    "Address",
    "WhatsApp Number",
    "Email",
    "Website",
    "Rating",
    "Reviews",
    "Lead Tag",
    "WhatsApp Status",
    "Email Status"
]


def get_sheet():
    """Authenticates and loads the target Google Sheet, ensuring headers are complete."""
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

    sheet = client.open_by_key(SHEET_ID).worksheet(WORKSHEET_NAME) if WORKSHEET_NAME else client.open_by_key(SHEET_ID).sheet1

    # Ensure standardized header row exists
    try:
        current_headers = sheet.row_values(1)
        if not current_headers or "Email" not in current_headers or "WhatsApp Status" not in current_headers:
            sheet.update("A1:K1", [STANDARDIZED_HEADERS])
    except Exception:
        pass

    return sheet


def clear_sheet_data():
    """Completely clears all data rows from the Google Sheet and resets standard headers."""
    sheet = get_sheet()
    sheet.clear()
    sheet.update("A1:K1", [STANDARDIZED_HEADERS])
    return True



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


def clean_text(val):
    """Strips leading/trailing icons and excess whitespace."""
    if not val:
        return ""
    cleaned = re.sub(r"[\ue000-\uf8ff]", "", str(val))
    return cleaned.strip().replace("\n", ", ")


def extract_emails_from_text(text):
    """Extracts clean, valid email addresses from raw text/HTML, filtering false positives."""
    if not text:
        return []
    pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    found = re.findall(pattern, text)
    cleaned = []
    ignored_exts = ('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.css', '.js')
    ignored_domains = ('sentry.io', 'example.com', 'schema.org', 'wixpress.com', 'domain.com', 'w3.org')
    
    for e in found:
        e_l = e.lower().strip()
        if not any(e_l.endswith(ext) for ext in ignored_exts) and not any(d in e_l for d in ignored_domains):
            if e_l not in cleaned:
                cleaned.append(e_l)
    return cleaned


def scrape_website_email(website_url):
    """Fast scan of website homepage & /contact for business email."""
    if not website_url or website_url.lower() in ["none", "n/a", ""]:
        return ""

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    emails = []

    # 1. Homepage scan
    try:
        resp = requests.get(website_url, timeout=3.5, headers=headers)
        if resp.status_code == 200:
            emails.extend(extract_emails_from_text(resp.text))
    except Exception:
        pass

    if emails:
        return emails[0]

    # 2. Contact page scan fallback
    try:
        base = website_url.rstrip("/")
        for path in ["/contact", "/contact-us", "/about", "/about-us"]:
            contact_url = base + path
            resp = requests.get(contact_url, timeout=3.0, headers=headers)
            if resp.status_code == 200:
                found = extract_emails_from_text(resp.text)
                if found:
                    return found[0]
    except Exception:
        pass

    return ""


def analyze_website(url):
    """Analyzes a website URL to classify:
    - 'No Website' (Hot Lead 🔥)
    - 'Social Media / Directory' (Facebook, Instagram, Zomato, Justdial, Linktree, etc. -> Hot Lead 🔥)
    - 'Free Builder' (Wix, Wordpress, Google Sites, Canva, etc. -> Target Lead ⚠️)
    - 'Broken / Inactive' (404, 500, SSL/Connection error -> Target Lead ⚠️)
    - 'Active Custom Website' (✓ Non-target)
    """
    if not url:
        return {
            "status": "NO_WEBSITE",
            "tag": "🔥 No Website",
            "is_target": True
        }

    url_str = str(url).strip()
    try:
        parsed = urlparse(url_str if "://" in url_str else "https://" + url_str)
        hostname = (parsed.netloc or "").lower()
        if hostname.startswith("www."):
            hostname = hostname[4:]
        elif hostname.startswith("m."):
            hostname = hostname[2:]
    except Exception:
        hostname = url_str.lower()

    # 1. Social Media Profiles (Facebook, Instagram, Linktree, etc.)
    social_platforms = {
        "facebook.com": "Facebook",
        "fb.com": "Facebook",
        "fb.me": "Facebook",
        "instagram.com": "Instagram",
        "instagr.am": "Instagram",
        "linktr.ee": "Linktree",
        "bio.link": "Bio.link",
        "beacons.ai": "Beacons",
        "taplink.cc": "Taplink",
        "taplink.at": "Taplink",
        "lnk.bio": "Lnk.bio",
        "campsite.bio": "Campsite",
        "heylink.me": "Heylink",
        "youtube.com": "YouTube",
        "linkedin.com": "LinkedIn",
        "twitter.com": "Twitter/X",
        "x.com": "Twitter/X",
        "wa.me": "WhatsApp Link",
        "api.whatsapp.com": "WhatsApp Link"
    }
    for domain, platform_name in social_platforms.items():
        if hostname == domain or hostname.endswith("." + domain):
            return {
                "status": "SOCIAL_PROFILE",
                "tag": f"🔥 Only {platform_name} (No Website)",
                "is_target": True
            }

    # 2. Food / Local Directories (Zomato, Swiggy, Justdial, Magicpin, IndiaMART, etc.)
    directory_platforms = {
        "zomato.com": "Zomato",
        "swiggy.com": "Swiggy",
        "magicpin.in": "MagicPin",
        "dineout.co.in": "Dineout",
        "eazydiner.com": "EazyDiner",
        "justdial.com": "Justdial",
        "indiamart.com": "IndiaMART",
        "tradeindia.com": "TradeIndia",
        "sulekha.com": "Sulekha",
        "yellowpages.com": "YellowPages",
        "tripadvisor.com": "TripAdvisor",
        "tripadvisor.in": "TripAdvisor",
        "google.com": "Google Listing",
        "maps.google.com": "Maps Listing"
    }
    for domain, dir_name in directory_platforms.items():
        if hostname == domain or hostname.endswith("." + domain):
            return {
                "status": "DIRECTORY_PROFILE",
                "tag": f"🔥 Only {dir_name} (No Website)",
                "is_target": True
            }

    # 3. Free / Subdomain Website Builders
    free_builders = [
        "business.site", "wixsite.com", "wordpress.com", "weebly.com",
        "site123.me", "blogspot.com", "carrd.co", "sites.google.com",
        "jimdosite.com", "strikingly.com", "webnode.com", "mystrikingly.com",
        "canva.site", "myshopify.com", "godaddysites.com"
    ]
    for b in free_builders:
        if hostname == b or hostname.endswith("." + b):
            builder_name = b.split('.')[0].capitalize()
            return {
                "status": "FREE_BUILDER",
                "tag": f"⚠️ Free {builder_name} Site",
                "is_target": True
            }

    # 4. Quick HTTP reachability check for broken sites (timeout 3s)
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.head(url, timeout=3.0, headers=headers, allow_redirects=True)
        if resp.status_code >= 400:
            return {
                "status": "BROKEN",
                "tag": f"⚠️ Broken Site (HTTP {resp.status_code})",
                "is_target": True
            }
    except Exception:
        try:
            resp = requests.get(url, timeout=3.0, headers=headers, stream=True)
            if resp.status_code >= 400:
                return {
                    "status": "BROKEN",
                    "tag": f"⚠️ Broken Site (HTTP {resp.status_code})",
                    "is_target": True
                }
        except Exception:
            return {
                "status": "BROKEN",
                "tag": "⚠️ Broken/Inactive Site",
                "is_target": True
            }

    # 5. Genuine custom active website
    return {
        "status": "ACTIVE_WEBSITE",
        "tag": "✓ Has Custom Website",
        "is_target": False
    }


def start_scraper_driver(headless=True):
    """Initializes and returns a Chrome WebDriver optimized for Google Maps scraping."""
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--start-maximized")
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


def get_existing_phone_numbers(sheet):
    """Fetches all existing phone numbers from the Google Sheet to prevent duplicate leads."""
    try:
        records = sheet.get_all_records()
        existing_numbers = set()
        for r in records:
            phone_val = None
            for k, v in r.items():
                if any(p in k.lower() for p in ["phone", "whatsapp", "number", "mobile", "contact"]):
                    phone_val = v
                    break
            if phone_val:
                cleaned = clean_phone_number(phone_val)
                if cleaned:
                    existing_numbers.add(cleaned)
        return existing_numbers
    except Exception as e:
        print(f"[WARN] Could not retrieve existing numbers: {e}")
        return set()


def scrape_google_maps_leads(category_input, location_input, max_leads=10, filter_mode="TARGET_ONLY", min_rating=0.0, min_reviews=0, headless=True, log_callback=None):
    """Two-Phase Scraper with Smart Website, Email, Rating & Review Filters:
    - filter_mode="TARGET_ONLY": Collects ONLY businesses with No Website or Poor/Broken/Wix/Wordpress/Social sites.
    - filter_mode="NO_WEBSITE_ONLY": Collects ONLY businesses with zero website / social only.
    - filter_mode="ALL": Collects all businesses.
    - min_rating: Discards businesses with star rating below this threshold (e.g. 4.0).
    - min_reviews: Discards businesses with review count below this threshold (e.g. 20).
    """
    def log(msg):
        print(msg)
        if log_callback:
            try:
                log_callback(str(msg))
            except Exception:
                pass

    query = f"{category_input.strip()} in {location_input.strip()}"
    search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}/"

    log("\n" + "=" * 65)
    log(f"🔍 SEARCHING GOOGLE MAPS FOR: '{query}'")
    log(f"🎯 TARGET LEADS WANTED: {max_leads}")
    if filter_mode == "TARGET_ONLY":
        log("🛡️ WEBSITE FILTER: Only 'No Website' + 'Poor/Broken/Wix/Social Profiles'")
    elif filter_mode == "NO_WEBSITE_ONLY":
        log("🛡️ WEBSITE FILTER: Strictly 'No Website' / 'Social Profiles Only'")
    else:
        log("🛡️ WEBSITE FILTER: All Businesses (No Website Filter)")

    if min_rating > 0.0:
        log(f"⭐ MIN RATING REQUIRED: {min_rating}★ and above")
    if min_reviews > 0:
        log(f"📝 MIN REVIEWS REQUIRED: {min_reviews}+ reviews")
    log("=" * 65 + "\n")

    driver = start_scraper_driver(headless=headless)
    driver.get(search_url)
    time.sleep(4)

    # Handle consent dialog if present
    try:
        accept_btns = driver.find_elements(By.XPATH, '//button//span[contains(text(), "Accept all") or contains(text(), "I agree")]')
        if accept_btns:
            accept_btns[0].click()
            time.sleep(2)
    except Exception:
        pass

    place_items = []
    seen_hrefs = set()

    # Discover candidate listings
    target_urls_count = max(int(max_leads * 3.5), 35)
    log(f"[PHASE 1] Scrolling Google Maps to discover places (Target: {target_urls_count} listings)...")

    scroll_step = 0
    max_scroll_steps = 55
    stagnant_count = 0

    try:
        while len(place_items) < target_urls_count and scroll_step < max_scroll_steps:
            scroll_step += 1
            cards = driver.find_elements(By.XPATH, '//a[contains(@href, "/maps/place/")]')
            prev_total = len(place_items)

            for c in cards:
                try:
                    href = c.get_attribute("href")
                    name = c.get_attribute("aria-label")
                    if href and "/maps/place/" in href and href not in seen_hrefs:
                        seen_hrefs.add(href)
                        place_items.append({"name": name or "", "href": href})
                except Exception:
                    continue

            log(f"  [Scroll {scroll_step}] Discovered {len(place_items)} unique place listings...")

            if len(place_items) == prev_total:
                stagnant_count += 1
            else:
                stagnant_count = 0

            end_markers = driver.find_elements(By.XPATH, '//span[contains(text(), "You\'ve reached the end of the list") or contains(text(), "reached the end")]')
            if end_markers or stagnant_count >= 6:
                log("[INFO] Reached the end of available Google Maps listings in this location.")
                break

            if cards:
                driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'end'});", cards[-1])
            driver.execute_script("""
                var elements = document.querySelectorAll('div[role="feed"], div.m6QErb[aria-label], div.m6QErb');
                for (var el of elements) {
                    if (el.scrollHeight > el.clientHeight) {
                        el.scrollTop = el.scrollHeight;
                    }
                }
            """)
            time.sleep(1.8)

        log(f"\n[PHASE 1 COMPLETE] Discovered {len(place_items)} total listings to check.\n")

        log(f"[PHASE 2] Extracting details, analyzing websites, scraping emails & filtering (Target: {max_leads} qualified leads)...")
        leads = []

        for idx, p in enumerate(place_items, start=1):
            if len(leads) >= max_leads:
                break

            try:
                driver.get(p["href"])
                time.sleep(1.8)

                # Business Name
                name = clean_text(p["name"])
                h1s = driver.find_elements(By.XPATH, '//h1[contains(@class, "DUwDvf")] | //h1')
                for h in h1s:
                    txt = clean_text(h.text)
                    if txt and txt.lower() != "results":
                        name = txt
                        break

                # Category
                category = category_input
                cat_btns = driver.find_elements(By.XPATH, '//button[contains(@class, "DkEaL")] | //span[contains(@class, "fontBodyMedium")]')
                for c in cat_btns:
                    txt = clean_text(c.text)
                    if txt and len(txt) < 35 and not any(ch.isdigit() for ch in txt):
                        category = txt
                        break

                # Rating & Review Count
                rating = ""
                reviews = ""
                try:
                    r_el = driver.find_elements(By.XPATH, '//div[contains(@class, "F7nice")]//span[@aria-hidden="true"]')
                    if r_el and r_el[0].text.strip():
                        rating = r_el[0].text.strip()

                    rev_el = driver.find_elements(By.XPATH, '//div[contains(@class, "F7nice")]//span[contains(@aria-label, "reviews") or contains(text(), "(")]')
                    if rev_el:
                        rev_txt = rev_el[0].text.strip().replace("(", "").replace(")", "").replace(",", "").replace("reviews", "").strip()
                        reviews = rev_txt
                except Exception:
                    pass

                # Website URL
                website = ""
                try:
                    web_links = driver.find_elements(By.XPATH, '//a[@data-item-id="authority"] | //a[contains(@aria-label, "Website") or contains(@aria-label, "website")] | //a[contains(@data-tooltip, "website") or contains(@data-tooltip, "Website")]')
                    if web_links:
                        website = web_links[0].get_attribute("href") or ""
                except Exception:
                    pass

                # Phone & Address
                phone = ""
                address = ""
                email = ""
                buttons = driver.find_elements(By.XPATH, '//button[@data-item-id or contains(@aria-label, ":")] | //div[contains(@class, "Io6YTe")]')
                for b in buttons:
                    text = clean_text(b.text)
                    item_id = b.get_attribute("data-item-id") or ""
                    aria = b.get_attribute("aria-label") or ""

                    # Phone
                    if "phone" in item_id or "Phone" in aria or "tel:" in item_id:
                        p_c = clean_phone_number(text or aria.replace("Phone:", ""))
                        if p_c:
                            phone = p_c
                    elif not phone:
                        phone_match = re.search(r'(?:\+?91[\-\s]?)?[0]?[6-9]\d{4}[\-\s]?\d{5}', text)
                        if phone_match:
                            phone = clean_phone_number(phone_match.group(0))

                    # Address
                    if "address" in item_id or "Address" in aria:
                        a_txt = clean_text(text or aria.replace("Address:", ""))
                        if a_txt:
                            address = a_txt
                    elif not address and len(text) > 10 and any(w in text.lower() for w in ["road", "street", "nagar", "market", "chowk", "near", "pradesh", "india", "bhopal", "banda", "pune", "opp", "floor", "colony"]):
                        address = text

                    # Email in Maps info if present
                    if "@" in text and not email:
                        found_em = extract_emails_from_text(text)
                        if found_em:
                            email = found_em[0]

                if not address:
                    address = location_input

                # 1. Must have valid mobile number
                if not phone:
                    log(f"  [– SKIP] {name} (No valid mobile number)")
                    continue

                # 2. Analyze Website Quality & Apply Filters
                site_analysis = analyze_website(website)
                lead_tag = site_analysis["tag"]

                if filter_mode == "TARGET_ONLY":
                    if not site_analysis["is_target"]:
                        log(f"  [– FILTERED OUT] {name} -> Has custom website ({website[:30]}...)")
                        continue
                elif filter_mode == "NO_WEBSITE_ONLY":
                    if site_analysis["status"] not in ["NO_WEBSITE", "SOCIAL_PROFILE", "DIRECTORY_PROFILE"]:
                        log(f"  [– FILTERED OUT] {name} -> Has custom website ({website[:30]}...)")
                        continue

                # 3. Star Rating Filter
                if min_rating > 0.0:
                    try:
                        r_num = float(rating) if rating and rating != "N/A" else 0.0
                    except (ValueError, TypeError):
                        r_num = 0.0

                    if r_num < min_rating:
                        log(f"  [– FILTERED OUT] {name} -> Rating {r_num}★ is below minimum required {min_rating}★")
                        continue

                # 4. Review Count Filter
                if min_reviews > 0:
                    try:
                        clean_rev = int(re.sub(r'[^\d]', '', str(reviews))) if reviews else 0
                    except (ValueError, TypeError):
                        clean_rev = 0

                    if clean_rev < min_reviews:
                        log(f"  [– FILTERED OUT] {name} -> Review count ({clean_rev}) is below minimum required {min_reviews}")
                        continue

                # 5. Scrape email from website or social page if not found yet
                if not email and website:
                    email = scrape_website_email(website)

                lead_entry = {
                    "category": category,
                    "name": name,
                    "address": address,
                    "phone": phone,
                    "email": email or "None",
                    "website": website or "None",
                    "rating": rating or "N/A",
                    "reviews": reviews or "0",
                    "tag": lead_tag
                }
                leads.append(lead_entry)
                email_display = f" | Email: {email}" if email else ""
                log(f"  [✓ QUALIFIED LEAD {len(leads)}/{max_leads}] {name} | Phone: {phone}{email_display} | Rating: {rating or 'N/A'}★ ({reviews or '0'}) | {lead_tag}")

            except Exception as ex:
                continue

    finally:
        driver.quit()

    log(f"\n[SUMMARY] Successfully scraped {len(leads)} target leads meeting your filter criteria.")
    return leads


def push_leads_to_sheet(leads):
    """Pushes a list of qualified leads into Google Sheet with deduplication."""
    if not leads:
        print("[INFO] No leads to push.")
        return 0

    print("\n[INFO] Connecting to Google Sheet...")
    sheet = get_sheet()
    existing_phones = get_existing_phone_numbers(sheet)
    print(f"[INFO] Found {len(existing_phones)} existing contacts in sheet (preventing duplicates).")

    new_rows = []
    duplicates_count = 0

    for lead in leads:
        clean_phone = clean_phone_number(lead["phone"])
        if not clean_phone:
            continue

        if clean_phone in existing_phones:
            print(f"[SKIP DUPLICATE] {lead['name']} ({clean_phone}) already in sheet.")
            duplicates_count += 1
            continue

        # Format: ['Category', 'Name', 'Address', 'WhatsApp Number', 'Email', 'Website', 'Rating', 'Reviews', 'Lead Tag', 'WhatsApp Status', 'Email Status']
        row_data = [
            lead.get("category", ""),
            lead.get("name", ""),
            lead.get("address", ""),
            str(clean_phone),
            lead.get("email", "None"),
            lead.get("website", "None"),
            str(lead.get("rating", "")),
            str(lead.get("reviews", "")),
            lead.get("tag", ""),
            "",  # WhatsApp Status empty / pending
            ""   # Email Status empty / pending
        ]
        new_rows.append(row_data)
        existing_phones.add(clean_phone)

    if new_rows:
        print(f"[INFO] Appending {len(new_rows)} qualified leads to Google Sheet...")
        sheet.append_rows(new_rows, value_input_option="USER_ENTERED")
        print(f"[SUCCESS] Successfully added {len(new_rows)} new qualified leads to your Google Sheet!")
    else:
        print("[INFO] All scraped leads were already present in the sheet. No new rows added.")

    return len(new_rows)


def run_interactive_scraper():
    """Interactive CLI interface for entering category, location, max lead count, and filters."""
    import db_manager
    print("=" * 65)
    print("     🚀 XWAKED SMART LEAD SCRAPER & QUALIFICATION SYSTEM")
    print("=" * 65)

    category = input("\n👉 Enter Business Category (e.g. Dermatologist, Gym, Cafe): ").strip()
    while not category:
        category = input("Please enter a valid category: ").strip()

    location = input("👉 Enter City / Address / Location (e.g. Bhopal, Madhya Pradesh): ").strip()
    while not location:
        location = input("Please enter a valid location: ").strip()

    count_input = input("👉 Enter Target Leads to scrape (default 15): ").strip()
    try:
        max_leads = int(count_input) if count_input else 15
    except ValueError:
        max_leads = 15

    print("\n" + "-" * 65)
    print("🎯 SELECT LEAD FILTER STRATEGY:")
    print("  1️⃣  🔥 Target Leads Only (NO Website + Broken/Wix/Social Profiles) [RECOMMENDED]")
    print("  2️⃣  🚫 Strictly NO WEBSITE / Social Profiles Only")
    print("  3️⃣  🌐 All Businesses (No Filter)")
    print("-" * 65)
    filter_choice = input("Enter filter choice (1/2/3, default 1): ").strip()

    if filter_choice == "2":
        filter_mode = "NO_WEBSITE_ONLY"
    elif filter_choice == "3":
        filter_mode = "ALL"
    else:
        filter_mode = "TARGET_ONLY"

    print("\n" + "-" * 65)
    print("⭐ RATING & REVIEW FILTERS (Optional):")
    print("  Press ENTER to skip or specify minimum thresholds:")
    r_input = input("👉 Minimum Star Rating (e.g. 4.0, 4.5, or ENTER for any): ").strip()
    try:
        min_rating = float(r_input) if r_input else 0.0
    except ValueError:
        min_rating = 0.0

    rev_input = input("👉 Minimum Reviews Count (e.g. 10, 25, 50, or ENTER for any): ").strip()
    try:
        min_reviews = int(rev_input) if rev_input else 0
    except ValueError:
        min_reviews = 0

    headless_choice = input("\n👉 Run Chrome headless in background? (y/n, default y): ").strip().lower()
    headless = headless_choice != "n"

    leads = scrape_google_maps_leads(
        category,
        location,
        max_leads=max_leads,
        filter_mode=filter_mode,
        min_rating=min_rating,
        min_reviews=min_reviews,
        headless=headless
    )

    # Push directly to primary Google Sheet
    added_count = push_leads_to_sheet(leads)
    return added_count


if __name__ == "__main__":
    run_interactive_scraper()


