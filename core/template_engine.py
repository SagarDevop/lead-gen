"""Template rendering, dynamic placeholder safety, and optional Spintax evaluation."""

import random
import re
from typing import Any, Dict, List, Optional, Tuple

SUPPORTED_PLACEHOLDERS = [
    ("{{name}}", "Contact Name"),
    ("{{business_name}}", "Business Name"),
    ("{{city}}", "City / Location"),
    ("{{category}}", "Business Category"),
    ("{{brand_name}}", "Client Brand Name"),
]

_DOUBLE_BRACE_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_SPINTAX_RE = re.compile(r"\{([^{}]+)\}")


def spin_text(text: str) -> str:
    """Evaluates Spintax syntax {opt1|opt2|opt3} while ignoring {{double}} tags."""
    if not text:
        return ""
    # Only evaluate single-brace blocks containing a pipe '|'
    pattern = re.compile(r"(?<!\{)\{([^{}]*\|[^{}]*)\}(?!\})")
    result = text
    while True:
        match = pattern.search(result)
        if not match:
            break
        choices = match.group(1).split("|")
        result = result[: match.start()] + random.choice(choices) + result[match.end() :]
    return result


def extract_city(address: str, fallback: str = "") -> str:
    """Best-effort city extraction from a Google Maps address string."""
    if address:
        parts = [p.strip() for p in str(address).split(",") if p.strip()]
        if len(parts) >= 2:
            # Usually second-to-last or city segment before state/pincode
            for part in reversed(parts):
                cleaned = re.sub(r"\b\d{5,6}\b", "", part).strip()
                if cleaned and len(cleaned) > 2 and cleaned.lower() not in ("india",):
                    return cleaned
        if parts:
            return parts[0]
    return fallback.strip()


def build_placeholder_context(
    contact: Optional[Dict[str, Any]] = None,
    client: Optional[Dict[str, Any]] = None,
    fallback_location: str = "",
) -> Dict[str, str]:
    """Builds safe, non-empty values for all supported placeholders."""
    contact = contact or {}
    client = client or {}

    raw_name = str(contact.get("name") or "").strip()
    raw_biz = str(contact.get("business_name") or raw_name or "").strip()
    raw_city = str(contact.get("city") or "").strip()
    if not raw_city:
        raw_city = extract_city(str(contact.get("address") or ""), fallback=fallback_location)
    raw_category = str(contact.get("category") or contact.get("audience_name") or "").strip()
    raw_brand = str(client.get("brand_name") or client.get("client_name") or "").strip()

    return {
        "name": raw_name or "Sir/Madam",
        "business_name": raw_biz or "your business",
        "city": raw_city or "your area",
        "category": raw_category or "your industry",
        "brand_name": raw_brand or "our team",
    }


def render_template(
    template_body: str,
    contact: Optional[Dict[str, Any]] = None,
    client: Optional[Dict[str, Any]] = None,
    fallback_location: str = "",
    apply_spintax: bool = False,
) -> str:
    """Renders {{placeholders}} with safe fallbacks. Never leaves known tags unresolved."""
    if not template_body:
        return ""

    ctx = build_placeholder_context(contact, client, fallback_location=fallback_location)

    def _replace(match: re.Match) -> str:
        key = match.group(1).strip().lower()
        if key in ctx:
            return ctx[key]
        # Unknown placeholder: replace with empty string instead of sending raw {{foo}}
        return ""

    rendered = _DOUBLE_BRACE_RE.sub(_replace, template_body)

    # Also support legacy single-brace placeholders if user typed them
    legacy_map = {
        "{name}": ctx["name"],
        "{business_name}": ctx["business_name"],
        "{city}": ctx["city"],
        "{location}": ctx["city"],
        "{category}": ctx["category"],
        "{brand_name}": ctx["brand_name"],
        "{sender_name}": ctx["brand_name"],
    }
    for k, v in legacy_map.items():
        if k in rendered:
            rendered = rendered.replace(k, v)

    if apply_spintax:
        rendered = spin_text(rendered)

    # Clean up extra spaces left by empty unknown tags while preserving newlines
    lines = [re.sub(r" {2,}", " ", line).rstrip() for line in rendered.splitlines()]
    return "\n".join(lines).strip()


def find_unresolved_placeholders(text: str) -> List[str]:
    """Returns any remaining {{...}} or known {...} tokens."""
    if not text:
        return []
    found = [m.group(0) for m in _DOUBLE_BRACE_RE.finditer(text)]
    for legacy in ("{name}", "{business_name}", "{city}", "{location}", "{category}", "{brand_name}", "{sender_name}"):
        if legacy in text:
            found.append(legacy)
    return found


def validate_rendered_message(text: str) -> Tuple[bool, str]:
    """Ensures a message is non-empty and contains zero unresolved placeholders."""
    if not text or not text.strip():
        return False, "Message cannot be empty."
    unresolved = find_unresolved_placeholders(text)
    if unresolved:
        return False, f"Unresolved placeholders found: {', '.join(unresolved)}"
    return True, "OK"
