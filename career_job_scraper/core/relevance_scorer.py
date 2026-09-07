"""
Smart Relevance Scoring & Skill Matching Engine.
Optimized for Entry Level, Internships, Data Entry, and Fresher Developer roles in India & Global Remote.
"""

import re

ENTRY_LEVEL_KEYWORDS = [
    "intern", "internship", "entry level", "entry-level", "fresher", "trainee", 
    "junior", "data entry", "assistant", "graduate", "0-1", "0 to 1", "apprentice"
]

DATA_ENTRY_KEYWORDS = [
    "data entry", "back office", "excel", "typing", "virtual assistant", 
    "data processing", "clerk", "operations assistant", "data specialist"
]


def to_safe_str(val):
    """Safely converts string, list, dict or None into a clean trimmed string."""
    if val is None:
        return ""
    if isinstance(val, (list, tuple, set)):
        return " ".join(to_safe_str(x) for x in val if x).strip()
    if isinstance(val, dict):
        return " ".join(to_safe_str(v) for v in val.values() if v).strip()
    return str(val).strip()


def calculate_job_relevance(job_dict, profile):
    """
    Computes a personalized Match Score (0-100%) prioritizing:
    - Entry Level / Intern / Data Entry / Fresher
    - India (Onsite/Hybrid/Remote) or Foreign (Strictly Remote)
    - Rejects Senior / Experienced roles
    """
    title = to_safe_str(job_dict.get("title"))
    dept = to_safe_str(job_dict.get("department"))
    location = to_safe_str(job_dict.get("location"))
    description = to_safe_str(job_dict.get("description"))
    full_blob = f"{title} {dept} {location} {description}".lower()

    # -------------------------------------------------------------
    # 0. STRICT LOCATION ELIGIBILITY: INDIA ONLY + FOREIGN REMOTE ONLY
    # -------------------------------------------------------------
    loc_lower = location.lower()
    is_india = any(c in loc_lower for c in [
        "india", "delhi", "ncr", "noida", "gurgaon", "gurugram", "bangalore", "bengaluru",
        "pune", "mumbai", "hyderabad", "chennai", "kolkata", "ahmedabad", "jaipur", "remote - in"
    ])
    is_remote = any(r in loc_lower for r in ["remote", "anywhere", "worldwide", "virtual", "flexible", "work from home", "wfh"])

    if not is_india and not is_remote:
        return 10, ["Foreign Onsite (Not Remote) ❌"], [], "SKIP"

    # -------------------------------------------------------------
    # 1. EXCLUDE / NEGATIVE FILTER (Senior, 3+ yrs, Manager, Lead)
    # -------------------------------------------------------------
    exclude_kws = ["senior", "lead", "staff", "principal", "architect", "3+ year", "4+ year", "5+ year", "6+ year", "manager", "director"]
    for exc in exclude_kws:
        pattern = r'\b' + re.escape(exc) + r'\b'
        if re.search(pattern, title.lower()):
            return 15, [f"Excluded: '{exc.title()}' in title ❌"], [], "SKIP"
        if re.search(pattern, full_blob):
            return 25, [f"Requires 3+ Yrs Exp ❌"], [], "SKIP"

    match_tags = []
    missing_skills = []
    score = 40  # Base qualifying score

    # -------------------------------------------------------------
    # 2. ENTRY LEVEL & INTERN BOOST (+35 pts)
    # -------------------------------------------------------------
    is_entry_or_intern = False
    for kw in ENTRY_LEVEL_KEYWORDS:
        if kw in full_blob:
            is_entry_or_intern = True
            if "intern" in kw:
                match_tags.append("Internship ✓")
            elif "data entry" in kw:
                match_tags.append("Data Entry ✓")
            elif "fresher" in kw or "entry" in kw:
                match_tags.append("Entry Level / Fresher ✓")
            elif "junior" in kw or "trainee" in kw:
                match_tags.append("Junior / Trainee ✓")
            break

    if is_entry_or_intern:
        score += 35
    elif any(d in title.lower() for d in ["developer", "engineer", "assistant", "specialist", "analyst"]):
        score += 20
        match_tags.append("Entry Candidate ✓")

    # Check Data Entry Specific
    for de_kw in DATA_ENTRY_KEYWORDS:
        if de_kw in full_blob:
            score += 15
            if "Data Entry ✓" not in match_tags:
                match_tags.append("Data Entry / Office ✓")
            break

    # -------------------------------------------------------------
    # 3. TECH / ROLE SKILLS (+20 pts)
    # -------------------------------------------------------------
    for tech in ["react", "node", "javascript", "python", "excel", "html", "css", "mongodb", "sql", "data entry", "office"]:
        if tech in full_blob:
            if len(match_tags) < 4:
                match_tags.append(f"{tech.title()} ✓")
            score += 8
            if score >= 90:
                break

    # -------------------------------------------------------------
    # 4. LOCATION BONUS (+15 pts)
    # -------------------------------------------------------------
    if "delhi" in loc_lower or "noida" in loc_lower or "gurgaon" in loc_lower:
        score += 15
        match_tags.append("Delhi/NCR ✓")
    elif is_india:
        score += 12
        match_tags.append("India ✓")
    elif is_remote:
        score += 15
        match_tags.append("Remote (Worldwide) ✓")

    final_score = max(30, min(98, score))

    if final_score >= 80:
        category = "GREAT"
    elif final_score >= 60:
        category = "GOOD"
    else:
        category = "AVERAGE"

    return final_score, match_tags, missing_skills, category
