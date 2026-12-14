import json 
import os
from dotenv import load_dotenv
from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from schema.report_schema import MarketAnalysisReport, DemandAnalysis, SkillDemand, SkillsAnalysis, MarketInsight, HiringRecommendations, HiringOutlook, RunNotes,CompensationAnalysis

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

llm = ChatGoogleGenerativeAI(
    model = "gemini-3.8-flash",
    google_api_key = GEMINI_API_KEY,
    temperature = 0.2
)

class InsightDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finding: str
    confidence: Literal["High", "Medium", "Low"]
    rationale: str

class MarketNarrative(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(description="Overall talent market summary.")
    demand_summary: str
    salary_summary: str
    skills_summary: str
    insights: List[InsightDraft]
    recommendations: HiringRecommendations
    hiring_outlook: HiringOutlook

#  Prepare compact evidence for the LLM
def prepare_market_context(processed_data: Dict[str, Any],request: Dict[str, Any]) -> Dict[str, Any]:
    salary = processed_data.get("salary_analysis", {})
    skills = processed_data.get("skills_analysis", {})
    employers = processed_data.get("top_employers", [])
    technical_skills = skills.get("technical_skills", [])
    other_skills = skills.get("other_skills", [])

    context = {
        "hiring_requirements": {
            "role": request.get("role"),
            "location": request.get("location"),
            "experience": request.get("experience"),
            "work_mode": request.get("work_mode"),
            "employment_type": request.get("employment_type"),
            "currency": request.get("currency")
        },

        "demand": {
            "total_postings": processed_data.get("total_postings", 0),
            "recent_postings": processed_data.get("recent_postings", 0),
            "top_employers": [item["company"]for item in employers]
        },

        "compensation": {
            "currency": salary.get("currency"),
            "salary_period": salary.get("salary_period", "Unknown"),
            "minimum_salary": salary.get("minimum_salary"),
            "maximum_salary": salary.get("maximum_salary"),
            "median_salary": salary.get("median_salary"),
            "q1_salary": salary.get("q1_salary"),
            "q3_salary": salary.get("q3_salary"),
            "salary_disclosure_percentage": salary.get("salary_disclosure_percentage", 0)
        },

        "skills": {
            "technical_skills": technical_skills,
            "other_skills": other_skills
        }
    }

    return context

# Generate market interpretation
def generate_market_narrative(market_context: Dict[str, Any]) -> MarketNarrative:

    structured_llm = llm.with_structured_output(MarketNarrative)

    prompt = ChatPromptTemplate.from_messages([
        (
        "system",
        """
        You are an experienced talent market research analyst.

        Your task is to interpret job market data and provide
        evidence-based hiring recommendations.

        STRICT RULES:

        1. Use only the supplied market data.
        2. Never invent job posting counts, salaries, employers,
        skill frequencies, or percentages.
        3. Do not assume that missing salary data means low pay.
        4. Do not describe a market as growing or declining
        unless the supplied evidence supports that conclusion.
        5. Distinguish observed evidence from estimated conclusions.
        6. Recommend skills based on the supplied skill demand.
        7. Consider the requested role, location, experience,
        work mode, and employment type.
        8. Salary recommendations must be reasonable relative
        to the supplied salary statistics.
        9. If salary information is insufficient, leave the
        recommended salary bounds as null.
        10. Do not treat the number of collected postings as
            the entire market's total demand.

        For hiring outlook, select exactly one:
        - Favourable
        - Competitive
        - Hard to fill

        Base this classification on the available evidence.
        If the dataset is limited, explain the uncertainty.

        Return a structured response matching the required schema.
        """
        ),
        (
        "human",
                    """
        Analyze the following talent market evidence.

        {market_data}

        Generate:
        - Overall market summary
        - Job demand interpretation
        - Compensation interpretation
        - Skills interpretation
        - Evidence-based market insights
        - Hiring recommendations
        - Hiring outlook

        Remember that the dataset represents collected job postings,
        not necessarily the complete job market.
        """
                )
    ])

    chain = prompt | structured_llm

    result = chain.invoke({
        "market_data": json.dumps(
            market_context,
            indent=2,
            ensure_ascii=False
        )
    })

    return result

#  Convert skill dictionaries into Pydantic models
def convert_skills(skills: List[Dict[str, Any]]) -> List[SkillDemand]:
    return [
        SkillDemand(
            skill_name=item["skill_name"],
            posting_count=item["posting_count"],
            percentage=item["percentage"]
        )
        for item in skills
    ]

# Assemble the final report
def build_market_report(processed_data: Dict[str, Any], request: Dict[str, Any],narrative: MarketNarrative,run_metadata: Optional[Dict[str, Any]] = None) -> MarketAnalysisReport:
    run_metadata = run_metadata or {}

    salary = processed_data.get("salary_analysis", {})
    skills_data = processed_data.get("skills_analysis", {})
    total_postings = processed_data.get("total_postings", 0)
    top_employers = [item["company"]for item in processed_data.get("top_employers", [])]
    technical_skills = convert_skills(skills_data.get("technical_skills", []))
    other_skills = convert_skills(skills_data.get("other_skills", []))

    # Build insights 
    insights = [
        MarketInsight(
            finding=item.finding,
            confidence=item.confidence,
            evidence_count=total_postings,
            total_postings=total_postings,
            rationale=item.rationale
        )
        for item in narrative.insights
    ]

    # Build demand analysis.
    demand = DemandAnalysis(
        total_postings=total_postings,
        recent_postings=processed_data.get("recent_postings", 0),
        top_employers=top_employers,
        demand_summary=narrative.demand_summary
    )

    # Use the currency requested for reporting only when
    report_currency = (salary.get("currency") or request.get("currency") or "INR")
    compensation = CompensationAnalysis(
        currency=report_currency,
        salary_period=salary.get("salary_period", "Unknown"),
        minimum_salary=salary.get("minimum_salary"),
        maximum_salary=salary.get("maximum_salary"),
        median_salary=salary.get("median_salary"),
        q1_salary=salary.get("q1_salary"),
        q3_salary=salary.get("q3_salary"),
        salary_disclosure_percentage=salary.get("salary_disclosure_percentage", 0),
        salary_summary=narrative.salary_summary
    )

    skills = SkillsAnalysis(
        technical_skills=technical_skills,
        other_skills=other_skills,
        skills_summary=narrative.skills_summary
    )

    # Build workflow execution notes.
    run_notes = RunNotes(
        clarification_questions=run_metadata.get("clarification_questions", []),
        clarification_answers=run_metadata.get("clarification_answers", []),
        postings_analysed=total_postings,
        duplicates_removed=run_metadata.get("duplicates_removed",processed_data.get("duplicates_removed", 0)),
        search_attempts=run_metadata.get("search_attempts", 1),
        assumptions=run_metadata.get("assumptions", []),
        limitations=run_metadata.get("limitations", [])
    )

    # Assemble final report.
    report = MarketAnalysisReport(
        role=request["role"],
        location=request["location"],
        summary=narrative.summary,
        demand=demand,
        compensation=compensation,
        skills=skills,
        insights=insights,
        recommendations=narrative.recommendations,
        hiring_outlook=narrative.hiring_outlook,
        run_notes=run_notes
    )

    return report

# Main market analysis function used by Langgraph
def analyze_market_data(processed_data: Dict[str, Any],request: Dict[str, Any], run_metadata: Optional[Dict[str, Any]] = None) -> MarketAnalysisReport:
    if not processed_data.get("total_postings", 0):
        raise ValueError("No valid job postings are available for analysis.")

    market_context = prepare_market_context(processed_data,request)

    # Generate LLM interpretation.
    narrative = generate_market_narrative(market_context)

    # Assemble and validate the final report.
    report = build_market_report(
        processed_data=processed_data,
        request=request,
        narrative=narrative,
        run_metadata=run_metadata
    )

    return report