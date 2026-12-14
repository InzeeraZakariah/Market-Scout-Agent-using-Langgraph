import os 
import json 
from typing import Literal, List 
from pydantic import BaseModel, Field, ConfigDict, model_validator 
from dotenv import load_dotenv 
from langchain_core.prompts import ChatPromptTemplate 
from langchain_google_genai import ChatGoogleGenerativeAI
from schema.input_schema import HiringRequest 

load_dotenv() 

class RequirementCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["PROCEED", "CLARIFY"] = Field(description="Whether the hiring request is clear enough to proceed")
    reason: str = Field(description="Explanation for the decision")
    clarification_questions: List[str] = Field(default_factory=list,max_length=3,description="Up to three targeted questions for the recruiter")

    @model_validator(mode="after")
    def validate_decision(self):
        if self.decision == "CLARIFY" and not self.clarification_questions:
            raise ValueError("At least one clarification question is required.")
        if self.decision == "PROCEED" and self.clarification_questions:
            raise ValueError("Clarification questions must be empty when proceeding.")

        return self 
    

requirement_prompt = ChatPromptTemplate.from_messages([
    ("system",
        """
        You are a hiring requirement verification assistant
        for the Talent Market Scout Agent.

        Your task is to determine whether a recruiter's hiring
        request is sufficiently clear for talent market research.

        CHECK THE FOLLOWING:

        1. Is the job role specific enough to identify relevant
           job postings?

        2. Is the location sufficiently understandable for
           job searching?

        3. Are there conflicting or ambiguous requirements?

        DECISION RULES:

        - Return PROCEED when the request is sufficiently clear.
        - Return CLARIFY when essential information is ambiguous.
        - Ask a maximum of three targeted questions.
        - Do not ask questions merely because optional fields
          such as experience, work mode, or employment type
          are missing.
        - Do not invent recruiter requirements.
        - Do not ask for information that is already provided.
        - A broad location can be accepted if it is a valid
          search scope.
        - A vague role such as "AI" or "Developer" may need
          clarification.
        - If the request is clear, return an empty list of
          clarification questions.

        Return only the required structured result.
        """),
    (
        "human",
        """
        Verify the following hiring request:

        {request}
        """
    )
])

def check_requirements(request:HiringRequest) -> RequirementCheck:
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise ValueError("Gemini API key is not found")

    llm = ChatGoogleGenerativeAI(
        model = "gemini-3.8-flash",
        google_api_key = gemini_api_key,
        temperature = 0.2
    )
    structured_llm = llm.with_structured_output(RequirementCheck)

    chain = requirement_prompt | structured_llm 

    request_data = json.dumps(request.model_dump(), indent=2)

    result = chain.invoke({"request": request_data})

    return result 
