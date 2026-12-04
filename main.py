"""
=============================================================================
🌟 XWAKED MULTI-CHANNEL LEAD GENERATION & OUTREACH SUITE (TERMINAL CLI)
=============================================================================
Primary Cloud Database: Google Sheets (service_account.json + GOOGLE_SHEET_ID)
Automated Workflow:
  Google Maps Scraper ➔ Google Sheet ➔ Email Enricher ➔ WhatsApp Bot ➔ Cold Email
"""

import os
import sys
import time
from dotenv import load_dotenv

# Ensure UTF-8 output on Windows terminal
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

load_dotenv()

import db_manager
import lead_scraper
import email_enricher
import auto_whatsapp
import auto_email
import export_leads

# Initialize local settings & templates if needed
db_manager.init_db()

SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "1h0Yc_j7U3OgNGlRliMfLj5dWEmxwcjq-wOM8FjX2_cc")


def get_sheet_stats():
    """Fetches real-time status counts directly from the primary Google Sheet."""
    try:
        sheet = lead_scraper.get_sheet()
        rows = sheet.get_all_records()
        total = len(rows)
        wa_sent = sum(1 for r in rows if "sent" in str(r.get("WhatsApp Status", "")).lower())
        wa_replied = sum(1 for r in rows if "replied" in str(r.get("WhatsApp Status", "")).lower())
        wa_pending = total - wa_sent - wa_replied
        email_sent = sum(1 for r in rows if "sent" in str(r.get("Email Status", "")).lower())
        email_has = sum(1 for r in rows if r.get("Email") and str(r.get("Email")).lower() not in ["none", "n/a", ""])
        email_pending = max(0, email_has - email_sent)

        return {
            "total": total,
            "wa_pending": max(0, wa_pending),
            "wa_sent": wa_sent,
            "wa_replied": wa_replied,
            "email_has": email_has,
            "email_pending": email_pending,
            "email_sent": email_sent,
            "connected": True
        }
    except Exception as e:
        return {"total": 0, "connected": False, "error": str(e)}


def print_banner(stats=None):
    if stats is None:
        stats = get_sheet_stats()

    print("\n" + "=" * 74)
    print("         🌟 XWAKED MULTI-CHANNEL OUTREACH AUTOMATION SYSTEM 🌟")
    print(f"      [Primary Cloud Database: Google Sheet | {SHEET_ID[:22]}...]")
    print("=" * 74)
    if stats.get("connected"):
        print(
            f" 📊 SHEET STATS: Total Leads: {stats['total']} | "
            f"WA Pending: {stats['wa_pending']} | WA Sent: {stats['wa_sent']} | "
            f"🟢 Replied: {stats['wa_replied']} | "
            f"With Email: {stats['email_has']} | Email Sent: {stats['email_sent']}"
        )
    else:
        print(f" ⚠️ GOOGLE SHEET: Connection check - {stats.get('error', 'Connecting...')}")
    print("=" * 74)


