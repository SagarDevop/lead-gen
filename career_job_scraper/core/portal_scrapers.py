"""
Multi-Source Job Scraper for Public Tech Feeds & Portals.
Fetches developer jobs from RemoteOK, Himalayas, WeWorkRemotely, and public listings without bans.
"""

import requests
from datetime import datetime

try:
    from core.ats_scrapers import DEFAULT_HEADERS, parse_date, clean_html
except ImportError:
    from ats_scrapers import DEFAULT_HEADERS, parse_date, clean_html



def fetch_remoteok_jobs(limit=40):
    """Fetches high-quality developer jobs from RemoteOK public JSON endpoint."""
    url = "https://remoteok.com/api"
    jobs = []
    try:
        res = requests.get(url, headers={**DEFAULT_HEADERS, "User-Agent": "JobHunterBot/1.0"}, timeout=10)
        if res.status_code == 200:
            data = res.json()
            # First element is legal disclaimer dict
            items = data[1:] if isinstance(data, list) and len(data) > 1 else []
            for r in items[:limit]:
                title = r.get("position", "").strip()
                company = r.get("company", "Tech Company").strip()
                location = r.get("location", "Remote (Worldwide)") or "Remote"
                apply_url = r.get("url", f"https://remoteok.com/remote-jobs/{r.get('id')}")
                tags = ", ".join(r.get("tags", []))
                description = clean_html(r.get("description", ""))[:350]
                date_posted = parse_date(r.get("date"))

                jobs.append({
                    "job_id": f"rok_{r.get('id', hash(title+company))}",
                    "company_name": company,
                    "ats_source": "RemoteOK",
                    "title": title,
                    "department": tags,
                    "location": f"Remote ({location})",
                    "work_type": "Full-Time / Remote",
                    "apply_url": apply_url,
                    "date_posted": date_posted,
                    "description": description,
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
    except Exception:
        pass
    return jobs


def fetch_himalayas_jobs(limit=40):
    """Fetches developer jobs from Himalayas public API."""
    url = "https://himalayas.app/jobs/api?limit=40"
    jobs = []
    try:
        res = requests.get(url, headers=DEFAULT_HEADERS, timeout=10)
        if res.status_code == 200:
            data = res.json()
            raw_jobs = data.get("jobs", [])
            for r in raw_jobs[:limit]:
                title = r.get("title", "").strip()
                company = r.get("companyName", "Tech Startup").strip()
                location = ", ".join(r.get("locationRestrictions", ["Remote"])) or "Remote"
                apply_url = r.get("applicationLink") or r.get("himalayasUrl", "")
                date_posted = parse_date(r.get("pubDate"))
                categories = ", ".join(r.get("categories", []))
                description = clean_html(r.get("description", ""))[:350]

                jobs.append({
                    "job_id": f"him_{r.get('id', hash(title+company))}",
                    "company_name": company,
                    "ats_source": "Himalayas",
                    "title": title,
                    "department": categories,
                    "location": f"Remote ({location})",
                    "work_type": "Full-Time",
                    "apply_url": apply_url,
                    "date_posted": date_posted,
                    "description": description,
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
    except Exception:
        pass
    return jobs


def fetch_all_portal_jobs(log_callback=None):
    """Fetches all public portal jobs concurrently."""
    all_jobs = []
    if log_callback:
        log_callback("🌐 [PORTALS] Fetching public developer job feeds (RemoteOK, Himalayas)...")

    rok = fetch_remoteok_jobs(limit=50)
    him = fetch_himalayas_jobs(limit=50)

    all_jobs.extend(rok)
    all_jobs.extend(him)

    if log_callback:
        log_callback(f"  ✓ Fetched {len(rok)} jobs from RemoteOK & {len(him)} jobs from Himalayas.")

    return all_jobs
