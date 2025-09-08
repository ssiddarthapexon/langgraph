from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate

load_dotenv()  # uses OPENAI_API_KEY from your .env

# -------- State --------
class SGState(TypedDict, total=False):
    target_role: str
    background: str
    skill_gaps_md: str

# -------- Prompt & LLM (same as Step 1) --------
SYSTEM = """You are a career guidance expert. Be concise and practical.
Given the user's background and a target role, identify the top skill gaps.
Return:
- A short 2–3 sentence summary
- A markdown table with columns: Skill | Why it matters | Beginner resources
Avoid exposing internal reasoning.
"""

PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM),
    ("user",
     "User background:\n{background}\n\nTarget role: {target_role}\n"
     "Identify the most important skill gaps (prioritize demand and learning complexity)."),
])

llm = ChatOpenAI(model="gpt-4.1-nano", temperature=0.2)

# -------- Node --------
def analyze_skill_gaps(state: SGState) -> SGState:
    msgs = PROMPT.format_messages(
        background=state.get("background", ""),
        target_role=state["target_role"]
    )
    resp = llm.invoke(msgs)
    state["skill_gaps_md"] = resp.content
    return state

# -------- Graph --------
def build_graph():
    g = StateGraph(SGState)
    g.add_node("analyze_skill_gaps", analyze_skill_gaps)
    g.add_edge(START, "analyze_skill_gaps")
    g.add_edge("analyze_skill_gaps", END)
    return g.compile()

if __name__ == "__main__":
    app = build_graph()
    init = {
        "target_role": "Data Analyst",
        "background": "Junior accountant, strong Excel; beginner SQL; no Python",
    }
    final = app.invoke(init)
    print("\n=== Skill Gaps ===\n")
    print(final["skill_gaps_md"])
