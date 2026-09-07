"""
Enhanced SQLite Database Manager for Personal Job Hunting Machine.
Stores jobs with calculated relevance scores, match tags, missing skills, and status tracking.
"""

import os
import sys
import json
import sqlite3
from datetime import datetime, date

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CORE_DIR = os.path.abspath(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

try:
    from core.company_directory import get_all_seed_companies
    from core.relevance_scorer import calculate_job_relevance
    from core.profile_config import get_user_profile
except (ImportError, ModuleNotFoundError):
    from company_directory import get_all_seed_companies
    from relevance_scorer import calculate_job_relevance
    from profile_config import get_user_profile




DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_FILE = os.path.join(DB_DIR, "jobs.db")


def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=30000;")
    except Exception:
        pass
    return conn




def init_db():
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # 1. Enhanced Jobs Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT UNIQUE,
            company_name TEXT,
            ats_source TEXT,
            title TEXT,
            department TEXT,
            location TEXT,
            work_type TEXT DEFAULT 'Full-time',
            apply_url TEXT,
            date_posted TEXT,
            description TEXT,
            match_score INTEGER DEFAULT 0,
            match_tags TEXT DEFAULT '',
            missing_skills TEXT DEFAULT '',
            match_category TEXT DEFAULT 'GOOD',
            status TEXT DEFAULT 'New',
            is_bookmarked INTEGER DEFAULT 0,
            scraped_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # 2. Add columns if missing in existing DB (migration safe)
        for col_def in [
            "match_score INTEGER DEFAULT 0",
            "match_tags TEXT DEFAULT ''",
            "missing_skills TEXT DEFAULT ''",
            "match_category TEXT DEFAULT 'GOOD'",
            "scraped_date TEXT",
            "batch_source TEXT DEFAULT 'RECOMMENDED'"
        ]:
            try:
                cursor.execute(f"ALTER TABLE jobs ADD COLUMN {col_def}")
            except Exception:
                pass

        # 3. Companies Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            ats TEXT,
            token TEXT,
            category TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # Seed default companies if empty
        cursor.execute("SELECT COUNT(*) FROM companies")
        if cursor.fetchone()[0] == 0:
            seed_comps = get_all_seed_companies()
            for comp in seed_comps:
                cursor.execute("""
                INSERT OR IGNORE INTO companies (name, ats, token, category, is_active)
                VALUES (?, ?, ?, ?, 1)
                """, (comp["name"], comp["ats"], comp["token"], comp.get("category", "Tech")))

        conn.commit()
        conn.close()
    except Exception:
        pass



def to_safe_str(val, default=""):
    if val is None:
        return default
    if isinstance(val, (list, tuple, set)):
        return " ".join(to_safe_str(x) for x in val if x).strip()
    if isinstance(val, dict):
        return " ".join(to_safe_str(v) for v in val.values() if v).strip()
    return str(val).strip()


def add_jobs_bulk(job_list, profile=None, batch_source="RECOMMENDED", target_limit=30):
    """
    Inserts ONLY valid, open, qualified jobs (India + Remote open to India).
    Drops foreign onsite, senior 3+ yrs, and skips.
    For SCRAPED batch, keeps top 20-30 best valid India matches.
    """
    if not job_list:
        return 0

    init_db()
    if profile is None:
        profile = get_user_profile()

    # 1. Filter and score all jobs
    scored_valid_jobs = []
    for j in job_list:
        score, tags, missing, category = calculate_job_relevance(j, profile)
        # Strictly reject invalid, foreign onsite, or senior jobs
        if category == "SKIP" or score < 35:
            continue
        scored_valid_jobs.append((score, tags, missing, category, j))

    # 2. Sort by match score descending
    scored_valid_jobs.sort(key=lambda x: x[0], reverse=True)

    # 3. For on-demand SCRAPED batches, limit to target 20-30 clean valid jobs
    if batch_source == "SCRAPED":
        clear_scraped_jobs()
        if target_limit and len(scored_valid_jobs) > target_limit:
            scored_valid_jobs = scored_valid_jobs[:target_limit]

    conn = get_connection()
    cursor = conn.cursor()
    new_count = 0
    today_str = date.today().strftime("%Y-%m-%d")

    for score, tags, missing, category, j in scored_valid_jobs:
        tags_str = json.dumps(tags)
        missing_str = json.dumps(missing)

        j_id = to_safe_str(j.get("job_id"))
        comp_name = to_safe_str(j.get("company_name"))
        ats_src = to_safe_str(j.get("ats_source"))
        title = to_safe_str(j.get("title"))
        dept = to_safe_str(j.get("department"))
        loc = to_safe_str(j.get("location"), "Remote / Flexible")
        w_type = to_safe_str(j.get("work_type"), "Full-time")
        app_url = to_safe_str(j.get("apply_url"))
        d_posted = to_safe_str(j.get("date_posted"))
        desc = to_safe_str(j.get("description"))

        try:
            cursor.execute("""
            INSERT INTO jobs (
                job_id, company_name, ats_source, title, department, 
                location, work_type, apply_url, date_posted, description,
                match_score, match_tags, missing_skills, match_category,
                scraped_date, batch_source, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'New')
            """, (
                j_id,
                comp_name,
                ats_src,
                title,
                dept,
                loc,
                w_type,
                app_url,
                d_posted,
                desc,
                score,
                tags_str,
                missing_str,
                category,
                today_str,
                batch_source
            ))
            new_count += 1
        except sqlite3.IntegrityError:
            # Update score and info if already exists
            cursor.execute("""
            UPDATE jobs SET 
                match_score = ?, match_tags = ?, missing_skills = ?, match_category = ?, batch_source = ?
            WHERE job_id = ?
            """, (score, tags_str, missing_str, category, batch_source, j.get("job_id")))
            new_count += 1
        except Exception:
            pass

    conn.commit()
    conn.close()
    return new_count



def recalculate_all_scores(profile=None):
    """Recalculates match scores for all stored jobs using the current user profile."""
    init_db()
    if profile is None:
        profile = get_user_profile()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM jobs")
    rows = cursor.fetchall()

    for r in rows:
        j_dict = dict(r)
        score, tags, missing, category = calculate_job_relevance(j_dict, profile)
        cursor.execute("""
        UPDATE jobs SET match_score = ?, match_tags = ?, missing_skills = ?, match_category = ?
        WHERE id = ?
        """, (score, json.dumps(tags), json.dumps(missing), category, j_dict["id"]))

    conn.commit()
    conn.close()
    return len(rows)


def get_recommended_jobs(min_score=40, limit=50):
    """
    Returns high-match recommended jobs ready to apply.
    """
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    query = """
    SELECT * FROM jobs 
    WHERE status IN ('New', 'Saved') 
      AND (batch_source = 'RECOMMENDED' OR batch_source IS NULL)
      AND match_score >= ? AND match_category != 'SKIP'
    ORDER BY match_score DESC, date_posted DESC LIMIT ?
    """
    cursor.execute(query, (min_score, limit))
    rows = cursor.fetchall()
    jobs = []
    for r in rows:
        d = dict(r)
        try:
            d["match_tags_list"] = json.loads(d.get("match_tags") or "[]")
        except Exception:
            d["match_tags_list"] = []
        try:
            d["missing_skills_list"] = json.loads(d.get("missing_skills") or "[]")
        except Exception:
            d["missing_skills_list"] = []
        jobs.append(d)

    conn.close()
    return jobs


def get_scraped_jobs(search_query="", limit=100):
    """
    Returns on-demand scraped search results in their own dedicated sheet/view.
    """
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM jobs WHERE batch_source = 'SCRAPED'"
    params = []

    if search_query:
        sq = f"%{search_query.strip()}%"
        query += " AND (title LIKE ? OR company_name LIKE ? OR department LIKE ? OR location LIKE ?)"
        params.extend([sq, sq, sq, sq])

    query += " ORDER BY id DESC, match_score DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()
    jobs = []
    for r in rows:
        d = dict(r)
        try:
            d["match_tags_list"] = json.loads(d.get("match_tags") or "[]")
        except Exception:
            d["match_tags_list"] = []
        try:
            d["missing_skills_list"] = json.loads(d.get("missing_skills") or "[]")
        except Exception:
            d["missing_skills_list"] = []
        jobs.append(d)

    conn.close()
    return jobs


def clear_scraped_jobs():
    """Clears unapplied scraped jobs so user can run fresh searches."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM jobs WHERE batch_source = 'SCRAPED' AND status = 'New'")
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted


def get_apply_queue(min_score=40, limit=50):
    return get_recommended_jobs(min_score=min_score, limit=limit)



def get_tracker_counts():
    """Returns quick dashboard summary counts."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    counts = {
        "total": 0,
        "queue": 0,
        "great_matches": 0,
        "saved": 0,
        "applied": 0,
        "interviewing": 0,
        "rejected": 0,
        "offer": 0
    }

    cursor.execute("SELECT COUNT(*) FROM jobs")
    counts["total"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('New', 'Saved') AND match_score >= 65 AND match_category != 'SKIP'")
    counts["queue"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM jobs WHERE match_score >= 85 AND match_category != 'SKIP'")
    counts["great_matches"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM jobs WHERE status = 'Saved'")
    counts["saved"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM jobs WHERE status = 'Applied'")
    counts["applied"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM jobs WHERE status = 'Interviewing'")
    counts["interviewing"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM jobs WHERE status = 'Rejected'")
    counts["rejected"] = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM jobs WHERE status = 'Offer'")
    counts["offer"] = cursor.fetchone()[0]

    conn.close()
    return counts


def get_all_jobs(search_query="", status_filter="ALL", min_score=0, limit=500):
    """Fetches jobs for the main table view."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM jobs WHERE 1=1"
    params = []

    if search_query:
        sq = f"%{search_query.strip()}%"
        query += " AND (title LIKE ? OR company_name LIKE ? OR department LIKE ? OR location LIKE ?)"
        params.extend([sq, sq, sq, sq])

    if status_filter and status_filter != "ALL":
        query += " AND status = ?"
        params.append(status_filter)

    if min_score > 0:
        query += " AND match_score >= ?"
        params.append(min_score)

    query += " ORDER BY match_score DESC, date_posted DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()
    jobs = []
    for r in rows:
        d = dict(r)
        try:
            d["match_tags_list"] = json.loads(d.get("match_tags") or "[]")
        except Exception:
            d["match_tags_list"] = []
        try:
            d["missing_skills_list"] = json.loads(d.get("missing_skills") or "[]")
        except Exception:
            d["missing_skills_list"] = []
        jobs.append(d)

    conn.close()
    return jobs


def update_job_status(job_id, new_status):
    """Updates job application status ('New', 'Applied', 'Interviewing', 'Saved', 'Rejected', 'Offer')."""
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE jobs SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE job_id = ? OR id = ?", (new_status, job_id, job_id))
    conn.commit()
    conn.close()


def delete_job(job_id):
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM jobs WHERE job_id = ? OR id = ?", (job_id, job_id))
    conn.commit()
    conn.close()


def get_companies():
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM companies WHERE is_active = 1 ORDER BY name ASC")
    rows = cursor.fetchall()
    comps = [dict(r) for r in rows]
    conn.close()
    return comps


def add_custom_company(name, ats, token, category="Custom"):
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
        INSERT INTO companies (name, ats, token, category, is_active)
        VALUES (?, ?, ?, ?, 1)
        """, (name.strip(), ats.strip().lower(), token.strip(), category.strip()))
        conn.commit()
        conn.close()
        return True, "Company added successfully!"
    except sqlite3.IntegrityError:
        conn.close()
        return False, "Company already exists in directory."
    except Exception as e:
        conn.close()
        return False, str(e)


def delete_company(company_id):
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM companies WHERE id = ? OR name = ?", (company_id, company_id))
    conn.commit()
    conn.close()


init_db()
