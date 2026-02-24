from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from typing import List, Dict

# --- Schemas ---
class ResumeScoreResult(BaseModel):
    """Structured output for resume scoring."""
    overall_score: int = Field(description="Overall fit score from 0-100")
    skills_score: int = Field(description="Score for skills match (0-100)")
    experience_score: int = Field(description="Score for experience alignment (0-100)")
    education_score: int = Field(description="Score for education relevance (0-100)")
    matching_skills: List[str] = Field(description="Skills from JD that candidate has")
    missing_skills: List[str] = Field(description="Required skills candidate is missing")
    experience_gap: str = Field(description="Assessment of experience gap: 'None', 'Minor', 'Significant'")
    recommendation: str = Field(description="One of: 'Proceed to Interview', 'Review Required', 'Not Recommended'")
    justification: str = Field(description="Brief justification for the recommendation")


# --- Configuration ---
SCORE_THRESHOLD = 50  # Minimum score to proceed to interview


# --- Node Function ---
def resume_scorer(state):
    """Scores candidate against JD."""
    print("--- RESUME SCORER ---")
    if state.get("resume_score") and state["resume_score"] > 0:
        print("Resume already scored, skipping AI call.")
        return {}

    jd_criteria = state.get("structured_jd_criteria", {})
    candidate = state.get("candidate_profile", {})
    
    if not jd_criteria or not candidate:
        print("Missing JD criteria or candidate profile, skipping scoring")
        return {
            "resume_score": 0,
            "score_breakdown": {"skills": 0, "experience": 0, "education": 0},
            "recommendation": "Review Required"
        }
    
    # LLM Configuration
    llm = ChatOllama(model="llama3.2", format="json", temperature=0)
    parser = JsonOutputParser(pydantic_object=ResumeScoreResult)
    
    # Simplified Prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an HR Analyst. Score a candidate against job requirements.
        
        Return ONLY a JSON object with this structure:
        {{
            "overall_score": 75,
            "skills_score": 80,
            "experience_score": 70,
            "education_score": 90,
            "matching_skills": ["skill1"],
            "missing_skills": ["skill2"],
            "experience_gap": "None",
            "recommendation": "Proceed to Interview",
            "justification": "summary"
        }}
        
        CRITICAL: 
        - Return ONLY the data object. 
        - Do NOT include schema definitions or "properties" keys.
        - Scores must be integers 0-100.
        - Recommendation must be one of: "Proceed to Interview", "Review Required", "Not Recommended"."""),
        ("human", "Evaluate this candidate:\n\nJD: {jd_criteria}\n\nCandidate: {candidate}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        result_dict = chain.invoke({
            "jd_criteria": str(jd_criteria),
            "candidate": str(candidate)
        })
        
        # Defensive handling
        if "properties" in result_dict:
            st = result_dict["properties"]
            result_dict = {k: v.get("default", "") if isinstance(v, dict) else v for k, v in st.items()}

        # Validate with Pydantic
        result = ResumeScoreResult(**result_dict)
        
        # Determine recommendation based on score
        if result.overall_score >= 60:
            recommendation = "Proceed to Interview"
        elif result.overall_score >= SCORE_THRESHOLD:
            recommendation = "Review Required"
        else:
            recommendation = "Not Recommended"
        
        print(f"Resume Score: {result.overall_score}/100 -> {recommendation}")
        
        return {
            "resume_score": result.overall_score,
            "score_breakdown": {
                "skills": result.skills_score,
                "experience": result.experience_score,
                "education": result.education_score
            },
            "recommendation": recommendation,
            "feedback": f"""
## Resume Screening Results
**Score:** {result.overall_score}/100

### Skills Match ({result.skills_score}/100)
- **Matching:** {', '.join(result.matching_skills) if result.matching_skills else 'None'}
- **Missing:** {', '.join(result.missing_skills) if result.missing_skills else 'None'}

### Experience ({result.experience_score}/100)
Gap Assessment: {result.experience_gap}

### Education ({result.education_score}/100)

### Recommendation: {recommendation}
{result.justification}
"""
        }
        
    except Exception as e:
        print(f"Error in Resume Scorer: {e}")
        return {
            "resume_score": 0,
            "score_breakdown": {"skills": 0, "experience": 0, "education": 0},
            "recommendation": "Review Required",
            "feedback": "Error during resume scoring."
        }
