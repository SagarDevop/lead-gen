"""
=============================================================================
💼 JOB FINDER PRO - ENTRY LEVEL, INTERNSHIP & DATA ENTRY MACHINE
=============================================================================
"सुबह खोलूँ → अच्छे relevant jobs दिखें → जल्दी से shortlist/apply करूँ → जो apply किया उसका record रहे."

Features:
- ⭐ Tab 1: Recommended Jobs (Curated High-Match Queue)
- 🔍 Tab 2: Live Scraped Jobs (Targeted Search Results Sheet)
- 📋 Tab 3: Application Tracker (Applied / Interviews / Saved)
- 📊 Multi-Sheet Excel Exporter (Clickable Apply links in separate sheets)
- 🎓 Filters: Entry Level / Intern / Data Entry / Fresher (0-1 yr)
- 🇮🇳 India (Delhi, Noida, Gurgaon, Bangalore, Mumbai, etc.)
- 🌍 Foreign (Strictly Remote / Worldwide only)
"""

import os
import sys
import webbrowser
import threading
import subprocess
from datetime import datetime

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import customtkinter as ctk
from tkinter import ttk, messagebox

from core.profile_config import get_user_profile, save_user_profile
from core.ats_scrapers import scrape_all_companies
from core.portal_scrapers import fetch_all_portal_jobs
from core.deduplicator import deduplicate_job_list
from core.job_filter import filter_jobs
from core import job_db
from export.job_exporter import export_to_excel

