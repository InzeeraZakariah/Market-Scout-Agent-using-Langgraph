import os
import json
import hashlib
from typing import Any, Dict, List

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()

ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID")
ADZUNA_API_KEY = os.getenv("ADZUNA_API_KEY")
ADZUNA_BASE_URL = "https://api.adzuna.com/v1/api"

#   Convert an Adzuna job record into a standard format.
def normalize_job(job: Dict[str, Any]) -> Dict[str, Any]:
    # Normalizing location data of the job 
    location_data = job.get("location") or {}
    location = location_data.get("display_name", "")
    if not location and isinstance(location_data.get("area"), list):
        location = ", ".join(location_data["area"])

    # Getting the company data
    company_data = job.get("company") or {}

    return {
        "job_id": str(job.get("id", "")),
        "title": job.get("title", ""),
        "company": company_data.get("display_name", ""),
        "location": location,
        "description": job.get("description", ""),
        "salary_min": job.get("salary_min"),
        "salary_max": job.get("salary_max"),
        "currency": None,
        "job_url": job.get("redirect_url", ""),
        "posted_date": job.get("created", ""),
        "contract_type": job.get("contract_type", ""),
        "category": (job.get("category") or {}).get("label", ""),
        "source": "Adzuna"
    }


def create_job_fingerprint(job: Dict[str, Any]) -> str:
    """
    Create a fingerprint to identify duplicate job postings.
    """
    unique_text = "|".join([
        str(job.get("job_id", "")),
        str(job.get("title", "")).lower().strip(),
        str(job.get("company", "")).lower().strip(),
        str(job.get("location", "")).lower().strip(),
        str(job.get("job_url", "")).lower().strip()
    ])

    return hashlib.sha256(unique_text.encode("utf-8")).hexdigest()


def remove_duplicate_jobs(jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    unique_jobs = []
    seen = set()

    for job in jobs:
        fingerprint = create_job_fingerprint(job)

        if fingerprint not in seen:
            seen.add(fingerprint)
            unique_jobs.append(job)

    return unique_jobs


def fetch_adzuna_jobs(query: str,location: str,country_code: str = "in",page: int = 1,results_per_page: int = 50) -> List[Dict[str, Any]]:
    """
    Fetch one page of job postings from Adzuna.
    """
    if not ADZUNA_APP_ID or not ADZUNA_API_KEY:
        raise RuntimeError("ADZUNA_APP_ID and ADZUNA_APP_KEY must be set in .env")

    url = (f"{ADZUNA_BASE_URL}/jobs/" f"{country_code}/search/{page}")

    params = {
        "app_id": ADZUNA_APP_ID,
        "app_key": ADZUNA_API_KEY,
        "what": query,
        "where": location,
        "results_per_page": results_per_page,
        "content-type": "application/json"
    }

    try:
        response = requests.get(url,params=params,timeout=30)
        response.raise_for_status()
        data = response.json()

        raw_jobs = data.get("results", [])

        return [normalize_job(job) for job in raw_jobs]

    except requests.RequestException as error:
        raise RuntimeError(f"Adzuna API request failed: {error}")

    except ValueError as error:
        raise RuntimeError("Adzuna returned an invalid JSON response.") 


@tool
def search_jobs_tool(query: str, location: str,country_code: str = "in",page: int = 1,results_per_page: int = 50) -> str:
    """
    Search real job postings using the Adzuna API.

    Args:
        query: Job title or skill to search.
        location: City, state, or region.
        country_code: Adzuna country code. Defaults to India.
        page: Search results page number.
        results_per_page: Number of postings to retrieve.

    Returns:
        JSON string containing normalized job postings.
    """

    jobs = fetch_adzuna_jobs(
        query=query,
        location=location,
        country_code=country_code,
        page=page,
        results_per_page=results_per_page
    )

    return json.dumps(jobs, ensure_ascii=False)


def collect_jobs(search_plan: Dict[str, Any],page: int = 1,results_per_page: int = 50) -> Dict[str, Any]:
    """
    Collect postings for every title variant in the search plan.
    This function performs one collection pass.
    The LangGraph workflow will control retries.
    """

    all_jobs = []

    title_variants = search_plan.get("title_variants", [])
    location = search_plan.get("location", "")

    for title in title_variants:

        jobs = fetch_adzuna_jobs(
            query=title,
            location=location,
            page=page,
            results_per_page=results_per_page
        )

        all_jobs.extend(jobs)

    unique_jobs = remove_duplicate_jobs(all_jobs)

    return {
        "job_postings": unique_jobs,
        "total_retrieved": len(all_jobs),
        "unique_postings": len(unique_jobs),
        "duplicates_removed": len(all_jobs) - len(unique_jobs)
    }