def google_sheet_manager():
    """Sub-menu for inspecting and managing the Google Sheet database."""
    while True:
        try:
            sheet = lead_scraper.get_sheet()
            rows = sheet.get_all_records()
        except Exception as e:
            print(f"❌ Error connecting to Google Sheet: {e}")
            input("\nPress ENTER to return...")
            return

        print("\n" + "=" * 74)
        print(f" 📊 GOOGLE SHEET LEADS MANAGER ({len(rows)} Total Leads)")
        print("=" * 74)
        print("  1️⃣  👀 View Recent Leads (First 15 Rows)")
        print("  2️⃣  🔍 Search Leads by Name / Category / Phone")
        print("  3️⃣  ⭐ Filter Leads by Min Rating & Reviews")
        print("  4️⃣  📊 Export Google Sheet to Styled Excel (.xlsx)")
        print("  5️⃣  📄 Export Google Sheet to CSV (.csv)")
        print("  6️⃣  🗑️ Clear / Delete All Google Sheet Data")
        print("  7️⃣  🔙 Back to Main Menu")
        print("-" * 74)

        choice = input("Enter choice (1-7): ").strip()

        if choice == "1":
            if not rows:
                print("ℹ️ Google Sheet is empty.")
            else:
                print("\n" + "-" * 74)
                print(f"{'#':<3} | {'Name':<20} | {'Rating':<7} | {'Reviews':<7} | {'Phone':<13} | {'WA Status':<12}")
                print("-" * 74)
                for idx, r in enumerate(rows[:15], 1):
                    name = str(r.get("Name", ""))[:20]
                    rating_val = str(r.get("Rating", "N/A"))[:7]
                    rev_val = str(r.get("Reviews", "0"))[:7]
                    phone = str(r.get("WhatsApp Number", ""))[:13]
                    wa_st = str(r.get("WhatsApp Status", ""))[:12]
                    print(f"{idx:<3} | {name:<20} | {rating_val:<7} | {rev_val:<7} | {phone:<13} | {wa_st:<12}")
            input("\nPress ENTER to continue...")

        elif choice == "2":
            term = input("👉 Enter search query: ").strip().lower()
            if term:
                matched = [
                    (idx, r) for idx, r in enumerate(rows, 1)
                    if term in str(r.get("Name", "")).lower()
                    or term in str(r.get("Category", "")).lower()
                    or term in str(r.get("WhatsApp Number", "")).lower()
                    or term in str(r.get("Email", "")).lower()
                ]
                print(f"\nFound {len(matched)} matching leads in Google Sheet:")
                for idx, r in matched[:20]:
                    print(f"  Row {idx}: {r.get('Name')} ({r.get('Category')}) - Rating: {r.get('Rating')}★ ({r.get('Reviews')} rev) | Phone: {r.get('WhatsApp Number')} | WA: {r.get('WhatsApp Status')}")
            input("\nPress ENTER to continue...")

        elif choice == "3":
            import re
            r_in = input("👉 Minimum Star Rating (e.g. 4.0, 4.5, or press ENTER for any): ").strip()
            min_r = float(r_in) if r_in else 0.0
            rev_in = input("👉 Minimum Reviews Count (e.g. 10, 50, or press ENTER for any): ").strip()
            min_rev = int(rev_in) if rev_in else 0

            matched = []
            for idx, r in enumerate(rows, 1):
                try:
                    r_val = float(r.get("Rating", 0)) if r.get("Rating") and str(r.get("Rating")) != "N/A" else 0.0
                except (ValueError, TypeError):
                    r_val = 0.0

                try:
                    clean_rev = int(re.sub(r'[^\d]', '', str(r.get("Reviews", 0)))) if r.get("Reviews") else 0
                except (ValueError, TypeError):
                    clean_rev = 0

                if (min_r == 0.0 or r_val >= min_r) and (min_rev == 0 or clean_rev >= min_rev):
                    matched.append((idx, r, r_val, clean_rev))

            print(f"\nFound {len(matched)} leads matching Rating >= {min_r}★ and Reviews >= {min_rev}:")
            print("-" * 74)
            for idx, r, r_val, c_rev in matched[:25]:
                print(f"  Row {idx:2d}: {r.get('Name')[:22]:<22} | ⭐ {r_val}★ ({c_rev:3d} reviews) | 📞 {r.get('WhatsApp Number')} | WA: {r.get('WhatsApp Status')}")
            input("\nPress ENTER to continue...")

        elif choice == "4" or choice == "5":
            print("\n▶ Launching Leads Exporter from Google Sheet...")
            export_leads.run_export_pipeline()
            input("\nPress ENTER to continue...")

        elif choice == "6":
            if not rows:
                print("\nℹ️ Google Sheet is already empty.")
                input("\nPress ENTER to continue...")
            else:
                print("\n" + "=" * 74)
                print(f" ⚠️ DELETE / CLEAR LEADS DATA ({len(rows)} Google Sheet Leads)")
                print("=" * 74)
                print("  This action will PERMANENTLY ERASE lead data!")
                print("  1️⃣  🗑️ Delete Google Sheet Data ONLY")
                print("  2️⃣  🗑️ Delete BOTH Google Sheet + Local SQLite Database Leads")
                print("  3️⃣  🛑 Cancel & Go Back")
                print("-" * 74)

                sub_ch = input("Enter choice (1-3): ").strip()
                if sub_ch == "1":
                    confirm = input("\n👉 Type 'DELETE' to confirm clearing Google Sheet: ").strip()
                    if confirm.upper() == "DELETE":
                        try:
                            lead_scraper.clear_sheet_data()
                            print("\n✅ Google Sheet data cleared! Headers reset successfully.")
                        except Exception as e:
                            print(f"\n❌ Error clearing Google Sheet: {e}")
                    else:
                        print("\n🛑 Operation cancelled. No data was deleted.")
                elif sub_ch == "2":
                    confirm = input("\n👉 Type 'DELETE ALL' to confirm clearing Sheet AND Local DB: ").strip()
                    if confirm.upper() == "DELETE ALL":
                        try:
                            lead_scraper.clear_sheet_data()
                            db_manager.clear_all_leads()
                            print("\n✅ Both Google Sheet and Local Database cleared successfully!")
                        except Exception as e:
                            print(f"\n❌ Error clearing data: {e}")
                    else:
                        print("\n🛑 Operation cancelled. No data was deleted.")
                else:
                    print("\n🛑 Operation cancelled.")
                input("\nPress ENTER to continue...")

        elif choice == "7":
            break


