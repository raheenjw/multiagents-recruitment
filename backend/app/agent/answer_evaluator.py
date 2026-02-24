from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from typing import List, Dict, Any

# --- Schemas ---
class AnswerEvaluation(BaseModel):
    """Evaluation for a single answer."""
    question_index: int = Field(description="Index of the question (0-based)")
    overall_score: int = Field(description="Overall answer quality (0-100)")
    notes: str = Field(description="Brief evaluator notes")


class EvaluationResult(BaseModel):
    """Complete evaluation of all answers."""
    evaluations: List[AnswerEvaluation] = Field(description="Evaluation for each answer")
    average_score: int = Field(description="Average score across all answers")
    communication_score: int = Field(description="Overall communication ability (0-100)")
    knowledge_score: int = Field(description="Domain knowledge demonstrated (0-100)")
    overall_interview_assessment: str = Field(description="Brief summary of interview performance")


# --- Node Function ---
def answer_evaluator(state):
    """
    Evaluates candidate's answers to interview questions.
    """
    print("--- ANSWER EVALUATOR ---")
    jd_criteria = state.get("structured_jd_criteria", {})
    questions = state.get("interview_questions", [])
    answers = state.get("candidate_answers", [])
    
    if not questions or not answers:
        print("Missing questions or answers, skipping evaluation")
        return {"answer_evaluations": []}
    
    # LLM Configuration
    llm = ChatOllama(model="llama3.2", format="json", temperature=0)
    parser = JsonOutputParser(pydantic_object=EvaluationResult)
    
    # Bundle Q&A for the LLM
    qa_pairs = []
    for i, (q, a) in enumerate(zip(questions, answers)):
        qa_pairs.append(f"Q{i+1}: {q}\nA{i+1}: {a}")
    qa_text = "\n\n".join(qa_pairs)
    
    # Simplified Prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an Interview Evaluator. Rate the candidate's responses.
        
        Return ONLY a JSON object with this structure:
        {{
            "evaluations": [
                {{
                    "question_index": 0,
                    "overall_score": 80,
                    "notes": "Good answer"
                }}
            ],
            "average_score": 80,
            "communication_score": 85,
            "knowledge_score": 75,
            "overall_interview_assessment": "string"
        }}
        
        CRITICAL: 
        - Return ONLY the data object. 
        - Do NOT include schema definitions.
        - Scores must be integers 0-100."""),
        ("human", "Evaluate these responses:\n\nJD: {jd_criteria}\n\nQ&A:\n{qa_text}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        result_dict = chain.invoke({
            "jd_criteria": str(jd_criteria),
            "qa_text": qa_text
        })
        
        # Defensive handling
        if "properties" in result_dict:
            st = result_dict["properties"]
            result_dict = {k: v.get("default", []) if isinstance(v, dict) else v for k, v in st.items()}

        # Validate with Pydantic
        result = EvaluationResult(**result_dict)
        
        print(f"Interview Evaluation Complete (Avg Score: {result.average_score}/100)")
        
        # Update score breakdown
        old_breakdown = state.get("score_breakdown", {})
        updated_breakdown = old_breakdown.copy()
        updated_breakdown["communication"] = result.communication_score
        updated_breakdown["knowledge"] = result.knowledge_score
        updated_breakdown["interview_avg"] = result.average_score

        return {
            "answer_evaluations": [e.model_dump() for e in result.evaluations],
            "score_breakdown": updated_breakdown,
            "feedback": f"""
## Interview Evaluation

### Overall Performance
**Average Score:** {result.average_score}/100
**Communication:** {result.communication_score}/100
**Domain Knowledge:** {result.knowledge_score}/100

### Assessment
{result.overall_interview_assessment}

### Per-Question Breakdown
""" + "\n".join([
    f"**Q{e.question_index + 1}:** {e.overall_score}/100 - {e.notes}"
    for e in result.evaluations
])
        }
        
    except Exception as e:
        print(f"Error in Answer Evaluator: {e}")
        return {
            "answer_evaluations": [],
            "score_breakdown": state.get("score_breakdown", {})
        }
