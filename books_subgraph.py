from typing import TypedDict, List
import os, re, pathlib
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate

load_dotenv()

# ---------- State ----------
class BooksState(TypedDict, total=False):
    skill_gaps_md: str
    extracted_skills: List[str]
    books_md: str

# ---------- LLM + Prompt ----------
llm = ChatOpenAI(model="gpt-4.1-nano", temperature=0.2)

BOOKS_SYSTEM = """You are a reading recommendation assistant for upskilling.
Given a list of target skills, recommend high-quality books (1–2 per skill).
Return a markdown table with columns: Title | Author | Skill | Level | Why this book | Link.
Prefer reputable publishers and recent editions. Keep it concise.
Do not reveal internal chain-of-thought."""
BOOKS_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", BOOKS_SYSTEM),
        ("user", "Skills: {skills}\nConstraints or preferences: {preferences}")
    ]
)

# ---------- Helpers ----------
def parse_skills_from_md(md: str) -> List[str]:
    """Heuristics to pull skills from a markdown skill-gaps section."""
    skills_set = set()
    for line in (md or "").splitlines():
        line = line.strip()
        # Capture markdown table rows like: | Skill | Why it matters | ...
        if "|" in line and not line.startswith("| ---"):
            cells = [c.strip() for c in line.split("|") if c.strip()]
            # take the first cell as skill if it doesn't look like a header
            if cells:
                first = cells[0]
                if first and first.lower() not in ("skill", "skills"):
                    skills_set.add(first)
        # Capture **Skill** patterns
        for match in re.findall(r"\*\*([^*]+)\*\*", line):
            skills_set.add(match.strip())

    # Clean up skills: trim parentheses / suffixes, drop overlong items
    cleaned = []
    for s in skills_set:
        s2 = re.split(r"\(|:|-|—", s)[0].strip()
        if s2 and len(s2) <= 40 and s2.lower() not in ("skill", "skills"):
            cleaned.append(s2)

    # Limit to a small, high-signal set
    cleaned = sorted(set(cleaned), key=lambda x: x.lower())[:6]
    return cleaned

# ---------- Nodes ----------
def extract_skills(state: BooksState) -> BooksState:
    skills = parse_skills_from_md(state.get("skill_gaps_md", ""))
    # Fallback if nothing parsed
    if not skills:
        skills = ["SQL", "Python", "Data Visualization", "Statistics"]
    state["extracted_skills"] = skills
    return state

def recommend_books(state: BooksState) -> BooksState:
    skills_csv = ", ".join(state.get("extracted_skills", []))
    msgs = BOOKS_PROMPT.format_messages(
        skills=skills_csv or "core fundamentals for the role",
        preferences="concise, reputable, practical"
    )
    resp = llm.invoke(msgs)
    state["books_md"] = resp.content
    return state

# ---------- Subgraph ----------
def build_books_subgraph():
    g = StateGraph(BooksState)
    g.add_node("extract_skills", extract_skills)
    g.add_node("recommend_books", recommend_books)
    g.add_edge(START, "extract_skills")
    g.add_edge("extract_skills", "recommend_books")
    g.add_edge("recommend_books", END)
    return g.compile()

# ---------- Demo runner ----------
if __name__ == "__main__":
    # If you saved Step 2 output to `skill_gaps.md`, we’ll read it; else use a tiny sample.
    sample = """| Skill | Why it matters | Beginner resources |
| --- | --- | --- |
| SQL | Querying structured data | W3Schools SQL Tutorial |
| Python | Data analysis automation | Python for Everybody |
| Data Visualization | Communicate insights | From Data to Viz |
| Statistics | Hypothesis testing | Khan Academy Stats |
"""
    path = pathlib.Path("skill_gaps.md")
    md_text = path.read_text(encoding="utf-8") if path.exists() else sample

    app = build_books_subgraph()
    init = {"skill_gaps_md": md_text}
    final = app.invoke(init)

    print("\n=== Extracted skills ===")
    print(final.get("extracted_skills", []))
    print("\n=== Books (markdown) ===\n")
    print(final.get("books_md", ""))
