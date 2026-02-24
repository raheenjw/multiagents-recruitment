from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from typing import List

# --- Schemas ---
class FitAssessment(BaseModel):
    overall_fit_score: int = Field(description="Final weighted score from 0-100")
    strengths: List[str] = Field(description="Key strengths")
    concerns: List[str] = Field(description="Key areas of concern")
    culture_fit_rating: int = Field(description="0-100 rating for culture fit")
    final_recommendation: str = Field(description="One of: 'Strong Hire', 'Hire', 'Maybe', 'No Hire'")
    summary_report: str = Field(description="Short summary of the candidate's fit")


# --- Node Function ---
def profiler(state):
    """
    Final assessment agent that aggregates all scores and produces recommendation.
    """
    print("--- PROFILER / FINAL ASSESSOR ---")
    jd_criteria = state.get("structured_jd_criteria", {})
    candidate = state.get("candidate_profile", {})
    resume_score = state.get("resume_score", 0)
    score_breakdown = state.get("score_breakdown", {})
    interview_evals = state.get("answer_evaluations", [])
    recommendation_path = state.get("recommendation", "")
    
    # Calculate final weighted score
    interview_avg = 0
    if interview_evals:
        interview_avg = int(sum([e.get("overall_score", 0) for e in interview_evals]) / len(interview_evals))
        final_score = int((resume_score * 0.6) + (interview_avg * 0.4))
    else:
        final_score = resume_score
    
    # Handle early rejection case (if scorer already said no hire)
    if recommendation_path == "Not Recommended" and resume_score < 40:
         return {
            "final_score": resume_score,
            "feedback": f"## Final Assessment - Not Recommended\n\n**Score:** {resume_score}/100\n\nThe candidate did not meet the minimum qualifications during resume screening.",
            "recommendation": "No Hire"
        }

    # LLM for final synthesis
    llm = ChatOllama(model="llama3.2", format="json", temperature=0)
    parser = JsonOutputParser(pydantic_object=FitAssessment)
    
    # Simplified Prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a Hiring Manager. Provide a final assessment.
        
        Return ONLY a JSON object with this structure:
        {{
            "overall_fit_score": 80,
            "strengths": ["list"],
            "concerns": ["list"],
            "culture_fit_rating": 85,
            "final_recommendation": "Strong Hire",
            "summary_report": "short summary"
        }}
        
        CRITICAL: 
        - Return ONLY the data object. 
        - Do NOT include schema definitions.
        - Recommendation must be one of: "Strong Hire", "Hire", "Maybe", "No Hire"."""),
        ("human", "Assess candidate fit:\nJD: {jd}\nCandidate: {resume}\nScores: {scores}\nInterview: {evals}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        result_dict = chain.invoke({
            "jd": str(jd_criteria),
            "resume": str(candidate),
            "scores": str(score_breakdown),
            "evals": str(interview_evals)
        })
        
        # Defensive handling
        if "properties" in result_dict:
            st = result_dict["properties"]
            result_dict = {k: v.get("default", "") if isinstance(v, dict) else v for k, v in st.items()}

        result = FitAssessment(**result_dict)
        
        # Build the Markdown feedback report
        report = f"""
## Final Assessment Report

**Overall Fit Score:** {final_score}/100
**Recommendation:** {result.final_recommendation}

### Score Analytics
| Category | Score |
|----------|-------|
| Resume Fit | {resume_score}/100 |
"""
        if interview_evals:
            report += f"| Interview Performance | {interview_avg}/100 |\n"
        
        report += f"\n### Summary\n{result.summary_report}\n"
        report += "\n### Strengths\n" + "\n".join([f"- {s}" for s in result.strengths])
        report += "\n### Areas of Concern\n" + "\n".join([f"- {c}" for c in result.concerns])

        print(f"Final Score: {final_score}/100 -> {result.final_recommendation}")
        
        return {
            "final_score": final_score,
            "feedback": report,
            "recommendation": result.final_recommendation
        }
        
    except Exception as e:
        print(f"Error in Profiler: {e}")
        return {
            "final_score": final_score,
            "feedback": f"Final Assessment Score: {final_score}/100. (Detailed report failed to generate).",
            "recommendation": "Hire" if final_score >= 60 else ("Maybe" if final_score >= 40 else "No Hire")
        }
