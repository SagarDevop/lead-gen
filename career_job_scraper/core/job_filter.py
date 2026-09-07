"""
Job Filtering, Keyword Matching, and Freshness Verification Engine.
"""

import re
from datetime import datetime, timedelta


def matches_keywords(text, keyword_list):
    if not keyword_list:
        return True
    text_lower = text.lower()
    for kw in keyword_list:
        kw_clean = kw.strip().lower()
        if not kw_clean:
            continue
        if kw_clean in text_lower:
            return True
    return False


def matches_location(job_location, location_filter, remote_only=False):
    loc_lower = (job_location or "").lower()

    if remote_only:
        if "remote" not in loc_lower and "anywhere" not in loc_lower and "virtual" not in loc_lower and "flexible" not in loc_lower:
            return False

    if not location_filter or location_filter.strip().lower() in ["all", "any", "global", "worldwide"]:
        return True

    filter_terms = [t.strip().lower() for t in location_filter.split(",") if t.strip()]
    for term in filter_terms:
        if term in loc_lower:
            return True

    return False


def is_fresh(date_str, max_days=30):
    if not date_str or not max_days:
        return True
    try:
        clean_d = date_str.split(" ")[0].strip()
        job_dt = datetime.strptime(clean_d, "%Y-%m-%d")
        cutoff = datetime.now() - timedelta(days=int(max_days))
        return job_dt >= cutoff
    except Exception:
        return True


def filter_jobs(raw_jobs, keywords=None, location="", remote_only=False, max_age_days=30):
    if isinstance(keywords, str):
        kw_list = [k.strip() for k in keywords.split(",") if k.strip()]
    elif isinstance(keywords, list):
        kw_list = keywords
    else:
        kw_list = []

    filtered = []
    seen_ids = set()

    for job in raw_jobs:
        job_id = job.get("job_id")
        if job_id in seen_ids:
            continue

        title = job.get("title", "")
        dept = job.get("department", "")
        desc = job.get("description", "")
        search_blob = f"{title} {dept} {desc}"

        if kw_list and not matches_keywords(search_blob, kw_list):
            continue

        loc = job.get("location", "")
        if not matches_location(loc, location, remote_only=remote_only):
            continue

        date_p = job.get("date_posted", "")
        if max_age_days and not is_fresh(date_p, max_age_days):
            continue

        seen_ids.add(job_id)
        filtered.append(job)

    return filtered
