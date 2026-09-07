"""
User Job Hunting Profile & Preference Configuration.
Supports Entry Level, Intern, Data Entry, and Fresher Developer roles.
"""

import json
import sqlite3
import os

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_FILE = os.path.join(DB_DIR, "jobs.db")

DEFAULT_PROFILE = {
    "user_name": "Sagar",
    "target_roles": "Entry Level, Intern, Internship, Data Entry, Fresher, Junior Developer, MERN Developer, React Developer, Web Developer, Assistant",
    "experience_level": "Entry Level / Intern / Fresher (0-1 yr)",
    "preferred_locations": "Delhi, Noida, Gurgaon, Bangalore, Mumbai, Pune, Remote, India, Flexible",
    "preferred_tech": "Data Entry, Excel, Computer, React, Node, JavaScript, Python, HTML, CSS, Web Development, English, Office",
    "exclude_keywords": "Senior, Lead, Staff, Principal, Architect, 3+ years, 4+ years, 5+ years, 6+ years, 8+ years, Manager, Director",
    "min_match_score": 45,
    "daily_queue_limit": 50
}


def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_profile_table():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_profile (
        id INTEGER PRIMARY KEY,
        config_json TEXT
    )
    """)
    cursor.execute("SELECT config_json FROM user_profile WHERE id = 1")
    row = cursor.fetchone()
    if not row:
        cursor.execute("INSERT INTO user_profile (id, config_json) VALUES (1, ?)", (json.dumps(DEFAULT_PROFILE),))
        conn.commit()
    conn.close()


def get_user_profile():
    init_profile_table()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT config_json FROM user_profile WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    if row and row[0]:
        try:
            stored = json.loads(row[0])
            merged = {**DEFAULT_PROFILE, **stored}
            return merged
        except Exception:
            return DEFAULT_PROFILE
    return DEFAULT_PROFILE


def save_user_profile(profile_dict):
    init_profile_table()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE user_profile SET config_json = ? WHERE id = 1", (json.dumps(profile_dict),))
    conn.commit()
    conn.close()
    return True
