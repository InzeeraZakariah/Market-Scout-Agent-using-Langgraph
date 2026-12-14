import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import pandas as pd

SKILL_ALIASES = {
    "Python": ["python"],
    "Java": ["java"],
    "C": ["c"],
    "C++": ["c++"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript"],
    "SQL": ["sql"],
    "R": ["r programming"],

    "Machine Learning": ["machine learning", "ml", "ai-ml"],
    "Deep Learning": ["deep learning"],
    "Generative AI": ["generative ai", "genai"],
    "Artificial Intelligence": ["artificial intelligence"],
    "Natural Language Processing": ["natural language processing", "nlp"],
    "Computer Vision": ["computer vision"],
    "Large Language Models": ["large language models", "llm"],
    "Retrieval-Augmented Generation": ["retrieval augmented generation", "rag"],
    "Transformers": ["transformers"],
    "Prompt Engineering": ["prompt engineering"],

    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "Hugging Face": ["hugging face"],
    "OpenCV": ["opencv"],

    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Power BI": ["power bi"],
    "Tableau": ["tableau"],
    "Excel": ["excel"],
    "Data Visualization": ["data visualization"],

    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "Django": ["django"],
    "REST API": ["rest api", "restful api"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes"],
    "Git": ["git"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "Google Cloud": ["google cloud", "gcp"],

    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb"],
    "Redis": ["redis"],

    "Communication": ["communication skills"],
    "Problem Solving": ["problem solving"],
    "Leadership": ["leadership"],
    "Teamwork": ["teamwork", "collaboration"]
}

# Basic text cleaning
def clean_text(value: Any) -> str:
    return "" if value is None or pd.isna(value) else re.sub(r"\s+", " ", str(value)).strip()

# Standardize the important fields in a job posting.
def clean_job(job: Dict[str, Any]) -> Dict[str, Any]:
    cleaned = dict(job)
    text_fields = [
        "job_id",
        "title",
        "company",
        "location",
        "description",
        "job_url",
        "posted_date",
        "contract_type",
        "category",
        "source"
    ]

    for field in text_fields:
        cleaned[field] = clean_text(cleaned.get(field))

    for field in ["salary_min", "salary_max"]:
        value = cleaned.get(field)
        try:
            cleaned[field] = (float(value) if value is not None and value != "" else None)
        except (ValueError, TypeError):
            cleaned[field] = None

        if cleaned[field] is not None:
            if cleaned[field] < 0:
                cleaned[field] = None

    return cleaned


# Remove duplicate job postings
def deduplicate_jobs(jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    unique_jobs = []
    seen = set()

    for job in jobs:
        job_id = clean_text(job.get("job_id"))
        job_url = clean_text(job.get("job_url"))

        if job_id:
            fingerprint = f"id:{job_id}"
        elif job_url:
            fingerprint = f"url:{job_url.lower()}"
        else:
            fingerprint = "|".join([
                clean_text(job.get("title")).lower(),
                clean_text(job.get("company")).lower(),
                clean_text(job.get("location")).lower()
            ])

        if fingerprint not in seen:
            seen.add(fingerprint)
            unique_jobs.append(job)

    return unique_jobs


#  Extract skills from job descriptions
def extract_skills(text: str) -> List[str]:
    text = clean_text(text).lower()
    detected_skills = []

    for skill, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            pattern = (
                r"(?<![a-zA-Z0-9+#])"
                + re.escape(alias.lower())
                + r"(?![a-zA-Z0-9+#])"
            )
            if re.search(pattern, text):
                detected_skills.append(skill)
                break

    return detected_skills

#  Filter postings by date
def filter_by_date(jobs: List[Dict[str, Any]],date_range: str) -> List[Dict[str, Any]]:
    if date_range == "Last 7 days":
        days = 7
    elif date_range == "Last 30 days":
        days = 30
    elif date_range == "Last 90 days":
        days = 90
    else:
        return jobs

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    filtered_jobs = []

    for job in jobs:
        posted_date = job.get("posted_date")
        parsed_date = pd.to_datetime(posted_date,errors="coerce",utc=True)

        if not posted_date or pd.isna(parsed_date):
            continue    

        if parsed_date.to_pydatetime() >= cutoff:
            filtered_jobs.append(job)

    return filtered_jobs

# Salary analysis
def analyze_salary(jobs: List[Dict[str, Any]],salary_currency: Optional[str] = None) -> Dict[str, Any]:
    salary_records = []

    for job in jobs:
        minimum = job.get("salary_min")
        maximum = job.get("salary_max")

        # Skip jobs with no salary data at all
        if minimum is None and maximum is None:
            continue

        if minimum is not None and maximum is not None:
            midpoint = (minimum + maximum) / 2
        elif minimum is not None:
            midpoint = minimum
        else:
            midpoint = maximum

        salary_records.append({
            "minimum": minimum,
            "maximum": maximum,
            "midpoint": midpoint
        })

    total_jobs = len(jobs)
    disclosed_jobs = len(salary_records)

    if not salary_records:
        return {
            "currency": salary_currency,
            "salary_period": "Unknown",
            "minimum_salary": None,
            "maximum_salary": None,
            "median_salary": None,
            "q1_salary": None,
            "q3_salary": None,
            "salary_disclosure_percentage": 0.0,
            "salary_summary": "No salary information was disclosed."
        }

    salary_df = pd.DataFrame(salary_records)

    midpoints = salary_df["midpoint"]

    minimum_values = salary_df["minimum"].dropna()
    maximum_values = salary_df["maximum"].dropna()

    minimum_salary = (float(minimum_values.min()) if not minimum_values.empty else None)
    maximum_salary = (float(maximum_values.max())if not maximum_values.empty else None)
    median_salary = float(midpoints.median())
    q1_salary = float(midpoints.quantile(0.25))
    q3_salary = float(midpoints.quantile(0.75))
    disclosure_percentage = (disclosed_jobs / total_jobs * 100 if total_jobs else 0)

    return {
        "currency": salary_currency,
        "salary_period": "Unknown",
        "minimum_salary": minimum_salary,
        "maximum_salary": maximum_salary,
        "median_salary": median_salary,
        "q1_salary": q1_salary,
        "q3_salary": q3_salary,
        "salary_disclosure_percentage": round(
            disclosure_percentage, 2
        ),
        "salary_summary": (
            f"{disclosed_jobs} out of {total_jobs} postings "
            f"disclosed salary information. "
            f"The median reported salary midpoint is "
            f"{median_salary:,.2f}."
        )
    }

# Skill demand analysis
def analyze_skills(jobs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Calculate how frequently each skill appears.
    """
    skill_counts = {}

    for job in jobs:
        combined_text = " ".join([
            job.get("title", ""),
            job.get("description", "")
        ])
        detected_skills = set(extract_skills(combined_text))
        for skill in detected_skills:
            skill_counts[skill] = (skill_counts.get(skill, 0) + 1)

    total_jobs = len(jobs)

    skill_results = [
        {
            "skill_name": skill,
            "posting_count": count,
            "percentage": round(
                count / total_jobs * 100, 2
            ) if total_jobs else 0
        }
        for skill, count in skill_counts.items()
    ]

    skill_results.sort(key=lambda item: item["posting_count"],reverse=True)

    return {
        "technical_skills": skill_results,
        "other_skills": [],
        "skills_summary": (
            f"Identified {len(skill_results)} distinct skills "
            f"across {total_jobs} job postings."
        )
    }

# Employer demand analysis
def analyze_employers(jobs: List[Dict[str, Any]],limit: int = 10) -> List[Dict[str, Any]]:
    """
    Find employers with the highest number of postings.
    """
    employer_counts = {}

    for job in jobs:
        company = clean_text(job.get("company"))

        if not company:
            continue

        employer_counts[company] = (employer_counts.get(company, 0) + 1)

    results = [
        {
            "company": company,
            "posting_count": count
        }
        for company, count in employer_counts.items()
    ]

    results.sort(key=lambda item: item["posting_count"],reverse=True)

    return results[:limit]


#  Main data processing function called by Langgraph 
def process_job_data(jobs: List[Dict[str, Any]],date_range: str = "Last 30 days",salary_currency: Optional[str] = None) -> Dict[str, Any]:
    total_received = len(jobs)
    cleaned_jobs = [clean_job(job)for job in jobs]
    cleaned_jobs = [job for job in cleaned_jobs if job.get("title")]
    unique_jobs = deduplicate_jobs(cleaned_jobs)
    duplicates_removed = (len(cleaned_jobs) - len(unique_jobs))
    filtered_jobs = filter_by_date(unique_jobs,date_range)
    salary_analysis = analyze_salary(filtered_jobs,salary_currency)
    skills_analysis = analyze_skills(filtered_jobs)
    top_employers = analyze_employers(filtered_jobs)

    return {
        "total_received": total_received,
        "total_cleaned": len(cleaned_jobs),
        "duplicates_removed": duplicates_removed,
        "total_postings": len(filtered_jobs),
        "recent_postings": len(filtered_jobs),
        "salary_analysis": salary_analysis,
        "skills_analysis": skills_analysis,
        "top_employers": top_employers,
        "processed_jobs": filtered_jobs
    }
