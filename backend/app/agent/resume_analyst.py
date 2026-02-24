from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from typing import List, Dict

# --- Schemas ---
class CandidateProfile(BaseModel):
    name: str = Field(default="Unknown")
    skills: List[str] = Field(default_factory=list)
    experience_years: int = Field(default=0)
    experience_summary: Dict[str, str] = Field(default_factory=dict)
    education: str = Field(default="Unknown")

# --- Node Function ---
def resume_analyst(state):
    """Parses and structures resume content."""
    print("--- RESUME ANALYST ---")
    if state.get("candidate_profile") and state["candidate_profile"].get("name") != "Unknown":
        print("Resume already analyzed, skipping AI call.")
        return {}

    resume_content = state["resume_content"]
    
    # LLM
    llm = ChatOllama(model="llama3.2", format="json", temperature=0)
    parser = JsonOutputParser(pydantic_object=CandidateProfile)
    
    # Simplified Prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a Resume Parser. Extract information from a resume.
        
        Return ONLY a JSON object with the following structure:
        {{
            "name": "string",
            "skills": ["skill1", "skill2"],
            "experience_years": 0,
            "experience_summary": {{"Company A": "Role and summary"}},
            "education": "qualification"
        }}
        
        CRITICAL: 
        - Return ONLY the data object. 
        - Do NOT include schema definitions or "properties" keys.
        - For "experience_years", provide the total number as an integer.
        - If no name is found, use "Unknown"."""),
        ("human", "Analyze this Resume:\n\n{resume}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        result_dict = chain.invoke({"resume": resume_content})
        
        # Defensive handling for schema-like response
        if "properties" in result_dict:
            st = result_dict["properties"]
            result_dict = {k: v.get("default", "") if isinstance(v, dict) else v for k, v in st.items()}

        # Validate with pydantic
        result = CandidateProfile(**result_dict)
        print(f"Resume Analyst Parsed Profile: {result.name}, {len(result.skills)} skills extracted")
        return {"candidate_profile": result.model_dump()}
    except Exception as e:
        print(f"Error in Resume Analyst: {e}")
        return {
            "candidate_profile": {
                "name": "Unknown",
                "skills": [],
                "experience_years": 0,
                "experience_summary": {},
                "education": "Unknown"
            }
        }