def settings_and_templates_manager():
    """Sub-menu for managing Spintax templates and outreach configuration."""
    while True:
        sender_name = db_manager.get_setting("sender_name", os.getenv("SENDER_NAME", "Xwaked Web Agency"))
        gmail_addr = db_manager.get_setting("gmail_email", os.getenv("GMAIL_SENDER_EMAIL", ""))

        print("\n" + "=" * 74)
        print(" ⚙️ OUTREACH TEMPLATES & CONFIGURATION MANAGER")
        print("=" * 74)
        print(f"  🏢 Sender Agency Name:  {sender_name}")
        print(f"  📧 Gmail Sender Email:   {gmail_addr or '(Not set)'}")
        print(f"  ☁️ Google Sheet ID:      {SHEET_ID}")
        print("-" * 74)
        print("  1️⃣  ✏️ Edit Sender Name")
        print("  2️⃣  📧 Configure Gmail Credentials (Email & App Password)")
        print("  3️⃣  💬 View/Edit WhatsApp Initial Pitch Template")
        print("  4️⃣  🔄 View/Edit WhatsApp Follow-Up 1 Template")
        print("  5️⃣  🔥 View/Edit WhatsApp Follow-Up 2 Template")
        print("  6️⃣  ✉️ View/Edit Cold Email Subject & Body")
        print("  7️⃣  🔄 Reset All Templates to Built-in Defaults")
        print("  8️⃣  🔙 Back to Main Menu")
        print("-" * 74)

        ch = input("Enter choice (1-8): ").strip()

        if ch == "1":
            new_name = input(f"Enter new Sender Agency Name [{sender_name}]: ").strip()
            if new_name:
                db_manager.set_setting("sender_name", new_name)
                print("✅ Sender Name updated!")

        elif ch == "2":
            g_email = input(f"Enter Gmail Address [{gmail_addr}]: ").strip() or gmail_addr
            g_pass = input("Enter 16-character Gmail App Password: ").strip().replace(" ", "")
            if g_email:
                db_manager.set_setting("gmail_email", g_email)
            if g_pass:
                db_manager.set_setting("gmail_app_password", g_pass)
            print("✅ Gmail settings updated!")

        elif ch in ["3", "4", "5", "6"]:
            key_map = {
                "3": ("template_wa_initial", "WhatsApp Initial Pitch"),
                "4": ("template_wa_followup_1", "WhatsApp Follow-Up 1"),
                "5": ("template_wa_followup_2", "WhatsApp Follow-Up 2"),
                "6": ("template_email_body", "Cold Email Body")
            }
            tmpl_key, tmpl_label = key_map[ch]
            curr_val = db_manager.get_template(tmpl_key)
            print(f"\n--- Current {tmpl_label} ---")
            print(curr_val)
            print("-" * 50)
            print("Available variables: {name}, {category}, {location}, {rating}, {reviews}, {sender_name}")
            edit = input("Do you want to edit this template? (y/n): ").strip().lower()
            if edit == "y":
                print("Enter replacement text (single line or type 'p' for paste mode):")
                mode = input("Enter 'p' for paste mode or type directly: ").strip().lower()
                if mode == "p":
                    print("Paste lines (type 'END' on a new line when done):")
                    lines = []
                    while True:
                        line = input()
                        if line.strip() == "END":
                            break
                        lines.append(line)
                    new_tmpl = "\n".join(lines)
                else:
                    new_tmpl = input("👉 Enter new template: ")

                if new_tmpl.strip():
                    db_manager.set_template(tmpl_key, new_tmpl)
                    print("✅ Template saved!")

        elif ch == "7":
            confirm = input("⚠️ Reset all templates to default? (y/n): ").strip().lower()
            if confirm == "y":
                db_manager.reset_template("template_wa_initial")
                db_manager.reset_template("template_wa_followup_1")
                db_manager.reset_template("template_wa_followup_2")
                db_manager.reset_template("template_email_subject")
                db_manager.reset_template("template_email_body")
                print("✅ Reset all templates to default.")

        elif ch == "8":
            break


