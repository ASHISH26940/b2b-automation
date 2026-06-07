import time
import requests
from src.config import Config

SEARCH_URL = "https://api.prospeo.io/search-person"
ENRICH_URL = "https://api.prospeo.io/enrich-person"
TIMEOUT = 30

SENIORITY_FILTERS = [
    "C-Suite",
    "Vice President",
    "Founder/Owner",
    "Director",
]


def search_people(domain: str, max_pages: int = 2) -> list[dict]:
    if not Config.PROSPEO_API_KEY:
        raise RuntimeError("PROSPEO_API_KEY not set in .env")

    headers = {
        "X-KEY": Config.PROSPEO_API_KEY,
        "Content-Type": "application/json",
    }
    results = []

    for page in range(1, max_pages + 1):
        payload = {
            "page": page,
            "filters": {
                "company": {
                    "websites": {"include": [domain]},
                },
                "person_seniority": {"include": SENIORITY_FILTERS},
            },
        }

        for attempt in range(3):
            resp = requests.post(SEARCH_URL, headers=headers, json=payload, timeout=TIMEOUT)
            if resp.status_code == 429:
                wait = int(resp.headers.get("Retry-After", 5))
                print(f"  [Prospeo] rate limited, retrying in {wait}s...")
                time.sleep(wait)
                continue
            break

        if resp.status_code == 401:
            raise RuntimeError("Prospeo auth failed — check PROSPEO_API_KEY")
        if resp.status_code != 200:
            print(f"  [Prospeo] error {resp.status_code} for {domain}: {resp.text}")
            break

        data = resp.json()
        if data.get("error"):
            code = data.get("error_code", "")
            if code == "NO_RESULTS":
                print(f"  [Prospeo] no results for {domain}")
                break
            print(f"  [Prospeo] API error for {domain}: {code}")
            break

        page_results = data.get("results", [])
        for r in page_results:
            person = r.get("person", {})
            results.append({
                "person_id": person.get("person_id", ""),
                "full_name": person.get("full_name", ""),
                "title": person.get("current_job_title", person.get("title", "")),
                "linkedin_url": person.get("linkedin_url", ""),
            })

        pagination = data.get("pagination", {})
        total_pages = pagination.get("total_page", 0)
        if page >= total_pages:
            break

    print(f"  [Prospeo] found {len(results)} decision makers at {domain}")
    return results


def enrich_email(linkedin_url: str) -> dict | None:
    headers = {
        "X-KEY": Config.PROSPEO_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "data": {"linkedin_url": linkedin_url},
        "only_verified_email": True,
    }

    for attempt in range(3):
        resp = requests.post(ENRICH_URL, headers=headers, json=payload, timeout=TIMEOUT)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", 5))
            print(f"  [Prospeo enrich] rate limited, retrying in {wait}s...")
            time.sleep(wait)
            continue
        break

    if resp.status_code != 200:
        print(f"  [Prospeo enrich] error {resp.status_code}: {resp.text}")
        return None

    data = resp.json()
    if data.get("error"):
        code = data.get("error_code", "")
        if code == "NO_MATCH":
            return None
        print(f"  [Prospeo enrich] error: {code}")
        return None

    person = data.get("person", {})
    email_info = person.get("email", {})
    email = email_info.get("email", "")
    status = email_info.get("status", "")

    if email and status == "VERIFIED":
        print(f"  [Prospeo enrich] got verified email")
        company = data.get("company") or {}
        return {
            "email": email,
            "enriched_title": person.get("current_job_title", "") or "",
            "company_industry": company.get("industry", "") or "",
        }

    return None
