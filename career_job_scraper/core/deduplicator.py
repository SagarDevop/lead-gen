"""
Bulletproof Job Deduplication & Canonical Normalizer.
Prevents duplicate listings across multiple ATS and job boards.
"""

import re
import hashlib


def normalize_string(s):
    """Lowercases, removes special characters, and strips excess spaces."""
    if not s:
        return ""
    clean = re.sub(r'[^a-zA-Z0-9\s]', '', s.lower())
    return " ".join(clean.split())


def generate_job_fingerprint(company, title, location=""):
    """
    Generates a unique canonical hash from normalized (company, title).
    """
    c_norm = normalize_string(company)
    t_norm = normalize_string(title)
    # Remove common filler words in titles for cleaner matching
    t_norm = re.sub(r'\b(fresher|intern|junior|sr|senior|developer|engineer)\b', '', t_norm)
    t_norm = " ".join(t_norm.split())

    raw_key = f"{c_norm}|{t_norm}"
    return hashlib.md5(raw_key.encode('utf-8')).hexdigest()[:16]


def deduplicate_job_list(jobs_list):
    """
    Filters out duplicates from a list of job dicts.
    """
    seen_fingerprints = set()
    unique_jobs = []

    for job in jobs_list:
        comp = job.get("company_name", "")
        title = job.get("title", "")
        loc = job.get("location", "")
        fp = generate_job_fingerprint(comp, title, loc)

        if fp not in seen_fingerprints:
            seen_fingerprints.add(fp)
            unique_jobs.append(job)

    return unique_jobs