def interactive_menu():
    """Main interactive terminal CLI."""
    while True:
        stats = get_sheet_stats()
        print_banner(stats)

        print("Please choose an option:")
        print("  1️⃣  🔍 Scrape Target Leads ➔ Directly Sync to Google Sheet")
        print("  2️⃣  🔎 Find & Enrich Missing Emails in Google Sheet")
        print("  3️⃣  💬 Send WhatsApp Outreach Bot (Initial / Follow-Up 1 / Follow-Up 2)")
        print("  4️⃣  📧 Send Cold Email Outreach Bot (Gmail SMTP ➔ Google Sheet)")
        print("  5️⃣  📊 Google Sheet Leads Manager (View Rows, Stats, Export, Clear Sheet Data)")
        print("  6️⃣  ⚙️ Outreach Templates & Settings (Spintax Pitches, Gmail Config)")
        print("  7️⃣  🚀 Full Multi-Channel Blast (Scrape ➔ Sheet ➔ Enrich ➔ WA ➔ Email)")
        print("  8️⃣  ❌ Exit")
        print("-" * 74)

        choice = input("Enter your choice (1-8): ").strip()

        if choice == "1":
            print("\n" + "=" * 74)
            print("▶ STARTING GOOGLE MAPS LEAD SCRAPER (SYNCING TO GOOGLE SHEET)")
            print("=" * 74)
            added = lead_scraper.run_interactive_scraper()
            print(f"\n[DONE] Finished scraping. Added {added} qualified leads to Google Sheet.")

            if added > 0:
                print("\nOutreach / Export Options:")
                print("  [e] Find & Enrich missing emails in Sheet now")
                print("  [w] Send WhatsApp pitch to new leads now")
                print("  [m] Send Cold Emails to new leads now")
                print("  [x] Export Google Sheet to Excel / CSV now")
                print("  [b] Send BOTH WhatsApp + Cold Email")
                print("  [n] No, return to menu")
                outreach_choice = input("👉 Choose action (e/w/m/x/b/n): ").strip().lower()

                if outreach_choice in ["e", "enrich"]:
                    print("\n▶ Launching Email Enricher for Google Sheet...")
                    email_enricher.enrich_sheet_emails()
                elif outreach_choice in ["w", "whatsapp"]:
                    print("\n▶ Launching WhatsApp Outreach Bot for Google Sheet...")
                    auto_whatsapp.run_whatsapp_campaign("INITIAL")
                elif outreach_choice in ["m", "email"]:
                    print("\n▶ Launching Cold Email Outreach Bot for Google Sheet...")
                    auto_email.main()
                elif outreach_choice in ["x", "export"]:
                    print("\n▶ Launching Leads Exporter...")
                    export_leads.run_export_pipeline()
                elif outreach_choice in ["b", "both"]:
                    print("\n▶ [1/2] Launching WhatsApp Outreach Bot...")
                    auto_whatsapp.run_whatsapp_campaign("INITIAL")
                    print("\n▶ [2/2] Launching Cold Email Outreach Bot...")
                    auto_email.main()

            input("\nPress ENTER to return to main menu...")

        elif choice == "2":
            print("\n" + "=" * 74)
            print("▶ STARTING GOOGLE SHEET EMAIL ENRICHER")
            print("=" * 74)
            email_enricher.enrich_sheet_emails()
            input("\nPress ENTER to return to main menu...")

        elif choice == "3":
            print("\n" + "=" * 74)
            print("▶ STARTING WHATSAPP OUTREACH BOT (GOOGLE SHEET)")
            print("=" * 74)
            auto_whatsapp.main()
            input("\nPress ENTER to return to main menu...")

        elif choice == "4":
            print("\n" + "=" * 74)
            print("▶ STARTING COLD EMAIL OUTREACH BOT (GMAIL SMTP)")
            print("=" * 74)
            auto_email.main()
            input("\nPress ENTER to return to main menu...")

        elif choice == "5":
            google_sheet_manager()

        elif choice == "6":
            settings_and_templates_manager()

        elif choice == "7":
            print("\n" + "=" * 74)
            print("▶ STARTING FULL PIPELINE: SCRAPE ➔ SHEET ➔ ENRICH ➔ WA ➔ EMAIL")
            print("=" * 74)
            added = lead_scraper.run_interactive_scraper()

            print("\n▶ [STEP 1/3] Finding & Enriching Missing Emails in Sheet...")
            email_enricher.enrich_sheet_emails()

            print("\n▶ [STEP 2/3] Sending WhatsApp Outreach (Initial Pitch)...")
            auto_whatsapp.run_whatsapp_campaign("INITIAL")

            print("\n▶ [STEP 3/3] Sending Cold Email Outreach...")
            auto_email.main()

            input("\nPress ENTER to return to main menu...")

        elif choice == "8":
            print("\n👋 Exiting Xwaked Automation Suite. Have a productive day!\n")
            sys.exit(0)

        else:
            print("\n❌ Invalid choice. Please enter a number from 1 to 8.\n")
            time.sleep(1)


if __name__ == "__main__":
    interactive_menu()
