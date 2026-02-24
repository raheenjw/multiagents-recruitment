from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from typing import List

# --- Schemas ---
class InterviewQuestion(BaseModel):
    """Single interview question with context."""
    question: str = Field(description="The interview question")
    category: str = Field(description="Category: 'Technical', 'Behavioral', 'Experience', 'Problem-Solving'")
    focus_area: str = Field(description="What skill or gap this question targets")


class GeneratedQuestions(BaseModel):
    """Collection of interview questions."""
    questions: List[InterviewQuestion] = Field(description="List of 4-5 tailored interview questions")
    assessment_focus: str = Field(description="Overall focus areas for this interview")


# --- Configuration ---
num_questions = 5


# --- Node Function ---
def question_generator(state):
    """Generates tailored interview questions."""
    print("--- QUESTION GENERATOR ---")
    if state.get("interview_questions") and len(state["interview_questions"]) > 0:
        print("Questions already generated, skipping AI call.")
        return {}

    jd_criteria = state.get("structured_jd_criteria", {})
    candidate = state.get("candidate_profile", {})
    score_breakdown = state.get("score_breakdown", {})
    
    if not jd_criteria or not candidate:
        print("Missing data for question generation")
        return {
            "interview_questions": [
                "Tell me about your relevant experience for this role.",
                "What are your key technical strengths?",
                "Describe a challenging project you've worked on.",
                "Why are you interested in this position?",
                "Where do you see yourself in 5 years?"
            ]
        }
    
    # LLM Configuration
    llm = ChatOllama(model="llama3.2", format="json", temperature=0.7)
    parser = JsonOutputParser(pydantic_object=GeneratedQuestions)
    
    # Simplified Prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an Interview Coach. Generate interview questions.
        
        Return ONLY a JSON object with this structure:
        {{
            "questions": [
                {{"question": "Q1", "category": "Technical", "focus_area": "skill"}},
                {{"question": "Q2", "category": "Behavioral", "focus_area": "soft skill"}}
            ],
            "assessment_focus": "string"
        }}
        
        CRITICAL: 
        - Return ONLY the data object. 
        - Do NOT include schema definitions.
        - Generate exactly {num_questions} questions."""),
        ("human", "Generate questions for:\n\nJD: {jd_criteria}\n\nCandidate: {candidate}\n\nFocus: {score_breakdown}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        result_dict = chain.invoke({
            "jd_criteria": str(jd_criteria),
            "candidate": str(candidate),
            "score_breakdown": str(score_breakdown),
            "num_questions": num_questions
        })
        
        # Defensive handling for LLMs that sometimes return schema definition
        if "properties" in result_dict:
            st = result_dict["properties"]
            result_dict = {k: v.get("default", []) if isinstance(v, dict) else v for k, v in st.items()}

        # Validate with Pydantic
        result = GeneratedQuestions(**result_dict)
        
        print(f"Generated {len(result.questions)} interview questions")
        
        # Extract question strings for the graph state
        question_list = [q.question for q in result.questions]
        
        return {
            "interview_questions": question_list
        }
    except Exception as e:
        print(f"Error in Question Generator: {e}")
        # Fallback to generic questions
        return {
            "interview_questions": [
                "Tell me about your relevant experience for this role.",
                "What are your key technical strengths?",
                "Describe a challenging project you've worked on.",
                "How do you handle tight deadlines?",
                "Why are you interested in this position?"
            ]
        }
