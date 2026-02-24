from typing import TypedDict, List, Dict, Any, Optional

class GraphState(TypedDict):
    """
    Represents the state of our multi-agent recruitment graph.
    
    Flow: JD Input -> Analysis -> Resume Parsing -> Scoring -> 
          Question Generation -> Answer Evaluation -> Final Assessment
    """
    # --- Core Inputs ---
    job_description: str
    resume_content: str
    
    # --- Outputs ---
    structured_jd_criteria: Optional[Dict[str, Any]]
    
    # --- Resume Processing Outputs ---
    candidate_profile: Optional[Dict[str, Any]]
    resume_score: Optional[int]  # 0-100 fit score from Resume Scorer
    
    # --- Interview Flow ---
    interview_questions: Optional[List[str]]  # Generated questions
    candidate_answers: Optional[List[str]]     # Submitted answers
    answer_evaluations: Optional[List[Dict[str, Any]]]  # Per-question evaluations
    
    # --- Final Assessment ---
    final_score: int
    score_breakdown: Optional[Dict[str, int]]  # Category scores (skills, experience, etc.)
    feedback: str
    recommendation: str  # 'Proceed to Interview', 'Review Required', 'Not Recommended'
