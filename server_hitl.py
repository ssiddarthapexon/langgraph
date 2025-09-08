# server_hitl.py
from typing import Optional, Dict, Any
import os
from pydantic import BaseModel, Field
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from orchestrator_graph import build_orchestrator_graph

load_dotenv()

app = FastAPI(title="Upskill Navigator Pro - HITL API", version="0.1.0")

# CORS (adjust for your frontend origin in prod)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Schemas ----------
class PreviewRequest(BaseModel):
    target_role: str = Field(..., description="Target role, e.g. Data Analyst")
    background: Optional[str] = Field("", description="Short background")

class ApproveRequest(BaseModel):
    state: Dict[str, Any] = Field(..., description="State returned from /preview")
    approved: bool = Field(False, description="Approve finalization?")
    feedback: Optional[str] = Field("", description="Optional feedback for rework")

class PreviewResponse(BaseModel):
    preview_md: Optional[str] = None
    state: Dict[str, Any]

class ApproveResponse(BaseModel):
    preview_md: Optional[str] = None
    roadmap_md: Optional[str] = None
    state: Dict[str, Any]

# ---------- App builder ----------
def get_app():
    # Build fresh each call (stateless). For higher throughput, you can cache this.
    return build_orchestrator_graph()

# ---------- Routes ----------
@app.get("/health")
def health():
    return {"status": "ok", "model": os.getenv("OPENAI_MODEL", "gpt-4.1-nano")}

@app.post("/orchestrator/preview", response_model=PreviewResponse)
def preview(req: PreviewRequest):
    """
    First pass: build Skill Gaps, Trends, Books → return preview (HITL).
    The client should display preview_md and then call /approve with the returned state.
    """
    app_graph = get_app()
    init_state = {
        "target_role": req.target_role,
        "background": req.background or "",
        # approved unset on first run
    }
    out = app_graph.invoke(init_state)
    # Always return state; preview_md will be present until approved=True
    return PreviewResponse(preview_md=out.get("preview_md"), state=out)

@app.post("/orchestrator/approve", response_model=ApproveResponse)
def approve(req: ApproveRequest):
    """
    Second and subsequent passes:
    - approved=False + feedback -> rework loop -> new preview
    - approved=True -> build roadmap
    """
    app_graph = get_app()
    state = dict(req.state)  # copy
    state["approved"] = bool(req.approved)
    if req.feedback is not None:
        state["feedback"] = req.feedback

    out = app_graph.invoke(state)

    # If still not approved, you'll get preview_md; when approved, you'll get roadmap_md
    return ApproveResponse(
        preview_md=out.get("preview_md"),
        roadmap_md=out.get("roadmap_md"),
        state=out,
    )
