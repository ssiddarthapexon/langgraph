# trends_subgraph.py
from typing import TypedDict, List, Dict, Any
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, START, END

# Optional (kept for future ReAct boss-agent use, not used in parallel path)
from langgraph.prebuilt import create_react_agent

# Latest Tavily integration
from langchain_tavily import TavilySearch
from langchain.tools import Tool

load_dotenv()

# ---------- State ----------
class TrendsState(TypedDict, total=False):
    target_role: str
    trend_snippets: List[str]
    trends_md: str
    trace: List[Dict[str, Any]]

# ---------- LLM + Prompt ----------
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-nano")
llm = ChatOpenAI(model=MODEL)  # no temperature to avoid unsupported_value error

TREND_SUMMARY_SYSTEM = """You are a trend analyst.
From the provided web snippets, extract the top in-demand items for the role.
Return a markdown table with columns: Item | Type | Why in demand | Source.
Keep it factual and concise. Cite sources by domain/title.
"""
TREND_SUMMARY_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", TREND_SUMMARY_SYSTEM),
        ("user", "Role: {role}\n\nSnippets:\n{snippets}\n"),
    ]
)

# ---------- Tools / Agent ----------
def get_tavily_tool() -> Tool:
    """
    Wrap TavilySearch so the graph always receives a compact string.
    Some versions may return list[dict]; we stringify consistently.
    """
    base = TavilySearch(max_results=5)

    def _search(query: str) -> str:
        out = base.invoke(query)
        if isinstance(out, str):
            return out
        try:
            parts = []
            for r in out or []:
                title = (r.get("title") or "").strip()
                url = (r.get("url") or "").strip()
                content = (r.get("content") or "").strip()
                snippet = f"{title} - {url}\n{content[:500]}".strip()
                if snippet:
                    parts.append(snippet)
            return "\n\n".join(parts) if parts else "No results found."
        except Exception:
            return str(out)

    return Tool(
        name="tavily_search",
        description="Web search with sources. Input: a query string.",
        func=_search,
    )

def make_react_web_agent():
    # Kept for optional ReAct variant; not used in the parallel path below.
    tools = [get_tavily_tool()]
    return create_react_agent(llm, tools)

# ---------- Helpers for parallel path ----------
def make_queries(role: str) -> List[str]:
    r = role.strip()
    return [
        f"{r} skills in job listings and ATS keywords with sources",
        f"latest industry reports and news about {r} tools platforms with sources",
        f"popular open source repos and libraries used by {r} with sources",
        f"salary and market demand trends for {r} with sources",
    ]

def _extract_urls(text: str) -> List[str]:
    return re.findall(r"https?://\S+", text or "")

# ---------- Nodes ----------
def parallel_search(state: TrendsState) -> TrendsState:
    tool = get_tavily_tool()
    queries = make_queries(state["target_role"])
    raw_chunks: List[str] = []
    trace: List[Dict[str, Any]] = []

    # Parallel Tavily calls
    with ThreadPoolExecutor(max_workers=min(4, len(queries))) as ex:
        fut2q = {ex.submit(tool.run, q): q for q in queries}
        for fut in as_completed(fut2q):
            q = fut2q[fut]
            try:
                out = fut.result() or ""
                raw_chunks.append(str(out))
                trace.append({"tool": "tavily_search", "query": q, "bytes": len(out)})
            except Exception as e:
                trace.append({"tool": "tavily_search", "query": q, "error": str(e)})

    # Deduplicate (prefer by first URL; fallback by first 120 chars)
    seen = set()
    deduped: List[str] = []
    for chunk in raw_chunks:
        urls = _extract_urls(chunk)
        key = urls[0] if urls else chunk[:120]
        if key in seen:
            continue
        seen.add(key)
        deduped.append(chunk.replace("\n", " ").strip())

    # Trim to keep prompt small
    trimmed = [c[:600] for c in deduped]
    state["trend_snippets"] = trimmed[:10]
    state.setdefault("trace", []).extend(trace)
    return state

def summarize_trends(state: TrendsState) -> TrendsState:
    snippets_text = ""
    for s in state.get("trend_snippets", []):
        snippets_text += f"- {s}\n"
    msgs = TREND_SUMMARY_PROMPT.format_messages(
        role=state["target_role"],
        snippets=snippets_text or "No snippets."
    )
    resp = llm.invoke(msgs)
    state["trends_md"] = resp.content
    return state

# ---------- Subgraph ----------
def build_trends_subgraph():
    g = StateGraph(TrendsState)
    g.add_node("parallel_search", parallel_search)
    g.add_node("summarize_trends", summarize_trends)
    g.add_edge(START, "parallel_search")
    g.add_edge("parallel_search", "summarize_trends")
    g.add_edge("summarize_trends", END)
    return g.compile()

# ---------- Demo runner ----------
if __name__ == "__main__":
    app = build_trends_subgraph()
    init = {"target_role": "Data Analyst"}
    final = app.invoke(init)

    print("\n=== Trend Snippets (first 3) ===\n")
    for i, s in enumerate(final.get("trend_snippets", [])[:3], 1):
        print(f"{i}. {s[:200]}...")
    print("\n=== Trends (markdown) ===\n")
    print(final.get("trends_md", ""))
