import os
import sys
import time
from lead_scraper import run_interactive_scraper
from email_enricher import enrich_sheet_emails
from export_leads import run_export_pipeline
import auto_whatsapp
import auto_email


def print_banner():
    print("=" * 68)
    print("         🌟 XWAKED MULTI-CHANNEL OUTREACH AUTOMATION SYSTEM 🌟")
    print("      [Google Maps Scraper ➔ Follow-Up Bot ➔ WhatsApp & Cold Email]")
    print("=" * 68)


def interactive_menu():
    while True:
        print_banner()
        print("Please choose an option:")
        print("  1️⃣  🔍 Scrape Target Leads (Phone + Email + Filters) ➔ Sync Sheet")
        print("  2️⃣  🔎 Find & Enrich Missing Emails for Businesses in Sheet")
        print("  3️⃣  💬 Send WhatsApp Initial Pitch (To Pending Leads)")
        print("  4️⃣  🔄 Send WhatsApp Smart Follow-Up (Follow-Up 1 / Follow-Up 2)")
        print("  5️⃣  📧 Send Cold Email Outreach (Gmail SMTP) to Pending Leads")
        print("  6️⃣  📊 Export Google Sheet Leads to Excel (.xlsx) / CSV")
        print("  7️⃣  🚀 Full Multi-Channel Blast (Scrape ➔ Enrich ➔ WhatsApp ➔ Email)")
        print("  8️⃣  ❌ Exit")
        print("-" * 68)

        choice = input("Enter your choice (1/2/3/4/5/6/7/8): ").strip()

        if choice == "1":
            print("\n" + "=" * 68)
            print("▶ STARTING LEAD SCRAPER & SHEET SYNC")
            print("=" * 68)
            added = run_interactive_scraper()
            print(f"\n[DONE] Finished scraping and saved {added} qualified leads to Google Sheet.")
            
            if added > 0:
                print("\nOutreach / Export Options:")
                print("  [e] Find & Enrich missing emails for these leads")
                print("  [w] Send WhatsApp pitch to new leads now")
                print("  [m] Send Cold Emails to new leads now")
                print("  [x] Export these leads to Excel / CSV now")
                print("  [b] Send BOTH WhatsApp + Cold Email")
                print("  [n] No, return to menu")
                outreach_choice = input("👉 Choose action (e/w/m/x/b/n): ").strip().lower()
                
                if outreach_choice in ["e", "enrich"]:
                    print("\n▶ Launching Email Enricher...")
                    enrich_sheet_emails()
                elif outreach_choice in ["w", "whatsapp"]:
                    print("\n▶ Launching WhatsApp Outreach Bot...")
                    auto_whatsapp.run_whatsapp_campaign("INITIAL")
                elif outreach_choice in ["m", "email"]:
                    print("\n▶ Launching Cold Email Outreach Bot...")
                    auto_email.main()
                elif outreach_choice in ["x", "export"]:
                    print("\n▶ Launching Leads Exporter...")
                    run_export_pipeline()
                elif outreach_choice in ["b", "both"]:
                    print("\n▶ [1/2] Launching WhatsApp Outreach Bot...")
                    auto_whatsapp.run_whatsapp_campaign("INITIAL")
                    print("\n▶ [2/2] Launching Cold Email Outreach Bot...")
                    auto_email.main()

            input("\nPress ENTER to return to main menu...")

        elif choice == "2":
            print("\n" + "=" * 68)
            print("▶ STARTING SHEET EMAIL ENRICHER")
            print("=" * 68)
            enrich_sheet_emails()
            input("\nPress ENTER to return to main menu...")

        elif choice == "3":
            print("\n" + "=" * 68)
            print("▶ STARTING WHATSAPP INITIAL OUTREACH")
            print("=" * 68)
            auto_whatsapp.run_whatsapp_campaign("INITIAL")
            input("\nPress ENTER to return to main menu...")

        elif choice == "4":
            print("\n" + "=" * 68)
            print("▶ STARTING WHATSAPP SMART FOLLOW-UP CAMPAIGN")
            print("=" * 68)
            print("Select Follow-Up Stage:")
            print("  1️⃣  🔄 Follow-Up 1 (To Leads marked 'Sent' - 2-3 Days Later)")
            print("  2️⃣  🔥 Follow-Up 2 (To Leads marked 'Follow-Up 1 Sent' - Final Touch)")
            print("-" * 68)
            f_choice = input("Enter choice (1/2, default 1): ").strip()
            if f_choice == "2":
                auto_whatsapp.run_whatsapp_campaign("FOLLOWUP_2")
            else:
                auto_whatsapp.run_whatsapp_campaign("FOLLOWUP_1")
            input("\nPress ENTER to return to main menu...")

        elif choice == "5":
            print("\n" + "=" * 68)
            print("▶ STARTING COLD EMAIL OUTREACH BOT (GMAIL SMTP)")
            print("=" * 68)
            auto_email.main()
            input("\nPress ENTER to return to main menu...")

        elif choice == "6":
            print("\n" + "=" * 68)
            print("▶ STARTING LEADS EXPORTER (EXCEL & CSV)")
            print("=" * 68)
            run_export_pipeline()
            input("\nPress ENTER to return to main menu...")

        elif choice == "7":
            print("\n" + "=" * 68)
            print("▶ STARTING FULL PIPELINE: SCRAPE ➔ ENRICH ➔ WHATSAPP ➔ EMAIL")
            print("=" * 68)
            added = run_interactive_scraper()
            
            print("\n▶ [STEP 1/3] Finding & Enriching Missing Emails...")
            enrich_sheet_emails()

            print("\n▶ [STEP 2/3] Sending WhatsApp Outreach...")
            auto_whatsapp.run_whatsapp_campaign("INITIAL")
            
            print("\n▶ [STEP 3/3] Sending Cold Email Outreach...")
            auto_email.main()

            input("\nPress ENTER to return to main menu...")

        elif choice == "8":
            print("\n👋 Exiting Xwaked Automation. Have a productive day!\n")
            sys.exit(0)

        else:
            print("\n❌ Invalid choice. Please enter a number from 1 to 8.\n")
            time.sleep(1)


if __name__ == "__main__":
    interactive_menu()
