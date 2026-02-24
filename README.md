# Recruitment Portal

A Multi-Agent AI-powered recruitment portal for screening candidates against job descriptions and conducting automated interview assessments with 2 options: **Text-based Interview** or **Voice based interview**.



## Architecture

This project uses a **Multi-Agent Workflow** built with LangGraph to process candidates through a structured funnel:

```mermaid
graph TD
    A[JD Analyzer] --> B[Resume Analyst]
    B --> C[Resume Scorer]
    C --> D{Score Check}
    D -- Low --o E[Profiler]
    D -- High --> F[Question Generator]
    F --> G[Answer Evaluator]
    G --> E
    E --> H[Final Report]
```

### Specialized Agents

1. **JD Analyzer**: Extracts key requirements and structured criteria from the job description.
2. **Resume Analyst**: Parses candidate profiles and extracts skills/experience from resumes.
3. **Resume Scorer**: Calculates a base fit score (60% weight of final grade).
4. **Question Generator**: Creates tailored interview questions targeting specific candidate gaps.
5. **Answer Evaluator**: Rates candidate responses (text or transcribed voice) for technical depth and clarity.
6. **Profiler / Final Assessor**: Synthesizes all data into a final recommendation and report.

## 🎙️ Voice Assistant Features

- **Verbal Interview Round**: A conversational experience where the AI speaks questions to the candidate.
- **Real-time Transcription**: Candidate's voice answers are automatically transcribed using OpenAI Whisper.
- **Automated Voice Delivery**: AI agents read out screening summaries and final assessments.
- **Dual-Mode Interview**: Choose between a traditional "Written" round or a conversational "Verbal" round.

## Tech Stack

- **Backend**: FastAPI + [LangGraph](https://langchain-ai.github.io/langgraph/) + LangChain
- **Frontend**: Streamlit
- **LLM**: Ollama (Llama 3.2) for logic and reasoning
- **Voice Engine**: OpenAI Whisper (Speech-to-Text) and OpenAI TTS (Text-to-Speech)
- **Environment**: Python 3.10+

## Notes / Limitations

- **JD scraping tool**: There is an experimental job-description scraping utility in `backend/app/tools/jd_scraper.py`, but it is **not used in the current workflow** because it is unreliable in its current form. For now, JDs are expected to be **pasted or uploaded manually**.

## Project Structure

```
recruitment_portal/
├── backend/
│   ├── app/
│   │   ├── agent/           # LangGraph Agents
│   │   │   ├── graph.py     # Workflow definition
│   │   │   ├── jd_analyzer.py
│   │   │   ├── resume_analyst.py
│   │   │   ├── resume_scorer.py
│   │   │   ├── question_generator.py
│   │   │   ├── answer_evaluator.py
│   │   │   ├── profiler.py
│   │   │   └── state.py     # TypedDict state
│   │   ├── voice/           # Voice Engine
│   │   │   └── voice_engine.py
│   │   └── main.py          # FastAPI Endpoints
│   └── .env                 # Environment config (OPENAI_API_KEY)
├── frontend/
│   └── app.py               # Streamlit UI
└── README.md
```

## Setup

### 1. Prerequisites
- Python 3.10+
- [Ollama](https://ollama.ai/) installed and running
- Llama 3.2 model pulled: `ollama pull llama3.2`
- **OpenAI API Key** (Required for Voice synthesis and transcription)

### 2. Environment Configuration
Create a `.env` file in the `backend` directory:
```bash
OPENAI_API_KEY=your_sk_key_here
```

### 3. Backend Installation
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Frontend Installation
```bash
cd frontend
pip install -r requirements.txt
```

## Running the Application

### 1. Start the Backend
```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### 2. Start the Frontend
```bash
cd frontend
streamlit run app.py
```

## API Endpoints

| Method | Endpoint                  | Description                               |
|--------|---------------------------|-------------------------------------------|
| POST   | `/screen`                 | Initial screening analysis                |
| POST   | `/screen-file`            | Screening with file upload (PDF/TXT)      |
| POST   | `/screen-with-interview`  | Screening + Question generation           |
| POST   | `/submit-answers`         | Final evaluation of interview responses   |
| POST   | `/transcribe`             | **NEW**: OpenAI Whisper Audio-to-Text     |
| POST   | `/synthesize`             | **NEW**: OpenAI TTS Text-to-Audio         |




