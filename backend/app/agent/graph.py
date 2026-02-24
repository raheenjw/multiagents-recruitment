from langgraph.graph import StateGraph, END
from app.agent.state import GraphState
from app.agent.jd_analyzer import jd_analyzer
from app.agent.resume_analyst import resume_analyst
from app.agent.resume_scorer import resume_scorer
from app.agent.question_generator import question_generator
from app.agent.answer_evaluator import answer_evaluator
from app.agent.profiler import profiler

# --- Configuration ---
SCORE_THRESHOLD = 50  # Minimum resume score to proceed to interview


def route_after_scoring(state: GraphState) -> str:
    """Route based on resume score - proceed to interview or end early."""
    resume_score = state.get("resume_score", 0)
    recommendation = state.get("recommendation", "")
    
    if resume_score >= SCORE_THRESHOLD or recommendation == "Review Required":
        # Proceed to interview questions
        return "question_generator"
    else:
        # Low score - skip interview, go to final profiler with rejection
        return "profiler"


def route_after_questions(state: GraphState) -> str:
    """Check if answers are provided to continue evaluation."""
    answers = state.get("candidate_answers", [])
    questions = state.get("interview_questions", [])
    
    if answers and len(answers) == len(questions):
        # Answers provided - evaluate them
        return "answer_evaluator"
    else:
        # No answers yet - stop here and return generated questions
        return END


def create_recruitment_graph():
    """
    Creates the enhanced multi-agent recruitment workflow.
    
    Flow:
    START -> JD Analyzer -> Resume Analyst
          -> Resume Scorer -> {score check}
                               |-> Low Score -> Profiler -> END
                               |-> High Score -> Question Generator
                                              -> [Answer Collection Break]
                                              -> Answer Evaluator -> Profiler -> END
    """
    # Initialize the graph with our state
    workflow = StateGraph(GraphState)
    
    # --- Add Nodes ---
    workflow.add_node("jd_analyzer", jd_analyzer)
    workflow.add_node("resume_analyst", resume_analyst)
    workflow.add_node("resume_scorer", resume_scorer)
    workflow.add_node("question_generator", question_generator)
    workflow.add_node("answer_evaluator", answer_evaluator)
    workflow.add_node("profiler", profiler)
    
    # --- Entry Point ---
    workflow.set_entry_point("jd_analyzer")
    
    # --- Linear Edges ---
    workflow.add_edge("jd_analyzer", "resume_analyst")
    workflow.add_edge("resume_analyst", "resume_scorer")
    
    # --- Conditional Edges ---
    # After scoring: either proceed to interview or skip
    workflow.add_conditional_edges(
        "resume_scorer",
        route_after_scoring,
        {
            "question_generator": "question_generator",
            "profiler": "profiler"
        }
    )
    
    # After questions: check if answers exist
    workflow.add_conditional_edges(
        "question_generator",
        route_after_questions,
        {
            "answer_evaluator": "answer_evaluator",
            "profiler": "profiler",
            END: END
        }
    )
    
    # Final edges
    workflow.add_edge("answer_evaluator", "profiler")
    workflow.add_edge("profiler", END)
    
    # Compile the graph
    app = workflow.compile()
    
    return app


# --- Separate Graphs for Different Use Cases ---

def create_screening_only_graph():
    """
    Creates a simplified graph for just resume screening (no interview).
    """
    workflow = StateGraph(GraphState)
    
    workflow.add_node("jd_analyzer", jd_analyzer)
    workflow.add_node("resume_analyst", resume_analyst)
    workflow.add_node("resume_scorer", resume_scorer)
    workflow.add_node("profiler", profiler)
    
    workflow.set_entry_point("jd_analyzer")
    
    workflow.add_edge("jd_analyzer", "resume_analyst")
    workflow.add_edge("resume_analyst", "resume_scorer")
    workflow.add_edge("resume_scorer", "profiler")
    workflow.add_edge("profiler", END)
    
    return workflow.compile()


def create_interview_graph():
    """
    Creates a graph for interview assessment only (resume already screened).
    """
    workflow = StateGraph(GraphState)
    
    workflow.add_node("question_generator", question_generator)
    workflow.add_node("answer_evaluator", answer_evaluator)
    workflow.add_node("profiler", profiler)
    
    workflow.set_entry_point("question_generator")
    workflow.add_edge("question_generator", "answer_evaluator")
    workflow.add_edge("answer_evaluator", "profiler")
    workflow.add_edge("profiler", END)
    
    return workflow.compile()


# --- Singleton Instances ---
recruitment_graph = create_recruitment_graph()
screening_graph = create_screening_only_graph()
interview_graph = create_interview_graph()
