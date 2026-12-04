"""Client-scoped Google Maps scraping service reusing lead_scraper.py."""

from typing import Any, Callable, Dict, List, Optional
import lead_scraper
from core.database import Database
from core.template_engine import extract_city


def scrape_for_client(
    db: Database,
    client_id: int,
    keyword: str,
    location: str,
    audience_id: Optional[int] = None,
    max_leads: int = 15,
    filter_mode: str = "ALL",
    min_rating: float = 0.0,
    min_reviews: int = 0,
    headless: bool = True,
    log_callback: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """Runs the existing Google Maps scraper and stores results into the client's isolated contacts."""
    raw_leads = lead_scraper.scrape_google_maps_leads(
        category_input=keyword,
        location_input=location,
        max_leads=max_leads,
        filter_mode=filter_mode,
        min_rating=min_rating,
        min_reviews=min_reviews,
        headless=headless,
        log_callback=log_callback,
    )

    formatted_contacts: List[Dict[str, Any]] = []
    for lead in raw_leads:
        phone = lead_scraper.clean_phone_number(lead.get("phone", ""))
        if not phone:
            continue
        address = str(lead.get("address") or location).strip()
        city = extract_city(address, fallback=location)
        name = str(lead.get("name") or "").strip()
        formatted_contacts.append(
            {
                "audience_id": audience_id,
                "name": name,
                "business_name": name,
                "category": str(lead.get("category") or keyword).strip(),
                "city": city,
                "address": address,
                "phone": phone,
                "email": "" if str(lead.get("email", "")).lower() in ("none", "n/a", "") else str(lead.get("email", "")).strip(),
                "website": "" if str(lead.get("website", "")).lower() in ("none", "n/a", "") else str(lead.get("website", "")).strip(),
                "rating": str(lead.get("rating", "N/A")),
                "reviews": str(lead.get("reviews", "0")),
                "lead_tag": str(lead.get("tag", "")),
                "source": "Google Maps",
            }
        )

    added_count = db.add_contacts_bulk(client_id, formatted_contacts)
    return {
        "scraped": len(raw_leads),
        "qualified": len(formatted_contacts),
        "added": added_count,
        "duplicates": max(0, len(formatted_contacts) - added_count),
    }
