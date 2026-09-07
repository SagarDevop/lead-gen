import os
import sys
import time
import ctypes
import threading
import subprocess
from datetime import datetime
import customtkinter as ctk
from tkinter import ttk, messagebox, filedialog
import db_manager
from lead_scraper import scrape_google_maps_leads
from email_enricher import enrich_db_leads
import auto_whatsapp
import auto_email

# Set explicit Windows AppUserModelID so Taskbar uses our custom Xwaked Icon instead of python.exe
try:
    myappid = "xwaked.leadgen.suite.pro.v1"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except Exception:
    pass

# Set theme and color palette
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class XwakedApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("XWAKED - Multi-Channel Lead Generation & Outreach Suite")
        self.geometry("1180x750")
        self.minsize(1050, 680)

        # Set Window & Taskbar Icon
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.ico")
        if os.path.exists(icon_path):
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass

        # Thread management for background tasks
        self.active_thread = None
        self.whatsapp_driver = None

        # Grid layout (1x2)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Build Sidebar & Main Views
        self.create_sidebar()
        self.create_main_frames()

        # Select default view
        self.select_frame_by_name("scraper")

    def create_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(10, weight=1)

        # App Logo & Title
        self.logo_label = ctk.CTkLabel(
            self.sidebar_frame, 
            text="⚡ XWAKED PRO", 
            font=ctk.CTkFont(size=20, weight="bold", family="Segoe UI")
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 5))

        self.sub_label = ctk.CTkLabel(
            self.sidebar_frame, 
            text="Lead Gen & Outreach Suite", 
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        self.sub_label.grid(row=1, column=0, padx=20, pady=(0, 15))

        # Navigation Buttons
        self.btn_scraper = ctk.CTkButton(
            self.sidebar_frame, text="🔍  Scrape Leads", height=35,
            command=lambda: self.select_frame_by_name("scraper")
        )
        self.btn_scraper.grid(row=2, column=0, padx=15, pady=4, sticky="ew")

        self.btn_enricher = ctk.CTkButton(
            self.sidebar_frame, text="🔎  Email Enricher", height=35,
            command=lambda: self.select_frame_by_name("enricher")
        )
        self.btn_enricher.grid(row=3, column=0, padx=15, pady=4, sticky="ew")

        self.btn_whatsapp = ctk.CTkButton(
            self.sidebar_frame, text="💬  WhatsApp Outreach", height=35,
            command=lambda: self.select_frame_by_name("whatsapp")
        )
        self.btn_whatsapp.grid(row=4, column=0, padx=15, pady=4, sticky="ew")

        self.btn_email = ctk.CTkButton(
            self.sidebar_frame, text="📧  Cold Email (Gmail)", height=35,
            command=lambda: self.select_frame_by_name("email")
        )
        self.btn_email.grid(row=5, column=0, padx=15, pady=4, sticky="ew")

        self.btn_pipelines = ctk.CTkButton(
            self.sidebar_frame, text="🚀  Full Pipelines", height=35,
            command=lambda: self.select_frame_by_name("pipelines")
        )
        self.btn_pipelines.grid(row=6, column=0, padx=15, pady=4, sticky="ew")

        self.btn_templates = ctk.CTkButton(
            self.sidebar_frame, text="📝  Message Templates", height=35,
            command=lambda: self.select_frame_by_name("templates")
        )
        self.btn_templates.grid(row=7, column=0, padx=15, pady=4, sticky="ew")

        self.btn_leads = ctk.CTkButton(
            self.sidebar_frame, text="📊  Leads Manager", height=35,
            command=lambda: self.select_frame_by_name("leads")
        )
        self.btn_leads.grid(row=8, column=0, padx=15, pady=4, sticky="ew")

        self.btn_settings = ctk.CTkButton(
            self.sidebar_frame, text="⚙️  Settings & License", height=35,
            command=lambda: self.select_frame_by_name("settings")
        )
        self.btn_settings.grid(row=9, column=0, padx=15, pady=4, sticky="ew")

        # Footer License Badge
        self.license_badge = ctk.CTkLabel(
            self.sidebar_frame, 
            text="🟢 License: Active Pro", 
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#10B981"
        )
        self.license_badge.grid(row=11, column=0, padx=20, pady=(10, 15), sticky="s")

    def create_main_frames(self):
        # 1. Scraper Frame
        self.scraper_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_scraper_view()

        # 2. Email Enricher Frame
        self.enricher_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_enricher_view()

        # 3. WhatsApp Frame
        self.whatsapp_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_whatsapp_view()

        # 4. Email Frame
        self.email_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_email_view()

        # 5. Full Pipelines Frame
        self.pipelines_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_pipelines_view()

        # 6. Message Templates Frame
        self.templates_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_templates_view()

        # 7. Leads Manager Frame
        self.leads_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_leads_view()

        # 8. Settings Frame
        self.settings_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.build_settings_view()

    def select_frame_by_name(self, name):
        default_fg = "#1F2937"
        active_fg = "#2563EB"

        self.btn_scraper.configure(fg_color=active_fg if name == "scraper" else default_fg)
        self.btn_enricher.configure(fg_color=active_fg if name == "enricher" else default_fg)
        self.btn_whatsapp.configure(fg_color=active_fg if name == "whatsapp" else default_fg)
        self.btn_email.configure(fg_color=active_fg if name == "email" else default_fg)
        self.btn_pipelines.configure(fg_color=active_fg if name == "pipelines" else default_fg)
        self.btn_templates.configure(fg_color=active_fg if name == "templates" else default_fg)
        self.btn_leads.configure(fg_color=active_fg if name == "leads" else default_fg)
        self.btn_settings.configure(fg_color=active_fg if name == "settings" else default_fg)

        # Hide all frames
        self.scraper_frame.grid_forget()
        self.enricher_frame.grid_forget()
        self.whatsapp_frame.grid_forget()
        self.email_frame.grid_forget()
        self.pipelines_frame.grid_forget()
        self.templates_frame.grid_forget()
        self.leads_frame.grid_forget()
        self.settings_frame.grid_forget()

        # Show target frame
        if name == "scraper":
            self.scraper_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        elif name == "enricher":
            self.enricher_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        elif name == "whatsapp":
            self.whatsapp_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        elif name == "email":
            self.email_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        elif name == "pipelines":
            self.pipelines_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        elif name == "templates":
            self.load_selected_template_to_editor()
            self.templates_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        elif name == "leads":
            self.refresh_leads_table()
            self.leads_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        elif name == "settings":
            self.settings_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)

    # -------------------------------------------------------------
    # VIEW 1: SCRAPER
    # -------------------------------------------------------------
    def build_scraper_view(self):
        title = ctk.CTkLabel(self.scraper_frame, text="🔍 Google Maps Lead Scraper & Filter", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 15))

        input_card = ctk.CTkFrame(self.scraper_frame)
        input_card.pack(fill="x", pady=(0, 15), padx=2)

        r1 = ctk.CTkFrame(input_card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=(15, 10))

        lbl_cat = ctk.CTkLabel(r1, text="Business Category:", width=130, anchor="w")
        lbl_cat.pack(side="left")
        self.entry_category = ctk.CTkEntry(r1, placeholder_text="e.g. Gym, Cafe, Dermatologist, Real Estate", width=260)
        self.entry_category.pack(side="left", padx=(5, 20))

        lbl_loc = ctk.CTkLabel(r1, text="City / Location:", width=100, anchor="w")
        lbl_loc.pack(side="left")
        self.entry_location = ctk.CTkEntry(r1, placeholder_text="e.g. Pune, Maharashtra", width=220)
        self.entry_location.pack(side="left", padx=(5, 0))

        r2 = ctk.CTkFrame(input_card, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0, 15))

        lbl_count = ctk.CTkLabel(r2, text="Leads Target Count:", width=130, anchor="w")
        lbl_count.pack(side="left")
        self.entry_count = ctk.CTkEntry(r2, placeholder_text="15", width=80)
        self.entry_count.insert(0, "15")
        self.entry_count.pack(side="left", padx=(5, 20))

        lbl_filt = ctk.CTkLabel(r2, text="Lead Filter:", width=90, anchor="w")
        lbl_filt.pack(side="left")
        self.filter_dropdown = ctk.CTkOptionMenu(
            r2,
            values=[
                "🔥 Target Only (No Website + Broken/Wix/Social)",
                "🚫 Strictly No Website / Social Only",
                "🌐 All Businesses (No Filter)"
            ],
            width=360
        )
        self.filter_dropdown.pack(side="left", padx=(5, 0))

        act_frame = ctk.CTkFrame(self.scraper_frame, fg_color="transparent")
        act_frame.pack(fill="x", pady=(0, 10))

        self.btn_start_scrape = ctk.CTkButton(
            act_frame, text="🚀  Start Scraping Leads", height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#10B981", hover_color="#059669",
            command=self.start_scraping_thread
        )
        self.btn_start_scrape.pack(side="left", padx=(0, 15))

        self.scrape_progress = ctk.CTkProgressBar(act_frame, height=14)
        self.scrape_progress.pack(side="left", fill="x", expand=True, padx=5)
        self.scrape_progress.set(0)

        lbl_log = ctk.CTkLabel(self.scraper_frame, text="Live Activity Log:", font=ctk.CTkFont(weight="bold"))
        lbl_log.pack(anchor="w", pady=(10, 5))

        self.scrape_log_box = ctk.CTkTextbox(self.scraper_frame, height=220, font=ctk.CTkFont(family="Consolas", size=11))
        self.scrape_log_box.pack(fill="both", expand=True)

    def log_scrape(self, text):
        self.scrape_log_box.insert("end", text + "\n")
        self.scrape_log_box.see("end")

    def start_scraping_thread(self):
        category = self.entry_category.get().strip()
        location = self.entry_location.get().strip()
        count_str = self.entry_count.get().strip()
        filter_val = self.filter_dropdown.get()

        if not category or not location:
            messagebox.showwarning("Missing Fields", "Please enter both Business Category and City/Location.")
            return

        try:
            max_leads = int(count_str) if count_str else 15
        except ValueError:
            max_leads = 15

        if "Strictly" in filter_val:
            filter_mode = "NO_WEBSITE_ONLY"
        elif "All" in filter_val:
            filter_mode = "ALL"
        else:
            filter_mode = "TARGET_ONLY"

        self.btn_start_scrape.configure(state="disabled", text="⏳ Scraping in Progress...")
        self.scrape_log_box.delete("1.0", "end")
        self.scrape_progress.set(0.1)

        def worker():
            self.log_scrape(f"🚀 Starting Scraper for: '{category}' in '{location}' (Target: {max_leads} leads)...")
            try:
                leads = scrape_google_maps_leads(category, location, max_leads=max_leads, filter_mode=filter_mode, headless=True, log_callback=self.log_scrape)
                self.scrape_progress.set(0.8)
                
                added = db_manager.add_leads_bulk(leads)
                self.scrape_progress.set(1.0)

                self.log_scrape("\n" + "=" * 55)
                self.log_scrape(f"🎉 [COMPLETE] Successfully saved {added} new qualified leads to Local Database!")
                self.log_scrape("=" * 55)

                self.after(0, lambda: messagebox.showinfo("Scraping Complete", f"Successfully scraped and added {added} qualified leads to your Leads Manager!"))
            except Exception as e:
                self.log_scrape(f"❌ [ERROR] {e}")
                self.after(0, lambda: messagebox.showerror("Scraper Error", str(e)))
            finally:
                self.after(0, lambda: self.btn_start_scrape.configure(state="normal", text="🚀  Start Scraping Leads"))

        threading.Thread(target=worker, daemon=True).start()

    # -------------------------------------------------------------
    # VIEW 2: EMAIL ENRICHER
    # -------------------------------------------------------------
    def build_enricher_view(self):
        title = ctk.CTkLabel(self.enricher_frame, text="🔎 Email Finder & Background Enricher", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 15))

        card = ctk.CTkFrame(self.enricher_frame)
        card.pack(fill="x", pady=(0, 15))

        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=15)

        self.btn_start_enrich = ctk.CTkButton(
            r1, text="▶  Find & Enrich Missing Emails for All Stored Leads", height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#3B82F6", hover_color="#2563EB",
            command=self.start_enricher_thread
        )
        self.btn_start_enrich.pack(side="left")

        lbl_log = ctk.CTkLabel(self.enricher_frame, text="Live Email Enrichment Activity Log:", font=ctk.CTkFont(weight="bold"))
        lbl_log.pack(anchor="w", pady=(10, 5))

        self.enrich_log_box = ctk.CTkTextbox(self.enricher_frame, height=340, font=ctk.CTkFont(family="Consolas", size=11))
        self.enrich_log_box.pack(fill="both", expand=True)

    def log_enrich(self, text):
        self.enrich_log_box.insert("end", text + "\n")
        self.enrich_log_box.see("end")

    def start_enricher_thread(self):
        self.btn_start_enrich.configure(state="disabled", text="⏳ Enriching Emails...")
        self.enrich_log_box.delete("1.0", "end")

        def worker():
            try:
                enriched = enrich_db_leads(log_callback=self.log_enrich)
                self.after(0, lambda: messagebox.showinfo("Enrichment Finished", f"Finished background search! Newly found {enriched} business emails."))
            except Exception as e:
                self.log_enrich(f"❌ [ERROR] {e}")
            finally:
                self.after(0, lambda: self.btn_start_enrich.configure(state="normal", text="▶  Find & Enrich Missing Emails for All Stored Leads"))

        threading.Thread(target=worker, daemon=True).start()

    # -------------------------------------------------------------
    # VIEW 3: WHATSAPP OUTREACH
    # -------------------------------------------------------------
    def build_whatsapp_view(self):
        title = ctk.CTkLabel(self.whatsapp_frame, text="💬 WhatsApp Smart Outreach & Follow-Up Bot", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 15))

        ctrl_card = ctk.CTkFrame(self.whatsapp_frame)
        ctrl_card.pack(fill="x", pady=(0, 15))

        r1 = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=15)

        lbl_mode = ctk.CTkLabel(r1, text="Outreach Campaign Mode:", width=180, anchor="w")
        lbl_mode.pack(side="left")

        self.wa_campaign_dropdown = ctk.CTkOptionMenu(
            r1,
            values=[
                "1️⃣ Initial Outreach Pitch (To Pending Leads)",
                "2️⃣ Smart Follow-Up 1 (With Reply-Detection)",
                "3️⃣ Final Follow-Up 2 (With Reply-Detection)",
                "🔄 Retry Failed / Timed-Out Leads"
            ],
            width=330
        )
        self.wa_campaign_dropdown.pack(side="left", padx=(5, 15))

        btn_link_wa = ctk.CTkButton(
            r1, text="🔗  1-Time Link WhatsApp",
            fg_color="#4F46E5", hover_color="#4338CA",
            command=self.link_whatsapp_session
        )
        btn_link_wa.pack(side="right")

        act_row = ctk.CTkFrame(self.whatsapp_frame, fg_color="transparent")
        act_row.pack(fill="x", pady=(0, 10))

        self.btn_start_wa = ctk.CTkButton(
            act_row, text="▶  Start WhatsApp Campaign", height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#10B981", hover_color="#059669",
            command=self.start_whatsapp_thread
        )
        self.btn_start_wa.pack(side="left", padx=(0, 15))

        btn_reset_failed = ctk.CTkButton(
            act_row, text="🔄  Reset Failed to 'Sent'", height=40,
            fg_color="#3B82F6", hover_color="#2563EB",
            command=self.reset_failed_leads_action
        )
        btn_reset_failed.pack(side="left")

        lbl_log = ctk.CTkLabel(self.whatsapp_frame, text="Live WhatsApp Activity Log:", font=ctk.CTkFont(weight="bold"))
        lbl_log.pack(anchor="w", pady=(10, 5))

        self.wa_log_box = ctk.CTkTextbox(self.whatsapp_frame, height=270, font=ctk.CTkFont(family="Consolas", size=11))
        self.wa_log_box.pack(fill="both", expand=True)

    def log_wa(self, text):
        self.wa_log_box.insert("end", text + "\n")
        self.wa_log_box.see("end")

    def reset_failed_leads_action(self):
        count = db_manager.reset_failed_whatsapp_leads()
        messagebox.showinfo("Leads Reset", f"Successfully reset {count} failed/timed-out leads back to 'Sent' so they can receive Follow-Up 1!")
        self.log_wa(f"\n[INFO] Reset {count} failed/timed-out leads back to 'Sent'. Ready for follow-up.")

    def link_whatsapp_session(self):
        def worker():
            try:
                if self.whatsapp_driver is None:
                    self.log_wa("[INFO] Opening WhatsApp Web in browser for 1-time QR login...")
                    self.whatsapp_driver = auto_whatsapp.start_driver()
                self.whatsapp_driver.get("https://web.whatsapp.com")
                self.log_wa("👉 Please scan the QR code on the browser window. Once logged in, minimize it or leave it open for campaigns.")
            except Exception as exc:
                self.log_wa(f"[ERROR] Could not open WhatsApp Web: {exc}")
        threading.Thread(target=worker, daemon=True).start()

    def start_whatsapp_thread(self):
        mode_str = self.wa_campaign_dropdown.get()
        if "Initial" in mode_str:
            c_mode = "INITIAL"
        elif "Follow-Up 1" in mode_str:
            c_mode = "FOLLOWUP_1"
        elif "Retry" in mode_str:
            c_mode = "RETRY_FAILED"
        else:
            c_mode = "FOLLOWUP_2"

        leads = db_manager.get_pending_whatsapp_leads(c_mode)
        if not leads:
            messagebox.showinfo("No Target Leads", f"No leads found in database ready for '{c_mode}' campaign.")
            return

        self.btn_start_wa.configure(state="disabled", text="⏳ Sending Messages...")
        self.wa_log_box.delete("1.0", "end")

        def worker():
            self.log_wa(f"🚀 Starting WhatsApp Campaign: {c_mode} on {len(leads)} leads...")
            driver = self.whatsapp_driver
            try:
                if driver is None:
                    driver = auto_whatsapp.start_driver()
                    self.whatsapp_driver = driver
                driver.get("https://web.whatsapp.com")
                time.sleep(3)
            except Exception as exc:
                self.log_wa(f"[ERROR] Could not start WhatsApp campaign: {exc}")
                self.after(0, lambda: self.btn_start_wa.configure(state="normal", text="▶  Start WhatsApp Campaign"))
                return

            sent_count = 0
            replied_count = 0

            try:
                for lead in leads:
                    lead_id = lead["id"]
                    name = lead["name"]
                    category = lead["category"]
                    address = lead["address"]
                    phone = lead["phone"]
                    rating = lead["rating"]
                    reviews = lead["reviews"]
                    lead_tag = lead["lead_tag"]

                    if c_mode in ["INITIAL", "RETRY_FAILED"]:
                        msg = auto_whatsapp.generate_initial_message(category, name, address, rating=rating, reviews=reviews, lead_tag=lead_tag)
                        next_status = "Sent"
                        is_follow = False
                    elif c_mode == "FOLLOWUP_1":
                        msg = auto_whatsapp.generate_followup_1(category, name, address)
                        next_status = "Follow-Up 1 Sent"
                        is_follow = True
                    else:
                        msg = auto_whatsapp.generate_followup_2(category, name, address)
                        next_status = "Follow-Up 2 Sent"
                        is_follow = True

                    self.log_wa(f"\n[SENDING] {name} ({phone})...")
                    success, info = auto_whatsapp.send_whatsapp_message(driver, phone, msg, is_followup=is_follow)

                    if success:
                        db_manager.update_whatsapp_status(lead_id, next_status)
                        self.log_wa(f"  [SUCCESS ✓] {name}: {next_status}!")
                        sent_count += 1
                        time.sleep(8)
                    elif info == "LEAD_REPLIED":
                        db_manager.update_whatsapp_status(lead_id, "🟢 Replied")
                        self.log_wa(f"  [🟢 ALERT] {name} has replied! Marked as '🟢 Replied'.")
                        replied_count += 1
                    else:
                        db_manager.update_whatsapp_status(lead_id, f"Failed: {info[:35]}")
                        self.log_wa(f"  [FAILED ✗] {name}: {info}")
                        time.sleep(2)

                self.log_wa("\n" + "=" * 55)
                self.log_wa(f"🎉 [CAMPAIGN FINISHED] Sent: {sent_count} | Replied: {replied_count}")
                self.log_wa("=" * 55)

            finally:
                self.after(0, lambda: self.btn_start_wa.configure(state="normal", text="▶  Start WhatsApp Campaign"))

        threading.Thread(target=worker, daemon=True).start()

    # -------------------------------------------------------------
    # VIEW 4: EMAIL OUTREACH
    # -------------------------------------------------------------
    def build_email_view(self):
        title = ctk.CTkLabel(self.email_frame, text="📧 Cold Email Outreach Bot (Free Gmail SMTP)", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 15))

        btn_row = ctk.CTkFrame(self.email_frame, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 15))

        self.btn_send_email = ctk.CTkButton(
            btn_row, text="▶  Send Cold Emails to Pending Leads", height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#3B82F6", hover_color="#2563EB",
            command=self.start_email_thread
        )
        self.btn_send_email.pack(side="left")

        lbl_log = ctk.CTkLabel(self.email_frame, text="Live Email Dispatch Log:", font=ctk.CTkFont(weight="bold"))
        lbl_log.pack(anchor="w", pady=(10, 5))

        self.email_log_box = ctk.CTkTextbox(self.email_frame, height=340, font=ctk.CTkFont(family="Consolas", size=11))
        self.email_log_box.pack(fill="both", expand=True)

    def log_email(self, text):
        self.email_log_box.insert("end", text + "\n")
        self.email_log_box.see("end")

    def start_email_thread(self):
        sender_email = db_manager.get_setting("gmail_email", os.getenv("GMAIL_SENDER_EMAIL", ""))
        app_password = db_manager.get_setting("gmail_app_password", os.getenv("GMAIL_APP_PASSWORD", "")).replace(" ", "")

        if not sender_email or not app_password:
            messagebox.showwarning("Gmail Config Needed", "Please configure your Gmail address and 16-character App Password in the Settings tab first!")
            self.select_frame_by_name("settings")
            return

        leads = db_manager.get_all_leads()
        pending_email_leads = [l for l in leads if l["email"] not in ["None", "N/A", "", None] and l["email_status"] != "Sent"]

        if not pending_email_leads:
            messagebox.showinfo("No Pending Emails", "No leads found with valid email addresses waiting for outreach.")
            return

        self.btn_send_email.configure(state="disabled", text="⏳ Sending Emails...")
        self.email_log_box.delete("1.0", "end")

        def worker():
            self.log_email(f"🚀 Launching Cold Email Campaign for {len(pending_email_leads)} leads...")
            sent_count = 0
            fail_count = 0

            for lead in pending_email_leads:
                lead_id = lead["id"]
                name = lead["name"]
                cat = lead["category"]
                addr = lead["address"]
                email = lead["email"]

                subject, plain, html = auto_email.generate_email_content(cat, name, addr)
                self.log_email(f"\n[SENDING EMAIL] {name} -> {email}...")

                success, info = auto_email.send_gmail_smtp(sender_email, app_password, email, subject, plain, html)
                if success:
                    db_manager.update_email_status(lead_id, "Sent")
                    self.log_email(f"  [SUCCESS ✓] Email delivered to {email}!")
                    sent_count += 1
                    time.sleep(10)
                else:
                    db_manager.update_email_status(lead_id, f"Failed: {info[:35]}")
                    self.log_email(f"  [FAILED ✗] {info}")
                    fail_count += 1
                    time.sleep(2)

            self.log_email("\n" + "=" * 55)
            self.log_email(f"🎉 [EMAIL CAMPAIGN FINISHED] Delivered: {sent_count} | Failed: {fail_count}")
            self.log_email("=" * 55)
            self.after(0, lambda: self.btn_send_email.configure(state="normal", text="▶  Send Cold Emails to Pending Leads"))

        threading.Thread(target=worker, daemon=True).start()

    # -------------------------------------------------------------
    # VIEW 5: FULL PIPELINES (MULTI-STEP 1-CLICK WORKFLOWS)
    # -------------------------------------------------------------
    def build_pipelines_view(self):
        title = ctk.CTkLabel(self.pipelines_frame, text="🚀 Multi-Channel Automated Pipelines", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 10))

        # Inputs Card
        card = ctk.CTkFrame(self.pipelines_frame)
        card.pack(fill="x", pady=(0, 12))

        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=(12, 8))

        ctk.CTkLabel(r1, text="Category:", width=75, anchor="w").pack(side="left")
        self.p_entry_cat = ctk.CTkEntry(r1, placeholder_text="e.g. Cafe, Gym, Salon", width=220)
        self.p_entry_cat.pack(side="left", padx=(5, 15))

        ctk.CTkLabel(r1, text="Location:", width=70, anchor="w").pack(side="left")
        self.p_entry_loc = ctk.CTkEntry(r1, placeholder_text="e.g. Pune, Maharashtra", width=200)
        self.p_entry_loc.pack(side="left", padx=(5, 15))

        ctk.CTkLabel(r1, text="Count:", width=50, anchor="w").pack(side="left")
        self.p_entry_count = ctk.CTkEntry(r1, placeholder_text="15", width=60)
        self.p_entry_count.insert(0, "15")
        self.p_entry_count.pack(side="left", padx=(5, 0))

        # Action Buttons Row
        btn_card = ctk.CTkFrame(self.pipelines_frame, fg_color="transparent")
        btn_card.pack(fill="x", pady=(0, 10))

        self.btn_p_full = ctk.CTkButton(
            btn_card, text="🚀 Full Pipeline (Scrape ➔ Enrich ➔ WhatsApp ➔ Email)", height=38,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#10B981", hover_color="#059669",
            command=lambda: self.run_pipeline_workflow("FULL")
        )
        self.btn_p_full.pack(side="left", padx=(0, 8))

        self.btn_p_wa = ctk.CTkButton(
            btn_card, text="📱 Scrape ➔ Enrich ➔ WhatsApp", height=38,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#3B82F6", hover_color="#2563EB",
            command=lambda: self.run_pipeline_workflow("SCRAPE_ENRICH_WA")
        )
        self.btn_p_wa.pack(side="left", padx=(0, 8))

        self.btn_p_em = ctk.CTkButton(
            btn_card, text="📧 Scrape ➔ Enrich ➔ Email", height=38,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#8B5CF6", hover_color="#7C3AED",
            command=lambda: self.run_pipeline_workflow("SCRAPE_ENRICH_EMAIL")
        )
        self.btn_p_em.pack(side="left")

        lbl_log = ctk.CTkLabel(self.pipelines_frame, text="Live Pipeline Progress & Logs:", font=ctk.CTkFont(weight="bold"))
        lbl_log.pack(anchor="w", pady=(8, 4))

        self.p_log_box = ctk.CTkTextbox(self.pipelines_frame, height=270, font=ctk.CTkFont(family="Consolas", size=11))
        self.p_log_box.pack(fill="both", expand=True)

    def log_pipeline(self, text):
        self.p_log_box.insert("end", text + "\n")
        self.p_log_box.see("end")

    def run_pipeline_workflow(self, workflow_type):
        cat = self.p_entry_cat.get().strip()
        loc = self.p_entry_loc.get().strip()
        cnt_str = self.p_entry_count.get().strip()

        if not cat or not loc:
            messagebox.showwarning("Missing Fields", "Please enter Business Category and Location.")
            return

        try:
            max_leads = int(cnt_str) if cnt_str else 15
        except ValueError:
            max_leads = 15

        self.btn_p_full.configure(state="disabled")
        self.btn_p_wa.configure(state="disabled")
        self.btn_p_em.configure(state="disabled")
        self.p_log_box.delete("1.0", "end")

        def worker():
            try:
                # STEP 1: SCRAPE
                self.log_pipeline(f"▶ [STEP 1/3] Scraping Google Maps for '{cat}' in '{loc}' (Target: {max_leads} leads)...")
                leads = scrape_google_maps_leads(cat, loc, max_leads=max_leads, filter_mode="TARGET_ONLY", headless=True, log_callback=self.log_pipeline)
                added = db_manager.add_leads_bulk(leads)
                self.log_pipeline(f"  [✓ SCRAPED] Added {added} new qualified leads to Local Database.\n")

                # STEP 2: ENRICH EMAILS
                self.log_pipeline("▶ [STEP 2/3] Running Background Email Finder & Enricher...")
                enriched = enrich_db_leads(log_callback=self.log_pipeline)
                self.log_pipeline(f"  [✓ ENRICHED] Found {enriched} new emails.\n")

                # STEP 3: WHATSAPP OUTREACH
                if workflow_type in ["FULL", "SCRAPE_ENRICH_WA"]:
                    self.log_pipeline("▶ [STEP 3] Launching WhatsApp Outreach Engine...")
                    pending_wa = db_manager.get_pending_whatsapp_leads("INITIAL")
                    if pending_wa:
                        driver = auto_whatsapp.start_driver()
                        driver.get("https://web.whatsapp.com")
                        time.sleep(3)
                        for l in pending_wa:
                            msg = auto_whatsapp.generate_initial_message(l["category"], l["name"], l["address"], rating=l["rating"], reviews=l["reviews"], lead_tag=l["lead_tag"])
                            self.log_pipeline(f"  [WHATSAPP] Sending pitch to {l['name']} ({l['phone']})...")
                            s, inf = auto_whatsapp.send_whatsapp_message(driver, l["phone"], msg)
                            if s:
                                db_manager.update_whatsapp_status(l["id"], "Sent")
                                self.log_pipeline(f"    [SUCCESS ✓] Sent!")
                                time.sleep(8)
                            elif inf == "LEAD_REPLIED":
                                db_manager.update_whatsapp_status(l["id"], "🟢 Replied")
                                self.log_pipeline(f"    [🟢 REPLIED] Lead already replied!")
                            else:
                                db_manager.update_whatsapp_status(l["id"], f"Failed: {inf[:30]}")
                        driver.quit()

                # STEP 4: COLD EMAIL OUTREACH
                if workflow_type in ["FULL", "SCRAPE_ENRICH_EMAIL"]:
                    sender_email = db_manager.get_setting("gmail_email", os.getenv("GMAIL_SENDER_EMAIL", ""))
                    app_pass = db_manager.get_setting("gmail_app_password", os.getenv("GMAIL_APP_PASSWORD", "")).replace(" ", "")
                    if sender_email and app_pass:
                        self.log_pipeline("\n▶ [STEP 4] Launching Cold Email Outreach...")
                        all_l = db_manager.get_all_leads()
                        pending_em = [l for l in all_l if l["email"] not in ["None", "N/A", "", None] and l["email_status"] != "Sent"]
                        for l in pending_em:
                            subj, pln, htm = auto_email.generate_email_content(l["category"], l["name"], l["address"])
                            self.log_pipeline(f"  [EMAIL] Sending to {l['name']} -> {l['email']}...")
                            s, inf = auto_email.send_gmail_smtp(sender_email, app_pass, l["email"], subj, pln, htm)
                            if s:
                                db_manager.update_email_status(l["id"], "Sent")
                                self.log_pipeline(f"    [SUCCESS ✓] Delivered!")
                                time.sleep(10)
                            else:
                                db_manager.update_email_status(l["id"], f"Failed: {inf[:30]}")

                self.log_pipeline("\n" + "=" * 55)
                self.log_pipeline("🎉 [PIPELINE EXECUTION COMPLETE] All steps finished successfully!")
                self.log_pipeline("=" * 55)
                self.after(0, lambda: messagebox.showinfo("Pipeline Complete", "Pipeline workflow completed successfully!"))

            except Exception as ex:
                self.log_pipeline(f"❌ [PIPELINE ERROR] {ex}")
            finally:
                self.after(0, lambda: self.btn_p_full.configure(state="normal"))
                self.after(0, lambda: self.btn_p_wa.configure(state="normal"))
                self.after(0, lambda: self.btn_p_em.configure(state="normal"))

        threading.Thread(target=worker, daemon=True).start()

    # -------------------------------------------------------------
    # VIEW 6: MESSAGE TEMPLATES (CUSTOM MESSAGES & SPINTAX)
    # -------------------------------------------------------------
    def build_templates_view(self):
        title = ctk.CTkLabel(self.templates_frame, text="📝 Custom Message Templates & Variable Tags", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 10))

        # Top Control Bar (Select Template)
        ctrl_bar = ctk.CTkFrame(self.templates_frame)
        ctrl_bar.pack(fill="x", pady=(0, 10))

        r1 = ctk.CTkFrame(ctrl_bar, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=10)

        ctk.CTkLabel(r1, text="Select Template:", width=120, anchor="w").pack(side="left")
        self.template_selector = ctk.CTkOptionMenu(
            r1,
            values=[
                "💬 WhatsApp: 1️⃣ Initial Outreach Pitch",
                "💬 WhatsApp: 2️⃣ Smart Follow-Up 1",
                "💬 WhatsApp: 3️⃣ Final Follow-Up 2",
                "📧 Cold Email: Subject Line",
                "📧 Cold Email: Message Body"
            ],
            width=320,
            command=lambda val: self.load_selected_template_to_editor()
        )
        self.template_selector.pack(side="left", padx=(5, 20))

        btn_save = ctk.CTkButton(
            r1, text="💾  Save Template",
            fg_color="#10B981", hover_color="#059669",
            command=self.save_current_template_action
        )
        btn_save.pack(side="right", padx=(5, 0))

        btn_reset = ctk.CTkButton(
            r1, text="🔄  Reset Default",
            fg_color="#64748B", hover_color="#475569",
            command=self.reset_current_template_action
        )
        btn_reset.pack(side="right", padx=(5, 5))

        # Variable Tag Insert Buttons
        tag_bar = ctk.CTkFrame(self.templates_frame, fg_color="transparent")
        tag_bar.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(tag_bar, text="Insert Dynamic Tags:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=(0, 8))

        tags = [
            ("{name}", "Business Name"),
            ("{category}", "Industry"),
            ("{location}", "City/Area"),
            ("{rating}", "Star Rating"),
            ("{reviews}", "Review Count"),
            ("{sender_name}", "My Agency Name")
        ]

        for tag_str, tag_desc in tags:
            btn_t = ctk.CTkButton(
                tag_bar, text=tag_str, height=26, width=65,
                fg_color="#1E293B", hover_color="#334155",
                font=ctk.CTkFont(family="Consolas", size=11),
                command=lambda t=tag_str: self.insert_tag_to_editor(t)
            )
            btn_t.pack(side="left", padx=2)

        # Editor & Preview Split Panes
        editor_frame = ctk.CTkFrame(self.templates_frame, fg_color="transparent")
        editor_frame.pack(fill="both", expand=True)
        editor_frame.grid_columnconfigure(0, weight=1)
        editor_frame.grid_columnconfigure(1, weight=1)
        editor_frame.grid_rowconfigure(0, weight=1)

        # Left: Multiline Text Editor
        left_box = ctk.CTkFrame(editor_frame)
        left_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        ctk.CTkLabel(left_box, text="Template Editor (Supports {Hi|Hello|Hey} Spintax):", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=10, pady=(8, 4))
        self.template_text_box = ctk.CTkTextbox(left_box, font=ctk.CTkFont(family="Consolas", size=11), height=260)
        self.template_text_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.template_text_box.bind("<KeyRelease>", lambda e: self.update_live_template_preview())

        # Right: Live Sample Preview
        right_box = ctk.CTkFrame(editor_frame)
        right_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        ctk.CTkLabel(right_box, text="👁️ Live Sample Preview (Rendered):", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=10, pady=(8, 4))
        self.template_preview_box = ctk.CTkTextbox(right_box, font=ctk.CTkFont(family="Consolas", size=11), height=260, text_color="#38BDF8")
        self.template_preview_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def get_current_template_key(self):
        sel = self.template_selector.get()
        if "Initial" in sel:
            return "template_wa_initial"
        elif "Follow-Up 1" in sel:
            return "template_wa_followup_1"
        elif "Follow-Up 2" in sel:
            return "template_wa_followup_2"
        elif "Subject" in sel:
            return "template_email_subject"
        else:
            return "template_email_body"

    def load_selected_template_to_editor(self):
        key = self.get_current_template_key()
        content = db_manager.get_template(key)
        self.template_text_box.delete("1.0", "end")
        self.template_text_box.insert("1.0", content)
        self.update_live_template_preview()

    def insert_tag_to_editor(self, tag):
        self.template_text_box.insert("insert", tag)
        self.update_live_template_preview()

    def update_live_template_preview(self):
        raw_text = self.template_text_box.get("1.0", "end-1c")
        sample_rendered = auto_whatsapp.render_custom_message(
            raw_text,
            name="Fitness Factory Gym",
            category="Gym",
            address="Pune, Maharashtra",
            phone="919876543210",
            rating="4.9",
            reviews="148",
            lead_tag="🔥 No Website",
            sender_name=db_manager.get_setting("sender_name", "Xwaked Web Agency")
        )
        self.template_preview_box.delete("1.0", "end")
        self.template_preview_box.insert("1.0", sample_rendered)

    def save_current_template_action(self):
        key = self.get_current_template_key()
        content = self.template_text_box.get("1.0", "end-1c").strip()
        if not content:
            messagebox.showwarning("Empty Template", "Template cannot be empty.")
            return
        db_manager.set_template(key, content)
        messagebox.showinfo("Template Saved", "Your custom message template has been saved successfully!")
        self.update_live_template_preview()

    def reset_current_template_action(self):
        key = self.get_current_template_key()
        if messagebox.askyesno("Reset Template", "Reset this template back to the built-in recommended default?"):
            default_val = db_manager.reset_template(key)
            self.template_text_box.delete("1.0", "end")
            self.template_text_box.insert("1.0", default_val)
            self.update_live_template_preview()

    # -------------------------------------------------------------
    # VIEW 7: LEADS MANAGER (TABLE & EXPORTS)
    # -------------------------------------------------------------
    def build_leads_view(self):
        title = ctk.CTkLabel(self.leads_frame, text="📊 Qualified Leads Manager & Database", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 10))

        act_bar = ctk.CTkFrame(self.leads_frame, fg_color="transparent")
        act_bar.pack(fill="x", pady=(0, 10))

        btn_export_xlsx = ctk.CTkButton(
            act_bar, text="📊  Export to Excel (.xlsx)",
            fg_color="#10B981", hover_color="#059669",
            command=self.export_excel_dialog
        )
        btn_export_xlsx.pack(side="left", padx=(0, 10))

        btn_export_csv = ctk.CTkButton(
            act_bar, text="📄  Export to CSV",
            fg_color="#3B82F6", hover_color="#2563EB",
            command=self.export_csv_dialog
        )
        btn_export_csv.pack(side="left", padx=(0, 10))

        btn_edit = ctk.CTkButton(
            act_bar, text="✏️  Edit Lead",
            fg_color="#8B5CF6", hover_color="#7C3AED",
            command=self.open_edit_lead_modal
        )
        btn_edit.pack(side="left", padx=(0, 10))

        btn_delete_lead = ctk.CTkButton(
            act_bar, text="🗑️  Delete Lead",
            fg_color="#F97316", hover_color="#EA580C",
            command=self.delete_selected_lead_action
        )
        btn_delete_lead.pack(side="left", padx=(0, 10))

        btn_refresh = ctk.CTkButton(
            act_bar, text="🔄  Refresh", width=80,
            command=self.refresh_leads_table
        )
        btn_refresh.pack(side="left")

        btn_clear = ctk.CTkButton(
            act_bar, text="⚠️ Clear All",
            fg_color="#EF4444", hover_color="#DC2626",
            command=self.clear_all_leads_action
        )
        btn_clear.pack(side="right")

        table_frame = ctk.CTkFrame(self.leads_frame)
        table_frame.pack(fill="both", expand=True)

        columns = ("ID", "Name", "Category", "Phone", "Rating", "Lead Tag", "WhatsApp Status", "Email")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=18)
        self.tree.bind("<Double-1>", lambda e: self.open_edit_lead_modal())

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#1E293B", foreground="#F8FAFC", fieldbackground="#1E293B", rowheight=24)
        style.configure("Treeview.Heading", background="#0F172A", foreground="#FFFFFF", font=('Segoe UI', 10, 'bold'))
        style.map("Treeview", background=[('selected', '#2563EB')])

        col_widths = {"ID": 40, "Name": 180, "Category": 100, "Phone": 120, "Rating": 65, "Lead Tag": 160, "WhatsApp Status": 110, "Email": 140}
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=col_widths.get(col, 100), anchor="center" if col in ["ID", "Rating", "WhatsApp Status"] else "w")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)

    def refresh_leads_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        leads = db_manager.get_all_leads(limit=500)
        for l in leads:
            self.tree.insert("", "end", values=(
                l["id"], l["name"], l["category"], l["phone"],
                f"{l['rating']}★", l["lead_tag"], l["whatsapp_status"], l["email"]
            ))

    def delete_selected_lead_action(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Select a Lead", "Please select a lead row in the table to delete.")
            return

        values = self.tree.item(selected[0], "values")
        lead_id = values[0]
        lead_name = values[1]

        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete lead #{lead_id}: '{lead_name}'?"):
            db_manager.delete_lead(lead_id)
            self.refresh_leads_table()
            messagebox.showinfo("Deleted", f"Lead #{lead_id} was removed.")

    def open_edit_lead_modal(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Select a Lead", "Please select a lead row in the table to edit.")
            return

        values = self.tree.item(selected[0], "values")
        lead_id = values[0]
        lead = db_manager.get_lead_by_id(lead_id)
        if not lead:
            messagebox.showerror("Error", "Lead not found in database.")
            return

        # Modal Window
        modal = ctk.CTkToplevel(self)
        modal.title(f"✏️ Edit Lead #{lead_id}")
        modal.geometry("520x560")
        modal.resizable(False, False)
        modal.grab_set()

        ctk.CTkLabel(modal, text=f"✏️ Edit Details for: {lead['name']}", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(15, 10))

        form = ctk.CTkFrame(modal)
        form.pack(fill="both", expand=True, padx=20, pady=5)

        fields = [
            ("Business Name:", "name", lead["name"]),
            ("Category:", "category", lead["category"]),
            ("Phone Number:", "phone", lead["phone"]),
            ("Address / City:", "address", lead["address"]),
            ("Email Address:", "email", lead["email"] if lead["email"] != "None" else ""),
            ("Website URL:", "website", lead["website"] if lead["website"] != "None" else ""),
        ]

        entries = {}
        for row_i, (label_text, key, val) in enumerate(fields):
            ctk.CTkLabel(form, text=label_text, width=120, anchor="w").grid(row=row_i, column=0, padx=10, pady=6, sticky="w")
            e = ctk.CTkEntry(form, width=320)
            e.insert(0, str(val) if val else "")
            e.grid(row=row_i, column=1, padx=10, pady=6)
            entries[key] = e

        # WhatsApp Status Dropdown
        ctk.CTkLabel(form, text="WhatsApp Status:", width=120, anchor="w").grid(row=6, column=0, padx=10, pady=6, sticky="w")
        wa_status_opt = ctk.CTkOptionMenu(
            form, 
            values=["Pending", "Sent", "Follow-Up 1 Sent", "Follow-Up 2 Sent", "🟢 Replied", "Failed"],
            width=320
        )
        if lead["whatsapp_status"] in ["Pending", "Sent", "Follow-Up 1 Sent", "Follow-Up 2 Sent", "🟢 Replied", "Failed"]:
            wa_status_opt.set(lead["whatsapp_status"])
        else:
            wa_status_opt.set("Pending")
        wa_status_opt.grid(row=6, column=1, padx=10, pady=6)

        # Email Status Dropdown
        ctk.CTkLabel(form, text="Email Status:", width=120, anchor="w").grid(row=7, column=0, padx=10, pady=6, sticky="w")
        em_status_opt = ctk.CTkOptionMenu(
            form,
            values=["Pending", "Sent", "Failed"],
            width=320
        )
        em_status_opt.set(lead["email_status"] if lead["email_status"] in ["Pending", "Sent", "Failed"] else "Pending")
        em_status_opt.grid(row=7, column=1, padx=10, pady=6)

        def save_modal_changes():
            db_manager.update_lead_full(
                lead_id=lead_id,
                name=entries["name"].get().strip(),
                category=entries["category"].get().strip(),
                address=entries["address"].get().strip(),
                phone=entries["phone"].get().strip(),
                email=entries["email"].get().strip() or "None",
                website=entries["website"].get().strip() or "None",
                whatsapp_status=wa_status_opt.get(),
                email_status=em_status_opt.get()
            )
            modal.destroy()
            self.refresh_leads_table()
            messagebox.showinfo("Saved", "Lead updated successfully!")

        btn_save = ctk.CTkButton(
            modal, text="💾  Save Changes", height=38,
            font=ctk.CTkFont(weight="bold"),
            fg_color="#10B981", hover_color="#059669",
            command=save_modal_changes
        )
        btn_save.pack(pady=15)

    def export_excel_dialog(self):
        default_file = f"Leads_Export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        filepath = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=default_file, filetypes=[("Excel Files", "*.xlsx")])
        if filepath:
            success, msg = db_manager.export_db_to_excel(filepath)
            if success:
                messagebox.showinfo("Export Successful", msg)
                try:
                    os.startfile(os.path.dirname(filepath))
                except Exception:
                    pass
            else:
                messagebox.showerror("Export Failed", msg)

    def export_csv_dialog(self):
        default_file = f"Leads_Export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=default_file, filetypes=[("CSV Files", "*.csv")])
        if filepath:
            success, msg = db_manager.export_db_to_csv(filepath)
            if success:
                messagebox.showinfo("Export Successful", msg)
                try:
                    os.startfile(os.path.dirname(filepath))
                except Exception:
                    pass
            else:
                messagebox.showerror("Export Failed", msg)

    def clear_all_leads_action(self):
        if messagebox.askyesno("Confirm Clear", "Are you sure you want to delete all leads from the local database?"):
            db_manager.clear_all_leads()
            self.refresh_leads_table()

    # -------------------------------------------------------------
    # VIEW 8: SETTINGS & LICENSE
    # -------------------------------------------------------------
    def build_settings_view(self):
        title = ctk.CTkLabel(self.settings_frame, text="⚙️ Software Settings & License Configuration", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", pady=(0, 15))

        card = ctk.CTkFrame(self.settings_frame)
        card.pack(fill="x", pady=(0, 15), padx=2)

        r0 = ctk.CTkFrame(card, fg_color="transparent")
        r0.pack(fill="x", padx=15, pady=(15, 10))
        ctk.CTkLabel(r0, text="License Key:", width=160, anchor="w").pack(side="left")
        self.entry_license = ctk.CTkEntry(r0, width=320)
        self.entry_license.insert(0, db_manager.get_setting("license_key", "XWAKED-PRO-2026-LIFETIME"))
        self.entry_license.pack(side="left")

        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=(0, 10))
        ctk.CTkLabel(r1, text="Agency / Sender Name:", width=160, anchor="w").pack(side="left")
        self.entry_sender_name = ctk.CTkEntry(r1, width=320)
        self.entry_sender_name.insert(0, db_manager.get_setting("sender_name", os.getenv("SENDER_NAME", "Xwaked Web Agency")))
        self.entry_sender_name.pack(side="left")

        r2 = ctk.CTkFrame(card, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0, 10))
        ctk.CTkLabel(r2, text="My Gmail Address:", width=160, anchor="w").pack(side="left")
        self.entry_gmail_addr = ctk.CTkEntry(r2, width=320)
        self.entry_gmail_addr.insert(0, db_manager.get_setting("gmail_email", os.getenv("GMAIL_SENDER_EMAIL", "")))
        self.entry_gmail_addr.pack(side="left")

        r3 = ctk.CTkFrame(card, fg_color="transparent")
        r3.pack(fill="x", padx=15, pady=(0, 15))
        ctk.CTkLabel(r3, text="Gmail App Password:", width=160, anchor="w").pack(side="left")
        self.entry_gmail_pass = ctk.CTkEntry(r3, width=320, show="*")
        self.entry_gmail_pass.insert(0, db_manager.get_setting("gmail_app_password", os.getenv("GMAIL_APP_PASSWORD", "")))
        self.entry_gmail_pass.pack(side="left")

        btn_save = ctk.CTkButton(
            self.settings_frame, text="💾  Save Settings", height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#10B981", hover_color="#059669",
            command=self.save_settings_action
        )
        btn_save.pack(anchor="w", pady=(10, 0))

    def save_settings_action(self):
        db_manager.set_setting("license_key", self.entry_license.get().strip())
        db_manager.set_setting("sender_name", self.entry_sender_name.get().strip())
        db_manager.set_setting("gmail_email", self.entry_gmail_addr.get().strip())
        db_manager.set_setting("gmail_app_password", self.entry_gmail_pass.get().strip())
        messagebox.showinfo("Settings Saved", "Your settings have been saved successfully!")


def main():
    app = XwakedApp()
    app.mainloop()


if __name__ == "__main__":
    main()
