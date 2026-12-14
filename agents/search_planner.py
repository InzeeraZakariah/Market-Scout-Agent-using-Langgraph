from typing import List, Dict, Any
from schema.input_schema import HiringRequest

# Predefined alternative job titles
ROLE_ALTERNATIVES = {
    "AI Engineer": [
        "Machine Learning Engineer",
        "Applied AI Engineer",
        "Generative AI Engineer",
        "LLM Engineer"
    ],

    "Machine Learning Engineer": [
        "AI Engineer",
        "Applied Machine Learning Engineer",
        "ML Developer"
    ],

    "Data Scientist": [
        "Applied Scientist",
        "Machine Learning Scientist",
        "Data Science Engineer"
    ],

    "Data Analyst": [
        "Business Data Analyst",
        "Business Intelligence Analyst",
        "Reporting Analyst"
    ],

    "Generative AI Engineer": [
        "LLM Engineer",
        "AI Engineer",
        "Applied AI Engineer"
    ],

    "Python Developer": [
        "Backend Python Developer",
        "Python Software Engineer",
        "Python Backend Engineer"
    ]
}

#  Retrieve alternative job titles
def get_role_variants(role):
    role = role.strip()
    alternatives_map = {
        key.casefold(): value
        for key, value in ROLE_ALTERNATIVES.items()
    }

    alternatives = alternatives_map.get(role.casefold(), [])

    return [
        role,
        *[
            title for title in alternatives
            if title.casefold() != role.casefold()
        ]
    ]

#  Generate search queries
def generate_search_queries(titles: List[str],location: str) -> List[str]:
    """
    Creates one search query for each job title.
    """
    return [
        f'"{title}" jobs in {location}'
        for title in titles
    ]

#  Build search plan
def create_search_plan(request: HiringRequest) -> Dict[str, Any]:
    """
    Creates a structured job search plan
    using recruiter requirements.
    """
    title_variants = get_role_variants(request.role)
    search_queries = generate_search_queries(title_variants,request.location)

    search_plan = {
        "primary_role": request.role,
        "title_variants": title_variants,
        "location": request.location,
        "experience": request.experience,
        "work_mode": request.work_mode,
        "employment_type": request.employment_type,
        "currency": request.currency,
        "date_range": request.date_range,
        "target_postings": request.target_postings,
        "search_queries": search_queries
    }

    return search_plan
