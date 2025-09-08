# boss_agent.py
from __future__ import annotations
import os, json
from typing import Dict, Any

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain.tools import Tool
from langchain.prompts import ChatPromptTemplate

# Your existing modules
from graph_skill_gaps import build_graph as build_skill_gaps_graph
from trends_subgraphV3_parallel_fan_out import build_trends_subgraph
from books_subgraph import build_books_subgraph

load_dotenv()

# ----- LLM -----
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-nano")
llm = ChatOpenAI(model=MODEL)  # omit temperature (your deployment enforces default)

# ----- Roadmap prompt (used by a tool) -----
ROADMAP_SYSTEM = """You design practical 6-week learning roadmaps.
Return a markdown table with columns: Week | Focus | Resources | Practice | Outcome.
Be concrete and concise. Do not include internal chain-of-thought."""
ROADMAP_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", ROADMAP_SYSTEM),
        ("user",
         "Target role: {role}\n\nKey skill gaps:\n{gaps}\n\nTrends:\n{trends}\n\nBooks:\n{books}\n"
         "Now produce the 6-week roadmap.")
    ]
)

# ----- Subgraph-backed tools -----
def validate_trends_tool() -> Tool:
    """
    Input: JSON string {"target_role": "..."}
    Output: JSON string {"trends_md": "..."}
    """
    app = build_trends_subgraph()

    def _run(input_str: str) -> str:
        try:
            data = json.loads(input_str) if input_str.strip().startswith("{") else {"target_role": input_str}
            role = data.get("target_role") or ""
            out = app.invoke({"target_role": role})
            return json.dumps({"trends_md": out.get("trends_md", ""), "snippet_count": len(out.get("trend_snippets", []))})
        except Exception as e:
            return json.dumps({"error": f"validate_trends failed: {e}"})

    return Tool(
        name="validate_trends",
        description="Validate in-demand tools and skills for a role. Input must be JSON: {\"target_role\": \"Role\"}. Returns JSON with trends_md.",
        func=_run,
    )

def curate_books_tool() -> Tool:
    """
    Input: JSON string {"skill_gaps_md": "..."} (markdown table ok)
    Output: JSON string {"books_md": "..."}
    """
    app = build_books_subgraph()

    def _run(input_str: str) -> str:
        try:
            data = json.loads(input_str) if input_str.strip().startswith("{") else {"skill_gaps_md": input_str}
            md = data.get("skill_gaps_md") or ""
            out = app.invoke({"skill_gaps_md": md})
            return json.dumps({"books_md": out.get("books_md", ""), "skills": out.get("extracted_skills", [])})
        except Exception as e:
            return json.dumps({"error": f"curate_books failed: {e}"})

    return Tool(
        name="curate_books",
        description="Recommend books for skills parsed from a Skill Gaps markdown table. Input JSON: {\"skill_gaps_md\": \"...\"}. Returns JSON with books_md.",
        func=_run,
    )

def draft_roadmap_tool() -> Tool:
    """
    Input: JSON string {"target_role": "...", "skill_gaps_md": "...", "trends_md": "...", "books_md": "..."}
    Output: JSON string {"roadmap_md": "..."}
    """
    def _run(input_str: str) -> str:
        try:
            data: Dict[str, Any] = json.loads(input_str)
            msgs = ROADMAP_PROMPT.format_messages(
                role=data.get("target_role", ""),
                gaps=str(data.get("skill_gaps_md", ""))[:2000],
                trends=str(data.get("trends_md", ""))[:2000],
                books=str(data.get("books_md", ""))[:1500],
            )
            resp = llm.invoke(msgs)
            return json.dumps({"roadmap_md": resp.content})
        except Exception as e:
            return json.dumps({"error": f"draft_roadmap failed: {e}"})

    return Tool(
        name="draft_roadmap",
        description="Create a 6-week roadmap. Input JSON with keys: target_role, skill_gaps_md, trends_md, books_md. Returns JSON with roadmap_md.",
        func=_run,
    )

def make_boss_agent():
    tools = [validate_trends_tool(), curate_books_tool(), draft_roadmap_tool()]
    return create_react_agent(llm, tools)

# ----- System guidance for Boss -----
BOSS_SYSTEM = """You are PlannerBoss. Decide which tools to call and in what order.
Rules:
- First, if trends are missing, call validate_trends with JSON {"target_role": "..."}.
- Then, if books are missing, call curate_books with JSON {"skill_gaps_md": "..."}.
- Finally, call draft_roadmap with JSON that includes target_role, skill_gaps_md, trends_md, books_md.
- Return a final markdown with sections: Skill Gaps, Trends, Books, Roadmap.
- Do not include internal reasoning or tool call logs in the final output.
"""

# ----- Demo runner -----
def run_boss_demo(target_role: str, background: str) -> str:
    # 1) Get Skill Gaps from your existing graph (so Boss has something to work with)
    sg_app = build_skill_gaps_graph()
    sg_out = sg_app.invoke({"target_role": target_role, "background": background})
    skill_gaps_md = sg_out.get("skill_gaps_md", "")

    # 2) Invoke Boss; it will call tools for trends/books/roadmap
    boss = make_boss_agent()
    user_context = (
        "Context for PlannerBoss:\n"
        f"- target_role: {target_role}\n"
        f"- skill_gaps_md provided below.\n"
        "Goal: produce complete sections.\n\n"
        f"skill_gaps_md:\n{skill_gaps_md}\n"
    )
    result = boss.invoke({"messages": [("system", BOSS_SYSTEM), ("user", user_context)]})

    # 3) The Boss will return a final assistant message. Extract content.
    # Depending on version, result may be a dict with output messages or a string.
    content = None
    try:
        # LangGraph prebuilt agent often returns a dict with "messages"
        msgs = result.get("messages", []) if isinstance(result, dict) else []
        for m in msgs[::-1]:
            if m.get("role") == "assistant":
                content = m.get("content")
                break
    except Exception:
        pass
    if not content:
        content = str(result)
    return content

if __name__ == "__main__":
    md = run_boss_demo(
        target_role="Data Analyst",
        background="Junior accountant, strong Excel; beginner SQL; no Python",
    )
    print("\n=== BOSS OUTPUT (markdown) ===\n")
    print(md)
