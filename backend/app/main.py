from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import os
from dotenv import load_dotenv
from app.core.config import configure_langsmith

# Load environment variables
load_dotenv()

# Enable LangSmith tracing (must run before LangChain/LangGraph are used)
configure_langsmith()

# Import the graphs
from app.agent.graph import recruitment_graph, screening_graph, interview_graph
from app.tools.jd_scraper import scrape_job_description
from app.voice.voice_engine import voice_engine
from fastapi.responses import Response

# Initialize FastAPI app
app = FastAPI(
    title="Recruitment Portal API",
    description="Multi-Agent Resume Screening & Interview API powered by LangGraph",
    version="2.0.0"
)

# CORS middleware for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Request/Response Models ---
class ScreeningRequest(BaseModel):
    job_description: str
    resume_content: str

class ScreeningResponse(BaseModel):
    score: int
    resume_score: Optional[int] = None
    feedback: str
    recommendation: str
    structured_jd_criteria: Optional[dict] = None
    candidate_profile: Optional[dict] = None
    score_breakdown: Optional[dict] = None
    interview_questions: Optional[List[str]] = None

class ScrapeJDRequest(BaseModel):
    url: str

class ScrapeJDResponse(BaseModel):
    success: bool
    job_description: Optional[str] = None
    source: Optional[str] = None
    error: Optional[str] = None


class InterviewAnswerRequest(BaseModel):
    """Submit candidate answers for evaluation."""
    job_description: str
    resume_content: str
    questions: List[str]
    answers: List[str]
    structured_jd_criteria: Optional[dict] = None
    candidate_profile: Optional[dict] = None
    resume_score: Optional[int] = None
    score_breakdown: Optional[dict] = None

class InterviewEvaluationResponse(BaseModel):
    final_score: int
    feedback: str
    recommendation: str
    score_breakdown: Optional[dict] = None
    answer_evaluations: Optional[List[dict]] = None


