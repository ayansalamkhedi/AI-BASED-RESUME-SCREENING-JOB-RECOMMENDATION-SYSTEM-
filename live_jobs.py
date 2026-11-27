"""Jooble India REST API integration for live job listings."""
import os
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
JOOBLE_API_KEY = os.getenv("JOOBLE_API_KEY", "").strip()
JOOBLE_ENDPOINT = "https://in.jooble.org/api/{}"


def _parse_updated(value):
    if not value:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return datetime.min.replace(tzinfo=timezone.utc)


def _experience_keyword(experience):
    if experience == "Fresher":
        return "fresher entry level"
    if experience == "5+":
        return "5+ years experience"
    return f"{experience} years experience"


def search_live_jobs(role_titles, location, experience, limit=20):
    """Fetch real listings from Jooble India. Returns (jobs, status_message)."""
    if not JOOBLE_API_KEY:
        return [], "Live jobs are not configured yet. Add JOOBLE_API_KEY to your local .env file."
    if not role_titles or not location:
        return [], "Choose a job role and location to search live vacancies."

    # One API request per resume search keeps usage within Jooble's daily quota.
    keywords = ", ".join(role_titles[:4]) + " " + _experience_keyword(experience)
    url = JOOBLE_ENDPOINT.format(JOOBLE_API_KEY)
    payload = {
        "keywords": keywords,
        "location": location,
        "page": "1",
        "ResultOnPage": str(max(1, min(int(limit), 50))),
        "companysearch": "false",
    }
    try:
        response = requests.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=20,
        )
        if response.status_code == 403:
            return [], "Jooble rejected the API key. Check that it is valid for India (in.jooble.org)."
        if response.status_code == 429:
            return [], "Jooble daily API request limit reached. Try again after the quota resets."
        response.raise_for_status()
        data = response.json()
        raw_jobs = data.get("jobs", []) if isinstance(data, dict) else []
        jobs = []
        for item in raw_jobs:
            link = (item.get("link") or "").strip()
            # Only accept secure external job links.
            parsed = urlparse(link)
            if parsed.scheme != "https" or not parsed.netloc:
                continue
            updated = item.get("updated", "")
            jobs.append({
                "id": str(item.get("id", "")),
                "title": item.get("title") or "Job opportunity",
                "company": item.get("company") or "Company not specified",
                "location": item.get("location") or location,
                "snippet": item.get("snippet") or "",
                "salary": item.get("salary") or "Not disclosed",
                "type": item.get("type") or "Not specified",
                "source": item.get("source") or "Jooble",
                "link": link,
                "updated": updated,
                "match_score": None,
            })
        # Jooble's updated field is the last update timestamp; newest updates appear first.
        jobs.sort(key=lambda job: _parse_updated(job["updated"]), reverse=True)
        total = data.get("totalCount", len(jobs)) if isinstance(data, dict) else len(jobs)
        if not jobs:
            return [], f"Jooble returned no matching live vacancies for {location}. Try another city or role."
        return jobs, f"Showing {len(jobs)} live listings (of {total} matches), sorted by latest update."
    except requests.Timeout:
        return [], "Jooble took too long to respond. Please try again."
    except requests.RequestException:
        return [], "Could not connect to Jooble right now. Your resume analysis and portal searches are still available."
    except (ValueError, TypeError):
        return [], "Jooble returned an unexpected response. Please try again later."
