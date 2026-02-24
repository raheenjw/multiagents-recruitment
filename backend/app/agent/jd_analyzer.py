from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from typing import List

# --- Schemas ---
class JDCriteria(BaseModel):
    role_name: str = Field(default="Unknown")
    required_skills: List[str] = Field(default_factory=list)
    experience_years: int = Field(default=0)
    nice_to_have: List[str] = Field(default_factory=list)
    responsibilities_summary: str = Field(default="Summary not available")

# --- Node Function ---
def jd_analyzer(state):
    """Extracts key criteria from JD."""
    print("--- JD ANALYZER ---")
    if state.get("structured_jd_criteria") and state["structured_jd_criteria"].get("role_name") != "Unknown":
        print("JD already analyzed, skipping AI call.")
        return {}

    job_description = state["job_description"]
    
    # LLM
    llm = ChatOllama(model="llama3.2", format="json", temperature=0)
    parser = JsonOutputParser(pydantic_object=JDCriteria)
    
    # Simplified Prompt for better reliability with small models
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a Technical Recruiter. Extract key criteria from a Job Description.
        
        Return ONLY a JSON object with the following structure:
        {{
            "role_name": "string",
            "required_skills": ["skill1", "skill2"],
            "experience_years": 0,
            "nice_to_have": ["skillA", "skillB"],
            "responsibilities_summary": "string"
        }}
        
        CRITICAL: 
        - Return ONLY the data object. 
        - Do NOT include schema definitions, "properties" keys, or explanations.
        - For "experience_years", provide only the minimum number as an integer.
        - If no years are specified, use 0."""),
        ("human", "Extract criteria from this Job Description:\n\n{jd}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        result_dict = chain.invoke({"jd": job_description})
        print(f"JD Analyzer Raw Output: {result_dict}")
        
        # Handle cases where LLM might still wrap in "properties" or "JDCriteria"
        if "properties" in result_dict:
            # Try to extract values if possible, otherwise this is a schema return
            st = result_dict["properties"]
            result_dict = {k: v.get("default", "") if isinstance(v, dict) else v for k, v in st.items()}

        # Validate with pydantic
        result = JDCriteria(**result_dict)
        return {"structured_jd_criteria": result.model_dump()}
    except Exception as e:
        print(f"Error in JD Analyzer: {e}")
        # Return a fallback state to avoid breaking the graph
        return {
            "structured_jd_criteria": {
                "role_name": "Unknown",
                "required_skills": [],
                "experience_years": 0,
                "nice_to_have": [],
                "responsibilities_summary": "Error analyzing JD"
            }
        }
