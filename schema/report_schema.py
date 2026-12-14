from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict

class MarketInsight(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finding: str = Field(description="A specific finding about the hiring market")
    confidence: Literal["High", "Medium", "Low"] = Field(description="Confidence level of the finding")
    evidence_count: int = Field(ge=0,description="Number of unique job postings supporting this finding")
    total_postings: int = Field(ge=0,description="Total number of postings analysed")
    rationale: str = Field(description="Explanation supporting the confidence level")

class DemandAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total_postings: int = Field(ge=0)
    recent_postings: int = Field(ge=0,description="Postings within the selected recent period")
    top_employers: List[str] = Field(default_factory=list)
    demand_summary: str


class CompensationAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    currency: str
    salary_period: Literal["Annual", "Monthly", "Hourly", "Unknown"]
    minimum_salary: Optional[float] = Field(default=None, ge=0)
    maximum_salary: Optional[float] = Field(default=None, ge=0)
    median_salary: Optional[float] = Field(default=None, ge=0)
    q1_salary: Optional[float] = Field(default=None, ge=0)
    q3_salary: Optional[float] = Field(default=None, ge=0)
    salary_disclosure_percentage: float = Field(ge=0,le=100)
    salary_summary: str


class SkillDemand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill_name: str
    posting_count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class SkillsAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    technical_skills: List[SkillDemand] = Field(default_factory=list)
    other_skills: List[SkillDemand] = Field(default_factory=list)
    skills_summary: str

class HiringRecommendations(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suggested_job_title: str
    recommended_salary_min: Optional[float] = Field(default=None, ge=0)
    recommended_salary_max: Optional[float] = Field(default=None, ge=0)
    currency: str
    essential_skills: List[str] = Field(default_factory=list)
    desirable_skills: List[str] = Field(default_factory=list)
    hiring_strategy: str


class HiringOutlook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["Favourable","Competitive","Hard to fill"]
    reason: str
    is_estimated: bool = Field(description="True when outlook is inferred from job postings only")


class RunNotes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    clarification_questions: List[str] = Field(default_factory=list)
    clarification_answers: List[str] = Field(default_factory=list)
    postings_analysed: int = Field(ge=0)
    duplicates_removed: int = Field(ge=0)
    search_attempts: int = Field(ge=0)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class MarketAnalysisReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str
    location: str
    summary: str = Field(description="Executive summary in 2-3 sentences")
    demand: DemandAnalysis
    compensation: CompensationAnalysis
    skills: SkillsAnalysis
    insights: List[MarketInsight]
    recommendations: HiringRecommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
