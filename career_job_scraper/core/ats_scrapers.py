"""
High-Speed ATS Scraper Engine.
Extracts live, genuine jobs directly from public endpoints for:
- Greenhouse
- Lever
- Ashby
- Workable
- SmartRecruiters
"""

import re
import time
import requests
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}


def clean_html(raw_html):
    """Strips HTML tags for clean description text."""
    if not raw_html:
        return ""
    clean = re.sub(r'<[^>]+>', ' ', raw_html)
    return re.sub(r'\s+', ' ', clean).strip()


def parse_date(date_str):
    """Converts ISO date strings into YYYY-MM-DD format."""
    if not date_str:
        return datetime.now().strftime("%Y-%m-%d")
    try:
        if isinstance(date_str, (int, float)):
            return datetime.fromtimestamp(date_str / 1000.0).strftime("%Y-%m-%d")
        clean_str = date_str.split("T")[0]
        return clean_str
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


# -------------------------------------------------------------
# 1. GREENHOUSE SCRAPER
# -------------------------------------------------------------
def fetch_greenhouse_jobs(company_name, token, timeout=12):
    """Fetches all open postings from Greenhouse Board API."""
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    jobs = []
    try:
        res = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        if res.status_code == 200:
            data = res.json()
            raw_jobs = data.get("jobs", [])
            for r in raw_jobs:
                job_id = f"gh_{token}_{r.get('id')}"
                title = r.get("title", "").strip()
                loc_obj = r.get("location", {})
                location = loc_obj.get("name", "Remote / Not Specified").strip() if isinstance(loc_obj, dict) else str(loc_obj)
                apply_url = r.get("absolute_url", f"https://boards.greenhouse.io/{token}/jobs/{r.get('id')}")
                updated_at = parse_date(r.get("updated_at"))
                
                dept_list = r.get("departments", [])
                dept = dept_list[0].get("name", "") if dept_list and isinstance(dept_list[0], dict) else ""
                content_html = r.get("content", "")
                description = clean_html(content_html)[:400]

                jobs.append({
                    "job_id": job_id,
                    "company_name": company_name,
                    "ats_source": "Greenhouse",
                    "title": title,
                    "department": dept,
                    "location": location,
                    "apply_url": apply_url,
                    "date_posted": updated_at,
                    "description": description,
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
    except Exception:
        pass
    return jobs


# -------------------------------------------------------------
# 2. LEVER SCRAPER
# -------------------------------------------------------------
def fetch_lever_jobs(company_name, token, timeout=12):
    """Fetches all open postings from Lever REST API."""
    url = f"https://api.lever.co/v0/postings/{token}?mode=json"
    jobs = []
    try:
        res = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        if res.status_code == 200:
            raw_jobs = res.json()
            if isinstance(raw_jobs, list):
                for r in raw_jobs:
                    job_id = f"lev_{token}_{r.get('id')}"
                    title = r.get("text", "").strip()
                    categories = r.get("categories", {})
                    location = categories.get("location", "Remote / Flexible") if isinstance(categories, dict) else "Flexible"
                    dept = categories.get("department", "") if isinstance(categories, dict) else ""
                    work_type = categories.get("commitment", "Full-time") if isinstance(categories, dict) else ""
                    apply_url = r.get("hostedUrl", f"https://jobs.lever.co/{token}/{r.get('id')}")
                    created_at = parse_date(r.get("createdAt"))
                    description = clean_html(r.get("descriptionPlain", ""))[:400]

                    jobs.append({
                        "job_id": job_id,
                        "company_name": company_name,
                        "ats_source": "Lever",
                        "title": title,
                        "department": dept,
                        "location": location,
                        "work_type": work_type,
                        "apply_url": apply_url,
                        "date_posted": created_at,
                        "description": description,
                        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    })
    except Exception:
        pass
    return jobs


# -------------------------------------------------------------
# 3. ASHBY SCRAPER
# -------------------------------------------------------------
def fetch_ashby_jobs(company_name, token, timeout=12):
    """Fetches open postings from Ashby Job Board API."""
    url = f"https://api.ashbyhq.com/posting-api/job-board/{token}"
    jobs = []
    try:
        res = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        if res.status_code == 200:
            data = res.json()
            raw_jobs = data.get("jobs", [])
            for r in raw_jobs:
                job_id = f"ash_{token}_{r.get('id')}"
                title = r.get("title", "").strip()
                location = r.get("location", "Remote / Flexible")
                dept = r.get("department", "")
                apply_url = r.get("jobUrl", f"https://jobs.ashbyhq.com/{token}/{r.get('id')}")
                published_at = parse_date(r.get("publishedAt"))
                
                is_remote = r.get("isRemote", False)
                if is_remote and "remote" not in location.lower():
                    location = f"Remote ({location})"

                description = clean_html(r.get("descriptionHtml", ""))[:400]

                jobs.append({
                    "job_id": job_id,
                    "company_name": company_name,
                    "ats_source": "Ashby",
                    "title": title,
                    "department": dept,
                    "location": location,
                    "apply_url": apply_url,
                    "date_posted": published_at,
                    "description": description,
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
    except Exception:
        pass
    return jobs


# -------------------------------------------------------------
# 4. WORKABLE SCRAPER
# -------------------------------------------------------------
def fetch_workable_jobs(company_name, token, timeout=12):
    """Fetches open postings from Workable API."""
    url = f"https://apply.workable.com/api/v3/accounts/{token}/jobs"
    jobs = []
    try:
        payload = {"query": "", "location": [], "department": [], "worktype": [], "remote": []}
        res = requests.post(url, json=payload, headers=DEFAULT_HEADERS, timeout=timeout)
        if res.status_code == 200:
            data = res.json()
            raw_jobs = data.get("results", [])
            for r in raw_jobs:
                shortcode = r.get("shortcode") or r.get("id")
                job_id = f"wk_{token}_{shortcode}"
                title = r.get("title", "").strip()
                dept = r.get("department", "")
                
                loc_parts = []
                if r.get("city"):
                    loc_parts.append(r.get("city"))
                if r.get("country"):
                    loc_parts.append(r.get("country"))
                location = ", ".join(loc_parts) if loc_parts else "Flexible"
                if r.get("telecommuting"):
                    location = f"Remote - {location}"

                apply_url = f"https://apply.workable.com/{token}/j/{shortcode}/"
                published_at = parse_date(r.get("published_on") or r.get("published"))

                jobs.append({
                    "job_id": job_id,
                    "company_name": company_name,
                    "ats_source": "Workable",
                    "title": title,
                    "department": dept,
                    "location": location,
                    "apply_url": apply_url,
                    "date_posted": published_at,
                    "description": "",
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
    except Exception:
        pass
    return jobs


# -------------------------------------------------------------
# 5. SMARTRECRUITERS SCRAPER
# -------------------------------------------------------------
def fetch_smartrecruiters_jobs(company_name, token, timeout=12):
    """Fetches open postings from SmartRecruiters API."""
    url = f"https://api.smartrecruiters.com/v1/companies/{token}/postings?limit=100"
    jobs = []
    try:
        res = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        if res.status_code == 200:
            data = res.json()
            raw_jobs = data.get("content", [])
            for r in raw_jobs:
                job_id = f"sr_{token}_{r.get('id')}"
                title = r.get("name", "").strip()
                loc_obj = r.get("location", {})
                city = loc_obj.get("city", "")
                country = loc_obj.get("country", "")
                location = f"{city}, {country}".strip(", ") or "Flexible"
                if loc_obj.get("remote"):
                    location = f"Remote - {location}"

                dept = r.get("department", {}).get("label", "") if isinstance(r.get("department"), dict) else ""
                apply_url = f"https://jobs.smartrecruiters.com/{token}/{r.get('id')}"
                released_at = parse_date(r.get("releasedDate"))

                jobs.append({
                    "job_id": job_id,
                    "company_name": company_name,
                    "ats_source": "SmartRecruiters",
                    "title": title,
                    "department": dept,
                    "location": location,
                    "apply_url": apply_url,
                    "date_posted": released_at,
                    "description": "",
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
    except Exception:
        pass
    return jobs


# -------------------------------------------------------------
# DISPATCHER & MULTI-THREADED RUNNER
# -------------------------------------------------------------
def fetch_company_jobs(company_info):
    """Dispatches request to appropriate ATS scraper based on company config."""
    name = company_info.get("name", "Unknown")
    ats = company_info.get("ats", "").lower()
    token = company_info.get("token", "")

    if ats == "greenhouse":
        return fetch_greenhouse_jobs(name, token)
    elif ats == "lever":
        return fetch_lever_jobs(name, token)
    elif ats == "ashby":
        return fetch_ashby_jobs(name, token)
    elif ats == "workable":
        return fetch_workable_jobs(name, token)
    elif ats == "smartrecruiters":
        return fetch_smartrecruiters_jobs(name, token)
    else:
        return []


def scrape_all_companies(companies_list, max_workers=15, log_callback=None):
    all_jobs = []
    total_companies = len(companies_list)
    completed = 0

    if log_callback:
        log_callback(f"⚡ [DISPATCH] Launching {max_workers} concurrent threads across {total_companies} company career portals...")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_company = {executor.submit(fetch_company_jobs, comp): comp for comp in companies_list}
        for future in as_completed(future_to_company):
            comp = future_to_company[future]
            completed += 1
            try:
                jobs = future.result()
                all_jobs.extend(jobs)
                if log_callback and jobs:
                    log_callback(f"  [{completed}/{total_companies}] ✓ {comp['name']} ({comp['ats'].upper()}): Found {len(jobs)} active jobs.")
                elif log_callback:
                    log_callback(f"  [{completed}/{total_companies}] – {comp['name']}: 0 active openings.")
            except Exception as e:
                if log_callback:
                    log_callback(f"  [{completed}/{total_companies}] ✗ {comp['name']}: Error ({e})")

    return all_jobs