# --- Endpoints ---
@app.get("/")
async def root():
    return {"message": "Welcome to the Recruitment Portal API v2", "status": "healthy"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.post("/scrape-jd", response_model=ScrapeJDResponse)
async def scrape_jd_from_url(request: ScrapeJDRequest):
    """
    Scrape a job description from a URL.
    
    Supported portals:
    - LinkedIn
    - Indeed
    - Glassdoor
    - Naukri
    - Generic websites
    """
    result = await scrape_job_description(request.url)
    return ScrapeJDResponse(**result)


@app.post("/screen", response_model=ScreeningResponse)
async def screen_candidate(request: ScreeningRequest):
    """
    Screen a candidate's resume against a job description.
    
    This endpoint runs the enhanced multi-agent workflow:
    1. JD Analyzer - Extracts key criteria from the job description
    2. Resume Analyst - Parses and structures the candidate's resume
    3. Resume Scorer - Scores the candidate and determines next steps
    4. Question Generator - Creates interview questions (if score >= threshold)
    5. Profiler - Produces final recommendation
    
    Returns interview questions if candidate passes initial screening.
    """
    try:
        # Prepare complete initial state for GraphState
        initial_state = {
            "job_description": request.job_description,
            "resume_content": request.resume_content,
            "structured_jd_criteria": {},
            "candidate_profile": {},
            "resume_score": 0,
            "score_breakdown": {"skills": 0, "experience": 0, "education": 0},
            "interview_questions": [],
            "candidate_answers": [],
            "answer_evaluations": [],
            "final_score": 0,
            "feedback": "",
            "recommendation": ""
        }
        
        # Run the full recruitment graph
        print(f"DEBUG: Invoking recruitment_graph for screening...")
        result = recruitment_graph.invoke(initial_state)
        print(f"DEBUG: Graph execution finished. Recommendation: {result.get('recommendation')}")
        
        # Ensure result has all necessary fields for ScreeningResponse
        response_data = {
            "score": result.get("final_score", 0),
            "resume_score": result.get("resume_score"),
            "feedback": result.get("feedback", "No feedback generated"),
            "recommendation": result.get("recommendation", "Review Required"),
            "structured_jd_criteria": result.get("structured_jd_criteria"),
            "candidate_profile": result.get("candidate_profile"),
            "score_breakdown": result.get("score_breakdown"),
            "interview_questions": result.get("interview_questions")
        }
        
        return ScreeningResponse(**response_data)
        
    except Exception as e:
        print(f"CRITICAL: Error in screen_candidate: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/screen-with-interview", response_model=ScreeningResponse)
async def screen_with_interview_questions(request: ScreeningRequest):
    """
    Full screening flow that generates interview questions.
    """
    try:
        initial_state = {
            "job_description": request.job_description,
            "resume_content": request.resume_content,
            "structured_jd_criteria": {},
            "candidate_profile": {},
            "resume_score": 0,
            "score_breakdown": {"skills": 0, "experience": 0, "education": 0},
            "interview_questions": [],
            "candidate_answers": [],
            "answer_evaluations": [],
            "final_score": 0,
            "feedback": "",
            "recommendation": ""
        }
        
        print("DEBUG: Invoking recruitment_graph (screen-with-interview)...")
        result = recruitment_graph.invoke(initial_state)
        
        return ScreeningResponse(
            score=result.get("final_score", 0),
            resume_score=result.get("resume_score"),
            feedback=result.get("feedback", "Processing complete"),
            recommendation=result.get("recommendation", "Review Required"),
            structured_jd_criteria=result.get("structured_jd_criteria"),
            candidate_profile=result.get("candidate_profile"),
            score_breakdown=result.get("score_breakdown"),
            interview_questions=result.get("interview_questions")
        )
        
    except Exception as e:
        print(f"CRITICAL: Error in screen_with_interview_questions: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/submit-answers", response_model=InterviewEvaluationResponse)
async def submit_interview_answers(request: InterviewAnswerRequest):
    """
    Evaluates interview answers and produces final recommendation.
    """
    try:
        if len(request.questions) != len(request.answers):
            raise HTTPException(
                status_code=400,
                detail="Number of questions and answers must match"
            )
        
        # Prepare complete starting state
        initial_state = {
            "job_description": request.job_description,
            "resume_content": request.resume_content,
            "structured_jd_criteria": request.structured_jd_criteria or {},
            "candidate_profile": request.candidate_profile or {},
            "resume_score": request.resume_score or 0,
            "score_breakdown": request.score_breakdown or {"skills": 0, "experience": 0, "education": 0},
            "interview_questions": request.questions,
            "candidate_answers": request.answers,
            "answer_evaluations": [],
            "final_score": 0,
            "feedback": "",
            "recommendation": ""
        }
        
        # Run the full graph with answers
        print("DEBUG: Submitting answers for evaluation (skipping redundant analysis)...")
        result = recruitment_graph.invoke(initial_state)
        print(f"DEBUG: Evaluation finished. Final Score: {result.get('final_score')}")
        
        return InterviewEvaluationResponse(
            final_score=result.get("final_score", 0),
            feedback=result.get("feedback", "No final feedback available"),
            recommendation=result.get("recommendation", "Review Required"),
            score_breakdown=result.get("score_breakdown"),
            answer_evaluations=result.get("answer_evaluations")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"CRITICAL: Error in submit_interview_answers: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/screen-file")
async def screen_candidate_file(
    job_description: str = Form(...),
    resume_file: UploadFile = File(...)
):
    """
    Screen a candidate using a file upload for the resume.
    Supports .txt and .pdf files.
    """
    try:
        # Read the resume file content
        content = await resume_file.read()
        filename = resume_file.filename.lower() if resume_file.filename else ""
        
        # Handle PDF files
        if filename.endswith(".pdf"):
            from pypdf import PdfReader
            import io
            
            pdf_reader = PdfReader(io.BytesIO(content))
            resume_content = ""
            for page in pdf_reader.pages:
                resume_content += page.extract_text() + "\n"
        else:
            # Handle text files
            resume_content = content.decode("utf-8")
        
        if not resume_content.strip():
            raise HTTPException(status_code=400, detail="Could not extract text from the file.")
        
        # Call the main screening logic
        request = ScreeningRequest(
            job_description=job_description,
            resume_content=resume_content
        )
        
        return await screen_candidate(request)
        
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Could not decode file. Please upload a text or PDF file.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/transcribe")
async def transcribe_audio(audio_file: UploadFile = File(...)):
    """
    Convert uploaded audio file to text.
    """
    try:
        content = await audio_file.read()
        text = await voice_engine.transcribe_audio(content, audio_file.filename)
        return {"text": text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/synthesize")
async def synthesize_speech(text: str = Form(...)):
    """
    Convert text to speech audio.
    """
    print(f"DEBUG: Synthesis requested for text: {text[:50]}...")
    try:
        audio_content = await voice_engine.text_to_speech(text)
        if not audio_content:
            print("ERROR: Synthesis returned empty content")
            raise HTTPException(status_code=500, detail="Speech synthesis failed")
        
        print(f"DEBUG: Synthesis successful. Size: {len(audio_content)} bytes")
        return Response(content=audio_content, media_type="audio/mpeg")
    except Exception as e:
        print(f"CRITICAL: Error in synthesize_speech: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
