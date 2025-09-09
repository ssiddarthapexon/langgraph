# server_combined.py

from typing import Optional, Dict, Any
import os, re
from pydantic import BaseModel, Field
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# Graph B: career/HITL orchestrator
from orchestrator_graph import build_orchestrator_graph

# Graph A: QA multi-agent (math/rag/search)
import searchV5_merged as qa  # qa.app is a compiled LangGraph app

load_dotenv()

app = FastAPI(title="Unified Graph API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Pydantic models ----------
class HealthOut(BaseModel):
    status: str
    model: str = Field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4.1-nano"))

class QAQueryIn(BaseModel):
    query: str

class QAQueryOut(BaseModel):
    answer: str
    agent_used: str

class CareerPreviewIn(BaseModel):
    target_role: str
    background: Optional[str] = ""

class CareerPreviewOut(BaseModel):
    preview_md: Optional[str] = None
    state: Dict[str, Any]

class CareerApproveIn(BaseModel):
    state: Dict[str, Any]
    approved: bool = False
    feedback: Optional[str] = ""

class CareerApproveOut(BaseModel):
    preview_md: Optional[str] = None
    roadmap_md: Optional[str] = None
    state: Dict[str, Any]

class AutoIn(BaseModel):
    query: str
    background: Optional[str] = ""

class AutoOut(BaseModel):
    mode: str
    # if qa
    answer: Optional[str] = None
    agent_used: Optional[str] = None
    # if career
    preview_md: Optional[str] = None
    state: Optional[Dict[str, Any]] = None

# ---------- Helpers ----------
career_graph = build_orchestrator_graph()  # compile once

CAREER_HINTS = re.compile(
    r"(career|upskill|skill gap|skills gap|roadmap|6[- ]?week|learning plan|books|trends|in-demand)",
    re.IGNORECASE,
)

def choose_pipeline(query: str) -> str:
    """Heuristic: route to 'career' if query smells like a plan/roadmap question, else 'qa'."""
    return "career" if CAREER_HINTS.search(query or "") else "qa"

# ---------- Routes ----------
@app.get("/health", response_model=HealthOut)
def health():
    return HealthOut(status="ok")

# --- QA: search/RAG/math ---
@app.post("/qa/query", response_model=QAQueryOut)
def qa_query(payload: QAQueryIn):
    # Try your QA graph first
    try:
        result = qa.app.invoke({"user_query": payload.query, "answer": None, "agent_used": ""})
        answer = (result or {}).get("answer") or ""
        agent_used = (result or {}).get("agent_used") or "Unknown"
    except Exception as e:
        answer, agent_used = "", f"Error:{type(e).__name__}"

    # Fallback: simple LLM answer if graph returned nothing
    if not answer:
        try:
            model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            llm = ChatOpenAI(model=model)
            answer = llm.invoke(f"Answer briefly:\n\n{payload.query}").content
            agent_used = f"{agent_used} + FallbackLLM"
        except Exception as e:
            answer = f"(No answer; {type(e).__name__})"
            agent_used = f"{agent_used} + FallbackFailed"

    return QAQueryOut(answer=answer, agent_used=agent_used)

# --- Career: HITL Orchestrator ---
@app.post("/career/preview", response_model=CareerPreviewOut)
def career_preview(payload: CareerPreviewIn):
    out = career_graph.invoke({
        "target_role": payload.target_role,
        "background": payload.background or "",
    })
    return CareerPreviewOut(preview_md=out.get("preview_md"), state=out)

@app.post("/career/approve", response_model=CareerApproveOut)
def career_approve(payload: CareerApproveIn):
    state = dict(payload.state)
    state["approved"] = bool(payload.approved)
    if payload.feedback is not None:
        state["feedback"] = payload.feedback
    out = career_graph.invoke(state)
    return CareerApproveOut(
        preview_md=out.get("preview_md"),
        roadmap_md=out.get("roadmap_md"),
        state=out,
    )

# --- Auto: heuristic router to QA vs Career ---
@app.post("/auto", response_model=AutoOut)
def auto_route(payload: AutoIn):
    mode = choose_pipeline(payload.query)
    if mode == "qa":
        r = qa.app.invoke({"user_query": payload.query, "answer": None, "agent_used": ""})
        return AutoOut(mode="qa", answer=r.get("answer") or "", agent_used=r.get("agent_used") or "Unknown")
    else:
        out = career_graph.invoke({"target_role": payload.query, "background": payload.background or ""})
        return AutoOut(mode="career", preview_md=out.get("preview_md"), state=out)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server_combined:app", host="127.0.0.1", port=8000, reload=True)
