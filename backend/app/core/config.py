import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings:
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    APP_NAME: str = "Recruitment Portal API"
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"

    # LangSmith (tracing & monitoring) - https://smith.langchain.com
    LANGCHAIN_TRACING_V2: bool = os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true"
    LANGCHAIN_API_KEY: str = os.getenv("LANGCHAIN_API_KEY", "")
    LANGCHAIN_PROJECT: str = os.getenv("LANGCHAIN_PROJECT", "recruitment-portal")

settings = Settings()


def configure_langsmith() -> None:
    """Apply LangSmith settings to environment so LangChain/LangGraph can trace to LangSmith."""
    if settings.LANGCHAIN_API_KEY:
        # Default tracing to on when API key is set
        tracing = os.getenv("LANGCHAIN_TRACING_V2", "true").lower() == "true"
        os.environ["LANGCHAIN_TRACING_V2"] = str(tracing).lower()
        os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
        os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT
