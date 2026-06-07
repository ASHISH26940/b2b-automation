import time
import requests
from src.config import Config

BASE_URL = "https://api.ocean.io/v3/search/companies"
TIMEOUT = 30


def search_lookalike(seed_domain: str, size: int = 10) -> list[dict]:
    if not Config.OCEAN_API_TOKEN:
        raise RuntimeError("OCEAN_API_TOKEN not set in .env")

    headers = {
        "X-Api-Token": Config.OCEAN_API_TOKEN,
        "Content-Type": "application/json",
    }
    payload = {
        "size": size,
        "companiesFilters": {
            "lookalikeDomains": [seed_domain],
            "excludeDomains": [seed_domain],
        },
    }

    for attempt in range(3):
        resp = requests.post(BASE_URL, headers=headers, json=payload, timeout=TIMEOUT)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", 5))
            print(f"  [Ocean] rate limited, retrying in {wait}s...")
            time.sleep(wait)
            continue
        if resp.status_code == 401:
            raise RuntimeError("Ocean.io auth failed — check OCEAN_API_TOKEN")
        if resp.status_code != 200:
            raise RuntimeError(f"Ocean.io error {resp.status_code}: {resp.text}")

        data = resp.json()
        companies = data.get("companies", [])
        if not companies:
            print(f"  [Ocean] no lookalike companies found for {seed_domain}")
            return []

        results = []
        for c in companies:
            company = c.get("company", {}) or {}
            domain = company.get("domain", "") or ""
            name = company.get("name", "") or ""
            if domain:
                results.append({"domain": domain, "name": name})
        print(f"  [Ocean] found {len(results)} similar companies")
        return results

    raise RuntimeError("Ocean.io rate limit exceeded after retries")