# Clean Dark Theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class JobFinderProApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("🎯 Job Finder Pro - Entry Level, Intern & Data Entry Jobs")
        self.geometry("1240x800")
        self.minsize(1050, 700)

        # Profile cache
        self.profile = get_user_profile()

        # Grid Layout
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Build UI Sections
        self.create_top_header()
        self.create_scraper_bar()
        self.create_main_container()

        # Initial data load
        self.refresh_stats_bar()
        self.load_recommended_queue()
        self.refresh_scraped_table()
        self.refresh_tracker_table()

    # -------------------------------------------------------------
    # 1. TOP HEADER & QUICK STATS COUNTERS
    # -------------------------------------------------------------
    def create_top_header(self):
        self.header_frame = ctk.CTkFrame(self, height=68, corner_radius=0, fg_color="#111827")
        self.header_frame.grid(row=0, column=0, sticky="ew")
        self.header_frame.grid_columnconfigure(1, weight=1)

        # Left Title
        title_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        title_box.grid(row=0, column=0, padx=20, pady=10, sticky="w")

        lbl_app = ctk.CTkLabel(title_box, text="🎯 JOB FINDER PRO", font=ctk.CTkFont(size=20, weight="bold", family="Segoe UI"))
        lbl_app.pack(anchor="w")

        lbl_sub = ctk.CTkLabel(
            title_box, 
            text="🎓 Entry Level • 🎓 Internships • ⌨️ Data Entry • 🇮🇳 India + 🌍 Remote", 
            font=ctk.CTkFont(size=11), 
            text_color="#10B981"
        )
        lbl_sub.pack(anchor="w")

        # Center Stats Counter
        self.stats_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        self.stats_box.grid(row=0, column=1, padx=10, pady=10)

        self.lbl_stat_queue = ctk.CTkLabel(self.stats_box, text="⭐ Recommended: 0", font=ctk.CTkFont(size=13, weight="bold"), text_color="#F59E0B")
        self.lbl_stat_queue.pack(side="left", padx=10)

        self.lbl_stat_scraped = ctk.CTkLabel(self.stats_box, text="🔍 Scraped: 0", font=ctk.CTkFont(size=13, weight="bold"), text_color="#06B6D4")
        self.lbl_stat_scraped.pack(side="left", padx=10)

        self.lbl_stat_applied = ctk.CTkLabel(self.stats_box, text="🚀 Applied: 0", font=ctk.CTkFont(size=13, weight="bold"), text_color="#3B82F6")
        self.lbl_stat_applied.pack(side="left", padx=10)

        self.lbl_stat_interview = ctk.CTkLabel(self.stats_box, text="🎯 Interviews: 0", font=ctk.CTkFont(size=13, weight="bold"), text_color="#EC4899")
        self.lbl_stat_interview.pack(side="left", padx=10)

        self.lbl_stat_saved = ctk.CTkLabel(self.stats_box, text="💾 Saved: 0", font=ctk.CTkFont(size=13, weight="bold"), text_color="#8B5CF6")
        self.lbl_stat_saved.pack(side="left", padx=10)

        # Right Excel Export Button
        btn_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        btn_box.grid(row=0, column=2, padx=20, pady=10, sticky="e")

        self.btn_export = ctk.CTkButton(
            btn_box, text="📊 Excel Export (Multi-Sheet)", width=175, height=36,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#047857", hover_color="#065F46",
            command=self.export_excel_action
        )
        self.btn_export.pack(side="left")

    def refresh_stats_bar(self):
        c = job_db.get_tracker_counts()
        rec_count = len(job_db.get_recommended_jobs(min_score=30, limit=1000))
        scraped_count = len(job_db.get_scraped_jobs(limit=1000))

        self.lbl_stat_queue.configure(text=f"⭐ Recommended: {rec_count}")
        self.lbl_stat_scraped.configure(text=f"🔍 Scraped: {scraped_count}")
        self.lbl_stat_applied.configure(text=f"🚀 Applied: {c['applied']}")
        self.lbl_stat_interview.configure(text=f"🎯 Interviews: {c['interviewing']}")
        self.lbl_stat_saved.configure(text=f"💾 Saved: {c['saved']}")

    # -------------------------------------------------------------
    # 2. QUICK SCRAPER OPTION BAR (ENTRY LEVEL / INTERN / DATA ENTRY)
    # -------------------------------------------------------------
    def create_scraper_bar(self):
        self.scraper_card = ctk.CTkFrame(self, height=88, corner_radius=8, fg_color="#1E293B")
        self.scraper_card.grid(row=1, column=0, sticky="ew", padx=15, pady=(10, 5))

        # Row 1: Search input + Quick Presets + Scrape Button
        r1 = ctk.CTkFrame(self.scraper_card, fg_color="transparent")
        r1.pack(fill="x", padx=12, pady=(10, 6))

        ctk.CTkLabel(r1, text="🔍 Search & Scrape Target:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=(0, 8))

        self.entry_scrape_query = ctk.CTkEntry(
            r1, placeholder_text="e.g. Intern, Data Entry, Entry Level, React Fresher, Assistant",
            width=300, height=36
        )
        self.entry_scrape_query.insert(0, "Intern, Data Entry, Entry Level, Fresher, React")
        self.entry_scrape_query.pack(side="left", padx=(0, 10))

        # 1-Click Presets
        btn_preset_intern = ctk.CTkButton(
            r1, text="🎓 Intern / Fresher", height=34, width=135,
            fg_color="#334155", hover_color="#475569", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.set_scrape_preset("Intern, Internship, Entry Level, Fresher, Junior")
        )
        btn_preset_intern.pack(side="left", padx=(0, 6))

        btn_preset_de = ctk.CTkButton(
            r1, text="⌨️ Data Entry", height=34, width=105,
            fg_color="#334155", hover_color="#475569", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.set_scrape_preset("Data Entry, Back Office, Excel, Assistant, Clerk")
        )
        btn_preset_de.pack(side="left", padx=(0, 6))

        btn_preset_react = ctk.CTkButton(
            r1, text="💻 MERN / React", height=34, width=125,
            fg_color="#334155", hover_color="#475569", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.set_scrape_preset("React, MERN, Frontend, JavaScript, Node, Web Developer")
        )
        btn_preset_react.pack(side="left", padx=(0, 12))

        # Start Scrape Button
        self.btn_run_scrape = ctk.CTkButton(
            r1, text="🚀  Scrape Jobs Now", height=36, width=160,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#10B981", hover_color="#059669",
            command=self.start_targeted_scrape_thread
        )
        self.btn_run_scrape.pack(side="right")

    def set_scrape_preset(self, text_val):
        self.entry_scrape_query.delete(0, "end")
        self.entry_scrape_query.insert(0, text_val)

    # -------------------------------------------------------------
    # 3. MAIN CONTAINER (3 SEPARATE DEDICATED TABS)
    # -------------------------------------------------------------
    def create_main_container(self):
        self.tabview = ctk.CTkTabview(self, corner_radius=8, fg_color="#1F2937")
        self.tabview.grid(row=2, column=0, sticky="nsew", padx=15, pady=(5, 15))

        self.tab_recommended = self.tabview.add("⭐ Recommended Jobs (Apply Queue)")
        self.tab_scraped = self.tabview.add("🔍 Live Scraped Jobs")
        self.tab_tracker = self.tabview.add("📋 Application Tracker (Applied & Interviews)")

        self.build_recommended_tab()
        self.build_scraped_tab()
        self.build_tracker_tab()

    # -------------------------------------------------------------
    # TAB 1: ⭐ RECOMMENDED JOBS (APPLY QUEUE)
    # -------------------------------------------------------------
    def build_recommended_tab(self):
        tool_row = ctk.CTkFrame(self.tab_recommended, fg_color="transparent")
        tool_row.pack(fill="x", pady=(4, 6))

        lbl_desc = ctk.CTkLabel(
            tool_row,
            text="Curated high-match queue for Entry Level, Internships & Data Entry (India + Foreign Remote).",
            font=ctk.CTkFont(size=12), text_color="#9CA3AF"
        )
        lbl_desc.pack(side="left")

        btn_refresh_q = ctk.CTkButton(
            tool_row, text="🔄 Refresh Recommended", width=160, height=28,
            command=self.load_recommended_queue
        )
        btn_refresh_q.pack(side="right")

        # Scrollable Cards Container
        self.queue_scroll = ctk.CTkScrollableFrame(self.tab_recommended, fg_color="#111827", corner_radius=8)
        self.queue_scroll.pack(fill="both", expand=True, padx=2, pady=2)

    def load_recommended_queue(self):
        for widget in self.queue_scroll.winfo_children():
            widget.destroy()

        self.refresh_stats_bar()
        min_score = 30
        jobs = job_db.get_recommended_jobs(min_score=min_score, limit=60)

        if not jobs:
            empty_lbl = ctk.CTkLabel(
                self.queue_scroll,
                text="🎉 All caught up!\nNo pending recommended jobs in your queue right now.\n\nClick '🚀 Scrape Jobs Now' above to fetch fresh Entry Level / Intern / Data Entry postings!",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color="#9CA3AF"
            )
            empty_lbl.pack(pady=70)
            return

        for idx, job in enumerate(jobs, 1):
            self.create_job_card(self.queue_scroll, job, idx)

    def create_job_card(self, parent, job, rank_num):
        card = ctk.CTkFrame(parent, fg_color="#1F2937", corner_radius=8, border_width=1, border_color="#374151")
        card.pack(fill="x", pady=6, padx=6)

        # Row 1: Rank, Title, Company, Score Badge
        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=(12, 4))

        title_txt = f"#{rank_num}.  {job.get('title', 'Entry Level Role')}"
        lbl_title = ctk.CTkLabel(r1, text=title_txt, font=ctk.CTkFont(size=15, weight="bold"))
        lbl_title.pack(side="left")

        comp_txt = f"  @  {job.get('company_name', 'Company')}"
        lbl_comp = ctk.CTkLabel(r1, text=comp_txt, font=ctk.CTkFont(size=14, weight="bold"), text_color="#60A5FA")
        lbl_comp.pack(side="left")

        score = job.get("match_score", 70)
        score_color = "#10B981" if score >= 80 else "#F59E0B" if score >= 65 else "#3B82F6"
        lbl_score = ctk.CTkLabel(
            r1, text=f"  ⭐ {score}% Match  ",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=score_color, corner_radius=6, text_color="#FFFFFF"
        )
        lbl_score.pack(side="right")

        # Row 2: Location, Experience, Source
        r2 = ctk.CTkFrame(card, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0, 6))

        loc_val = job.get("location", "Remote")
        loc_icon = "🇮🇳" if any(c in loc_val.lower() for c in ["india", "delhi", "bangalore", "pune", "mumbai", "noida", "gurgaon"]) else "🌍"
        loc_txt = f"{loc_icon} {loc_val}   •   📅 {job.get('date_posted', 'Recent')}   •   🏢 {job.get('ats_source', 'Direct Career Portal')}"
        lbl_meta = ctk.CTkLabel(r2, text=loc_txt, font=ctk.CTkFont(size=11), text_color="#9CA3AF")
        lbl_meta.pack(side="left")

        # Row 3: Match Tags
        r3 = ctk.CTkFrame(card, fg_color="transparent")
        r3.pack(fill="x", padx=15, pady=(0, 10))

        tags = job.get("match_tags_list", [])
        if tags:
            tag_str = "   ".join([f"[{t}]" for t in tags[:5]])
            lbl_tags = ctk.CTkLabel(r3, text=tag_str, font=ctk.CTkFont(size=11, weight="bold"), text_color="#34D399")
            lbl_tags.pack(side="left")

        # Row 4: Action Buttons (Apply + Save, Save, Skip)
        r4 = ctk.CTkFrame(card, fg_color="transparent")
        r4.pack(fill="x", padx=15, pady=(0, 12))

        btn_apply = ctk.CTkButton(
            r4, text="⚡  Apply + Mark Applied", height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#10B981", hover_color="#059669",
            command=lambda: self.one_click_apply_and_save(job, card)
        )
        btn_apply.pack(side="left", padx=(0, 10))

        btn_save = ctk.CTkButton(
            r4, text="💾  Save", height=34, width=80,
            fg_color="#3B82F6", hover_color="#2563EB",
            command=lambda: self.mark_job_saved(job, card)
        )
        btn_save.pack(side="left", padx=(0, 10))

        btn_skip = ctk.CTkButton(
            r4, text="❌  Skip", height=34, width=80,
            fg_color="#4B5563", hover_color="#374151",
            command=lambda: self.mark_job_skipped(job, card)
        )
        btn_skip.pack(side="left")

    def one_click_apply_and_save(self, job, card_widget=None):
        url = job.get("apply_url")
        if url:
            webbrowser.open(url)
        job_db.update_job_status(job["job_id"], "Applied")
        if card_widget:
            card_widget.destroy()
        self.refresh_stats_bar()
        self.refresh_tracker_table()
        self.refresh_scraped_table()

    def mark_job_saved(self, job, card_widget=None):
        job_db.update_job_status(job["job_id"], "Saved")
        if card_widget:
            card_widget.destroy()
        self.refresh_stats_bar()
        self.refresh_tracker_table()
        self.refresh_scraped_table()

    def mark_job_skipped(self, job, card_widget=None):
        job_db.update_job_status(job["job_id"], "Rejected")
        if card_widget:
            card_widget.destroy()
        self.refresh_stats_bar()

    # -------------------------------------------------------------
    # TAB 2: 🔍 LIVE SCRAPED JOBS (SEPARATE SEARCH RESULTS SHEET)
    # -------------------------------------------------------------
    def build_scraped_tab(self):
        bar = ctk.CTkFrame(self.tab_scraped, fg_color="transparent")
        bar.pack(fill="x", pady=(4, 8))

        ctk.CTkLabel(bar, text="Filter Scraped:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 6))

        self.entry_filter_scraped = ctk.CTkEntry(bar, placeholder_text="Filter by role, company or location...", width=260, height=32)
        self.entry_filter_scraped.pack(side="left", padx=(0, 10))
        self.entry_filter_scraped.bind("<Return>", lambda e: self.refresh_scraped_table())

        btn_filter = ctk.CTkButton(
            bar, text="🔍 Filter", width=75, height=32,
            fg_color="#334155", hover_color="#475569",
            command=self.refresh_scraped_table
        )
        btn_filter.pack(side="left", padx=(0, 15))

        btn_apply_sel = ctk.CTkButton(
            bar, text="⚡ Apply + Mark Applied", height=32,
            fg_color="#10B981", hover_color="#059669", font=ctk.CTkFont(size=12, weight="bold"),
            command=self.apply_scraped_selected
        )
        btn_apply_sel.pack(side="left", padx=(0, 8))

        btn_save_sel = ctk.CTkButton(
            bar, text="💾 Save Selected", height=32, width=110,
            fg_color="#3B82F6", hover_color="#2563EB",
            command=self.save_scraped_selected
        )
        btn_save_sel.pack(side="left", padx=(0, 8))

        btn_open = ctk.CTkButton(
            bar, text="🔗 Open Link", height=32, width=90,
            fg_color="#475569", hover_color="#64748B",
            command=self.open_scraped_selected_url
        )
        btn_open.pack(side="left", padx=(0, 8))

        btn_clear_scraped = ctk.CTkButton(
            bar, text="🗑️ Clear Scraped", height=32, width=110,
            fg_color="#EF4444", hover_color="#DC2626",
            command=self.clear_scraped_action
        )
        btn_clear_scraped.pack(side="right")

        # Table
        table_frame = ctk.CTkFrame(self.tab_scraped)
        table_frame.pack(fill="both", expand=True)

        cols = ("Score", "Company", "Title", "Location", "Posted", "Source", "Status")
        self.scraped_tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="browse")

        self.scraped_tree.heading("Score", text="Match %")
        self.scraped_tree.heading("Company", text="Company")
        self.scraped_tree.heading("Title", text="Job Title")
        self.scraped_tree.heading("Location", text="Location")
        self.scraped_tree.heading("Posted", text="Date Posted")
        self.scraped_tree.heading("Source", text="Portal / ATS")
        self.scraped_tree.heading("Status", text="Status")

        self.scraped_tree.column("Score", width=70, anchor="center")
        self.scraped_tree.column("Company", width=170, anchor="w")
        self.scraped_tree.column("Title", width=330, anchor="w")
        self.scraped_tree.column("Location", width=200, anchor="w")
        self.scraped_tree.column("Posted", width=95, anchor="center")
        self.scraped_tree.column("Source", width=120, anchor="center")
        self.scraped_tree.column("Status", width=90, anchor="center")

        scroller = ttk.Scrollbar(table_frame, orient="vertical", command=self.scraped_tree.yview)
        self.scraped_tree.configure(yscrollcommand=scroller.set)
        self.scraped_tree.pack(side="left", fill="both", expand=True)
        scroller.pack(side="right", fill="y")

        self.scraped_tree.bind("<Double-1>", lambda e: self.open_scraped_selected_url())
        self.scraped_data_map = {}

    def refresh_scraped_table(self):
        for item in self.scraped_tree.get_children():
            self.scraped_tree.delete(item)

        filter_q = self.entry_filter_scraped.get().strip() if hasattr(self, 'entry_filter_scraped') else ""
        jobs = job_db.get_scraped_jobs(search_query=filter_q, limit=500)

        self.scraped_data_map = {}
        for j in jobs:
            loc = j.get("location", "Remote")
            loc_disp = ("🇮🇳 " if any(c in loc.lower() for c in ["india", "delhi", "bangalore", "pune", "mumbai", "noida", "gurgaon"]) else "🌍 ") + loc
            item_id = self.scraped_tree.insert(
                "", "end",
                values=(
                    f"{j.get('match_score', 0)}%",
                    j.get("company_name", ""),
                    j.get("title", ""),
                    loc_disp,
                    j.get("date_posted", ""),
                    j.get("ats_source", ""),
                    j.get("status", "New")
                )
            )
            self.scraped_data_map[item_id] = j

    def open_scraped_selected_url(self):
        sel = self.scraped_tree.selection()
        if not sel:
            return
        job = self.scraped_data_map.get(sel[0])
        if job and job.get("apply_url"):
            webbrowser.open(job["apply_url"])

    def apply_scraped_selected(self):
        sel = self.scraped_tree.selection()
        if not sel:
            messagebox.showinfo("Select Job", "Please select a job from the table first.")
            return
        job = self.scraped_data_map.get(sel[0])
        if job:
            self.one_click_apply_and_save(job)

    def save_scraped_selected(self):
        sel = self.scraped_tree.selection()
        if not sel:
            messagebox.showinfo("Select Job", "Please select a job from the table first.")
            return
        job = self.scraped_data_map.get(sel[0])
        if job:
            self.mark_job_saved(job)

    def clear_scraped_action(self):
        if messagebox.askyesno("Clear Scraped Jobs", "Clear all unapplied scraped search jobs? (Recommended jobs & tracked applications will remain intact)"):
            deleted = job_db.clear_scraped_jobs()
            self.refresh_scraped_table()
            self.refresh_stats_bar()
            messagebox.showinfo("Cleared", f"Cleared {deleted} scraped search listings.")

    # -------------------------------------------------------------
    # TAB 3: 📋 APPLICATION TRACKER
    # -------------------------------------------------------------
    def build_tracker_tab(self):
        bar = ctk.CTkFrame(self.tab_tracker, fg_color="transparent")
        bar.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(bar, text="Filter Stage:", width=90, anchor="w").pack(side="left")
        self.tracker_status_dropdown = ctk.CTkOptionMenu(
            bar,
            values=["ALL Tracked", "Applied", "Interviewing", "Saved", "Offer", "Rejected"],
            width=150,
            command=lambda v: self.refresh_tracker_table()
        )
        self.tracker_status_dropdown.pack(side="left", padx=(0, 15))

        btn_to_interview = ctk.CTkButton(
            bar, text="🎯 Move to Interview", height=32,
            fg_color="#EC4899", hover_color="#DB2777",
            command=lambda: self.update_tracker_selected_status("Interviewing")
        )
        btn_to_interview.pack(side="left", padx=(0, 8))

        btn_to_offer = ctk.CTkButton(
            bar, text="🏆 Got Offer!", height=32,
            fg_color="#10B981", hover_color="#059669",
            command=lambda: self.update_tracker_selected_status("Offer")
        )
        btn_to_offer.pack(side="left", padx=(0, 8))

        btn_open = ctk.CTkButton(
            bar, text="🔗 Re-open Apply Link", height=32,
            fg_color="#3B82F6", hover_color="#2563EB",
            command=self.open_tracker_selected_url
        )
        btn_open.pack(side="left", padx=(0, 8))

        btn_del = ctk.CTkButton(
            bar, text="🗑️ Remove", height=32, width=80,
            fg_color="#EF4444", hover_color="#DC2626",
            command=self.delete_tracker_selected
        )
        btn_del.pack(side="right")

        # Table
        table_frame = ctk.CTkFrame(self.tab_tracker)
        table_frame.pack(fill="both", expand=True)

        cols = ("Status", "Company", "Title", "Location", "Posted")
        self.tracker_tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="browse")

        self.tracker_tree.heading("Status", text="Current Status")
        self.tracker_tree.heading("Company", text="Company")
        self.tracker_tree.heading("Title", text="Job Title")
        self.tracker_tree.heading("Location", text="Location")
        self.tracker_tree.heading("Posted", text="Date Posted")

        self.tracker_tree.column("Status", width=130, anchor="center")
        self.tracker_tree.column("Company", width=180, anchor="w")
        self.tracker_tree.column("Title", width=340, anchor="w")
        self.tracker_tree.column("Location", width=220, anchor="w")
        self.tracker_tree.column("Posted", width=110, anchor="center")

        scroller = ttk.Scrollbar(table_frame, orient="vertical", command=self.tracker_tree.yview)
        self.tracker_tree.configure(yscrollcommand=scroller.set)
        self.tracker_tree.pack(side="left", fill="both", expand=True)
        scroller.pack(side="right", fill="y")

        self.tracker_tree.bind("<Double-1>", lambda e: self.open_tracker_selected_url())
        self.tracker_data_map = {}

    def refresh_tracker_table(self):
        for item in self.tracker_tree.get_children():
            self.tracker_tree.delete(item)

        status_val = self.tracker_status_dropdown.get()
        filter_status = "ALL" if "ALL" in status_val else status_val

        jobs = job_db.get_all_jobs(status_filter=filter_status, limit=500)
        if filter_status == "ALL":
            jobs = [j for j in jobs if j.get("status") != "New"]

        self.tracker_data_map = {}
        for j in jobs:
            item_id = self.tracker_tree.insert(
                "", "end",
                values=(
                    j.get("status", "Applied"),
                    j.get("company_name", ""),
                    j.get("title", ""),
                    j.get("location", ""),
                    j.get("date_posted", "")
                )
            )
            self.tracker_data_map[item_id] = j

    def open_tracker_selected_url(self):
        sel = self.tracker_tree.selection()
        if not sel:
            return
        job = self.tracker_data_map.get(sel[0])
        if job and job.get("apply_url"):
            webbrowser.open(job["apply_url"])

    def update_tracker_selected_status(self, new_status):
        sel = self.tracker_tree.selection()
        if not sel:
            return
        job = self.tracker_data_map.get(sel[0])
        if job:
            job_db.update_job_status(job["job_id"], new_status)
            self.refresh_tracker_table()
            self.refresh_scraped_table()
            self.refresh_stats_bar()

    def delete_tracker_selected(self):
        sel = self.tracker_tree.selection()
        if not sel:
            return
        job = self.tracker_data_map.get(sel[0])
        if job and messagebox.askyesno("Delete", f"Remove '{job['title']}' from tracker?"):
            job_db.delete_job(job["job_id"])
            self.refresh_tracker_table()
            self.refresh_scraped_table()
            self.refresh_stats_bar()

    # -------------------------------------------------------------
    # 4. MULTI-SHEET EXCEL EXPORT ACTION
    # -------------------------------------------------------------
    def export_excel_action(self):
        rec_jobs = job_db.get_recommended_jobs(min_score=0, limit=100)
        scraped_jobs = job_db.get_scraped_jobs(limit=50)
        tracked_jobs = [j for j in job_db.get_all_jobs(limit=500) if j.get("status") != "New"]

        sheets_data = {
            "⭐ Recommended Jobs": rec_jobs,
            "🔍 Scraped Jobs": scraped_jobs,
            "📋 Application Tracker": tracked_jobs
        }

        total_count = len(rec_jobs) + len(scraped_jobs) + len(tracked_jobs)
        if total_count == 0:
            messagebox.showinfo("No Jobs", "No jobs found to export.")
            return

        path = export_to_excel(sheets_data)
        messagebox.showinfo(
            "Export Complete",
            f"✅ Exported {total_count} valid jobs across 3 separate sheets in Excel!\n\n"
            f"1. ⭐ Recommended Jobs ({len(rec_jobs)})\n"
            f"2. 🔍 Scraped Jobs ({len(scraped_jobs)})\n"
            f"3. 📋 Application Tracker ({len(tracked_jobs)})\n\n"
            f"File saved at:\n{path}"
        )

    # -------------------------------------------------------------
    # 5. TARGETED SCRAPER THREAD (Saves top 20-30 valid India jobs)
    # -------------------------------------------------------------
    def start_targeted_scrape_thread(self):
        query = self.entry_scrape_query.get().strip()
        self.btn_run_scrape.configure(state="disabled", text="⏳ Scraping Top 25 Jobs...")

        # Update profile with current search query keywords
        self.profile["target_roles"] = query
        save_user_profile(self.profile)

        def worker():
            try:
                # 1. Fetch from Company ATS Boards
                companies = job_db.get_companies()
                raw_ats = scrape_all_companies(companies, max_workers=18)

                # 2. Fetch from Public Portals (RemoteOK, Himalayas)
                raw_portals = fetch_all_portal_jobs()

                all_raw = raw_ats + raw_portals

                # 3. Deduplicate
                unique_jobs = deduplicate_job_list(all_raw)

                # 4. Filter & keep ONLY top 25-30 valid, open India jobs
                added = job_db.add_jobs_bulk(unique_jobs, self.profile, batch_source="SCRAPED", target_limit=25)

                # 5. Refresh UI
                self.after(0, self.load_recommended_queue)
                self.after(0, self.refresh_scraped_table)
                self.after(0, self.refresh_tracker_table)
                self.after(0, self.refresh_stats_bar)
                self.after(0, lambda: self.tabview.set("🔍 Live Scraped Jobs"))

                info_txt = (
                    f"🎉 Scrape Finished!\n\n"
                    f"• Valid & Open India Jobs Added: {added}\n"
                    f"• Filtered: Strictly Entry Level / Intern / Data Entry / India\n"
                    f"• Clean Target: 20-30 high-match listings\n\n"
                    f"Saved into '🔍 Live Scraped Jobs' sheet!"
                )
                self.after(0, lambda msg=info_txt: messagebox.showinfo("Scrape Complete", msg))

            except Exception as e:
                err_txt = str(e)
                self.after(0, lambda err=err_txt: messagebox.showerror("Scrape Error", err))
            finally:
                self.after(0, lambda: self.btn_run_scrape.configure(state="normal", text="🚀  Scrape Jobs Now"))

        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    app = JobFinderProApp()
    app.mainloop()
