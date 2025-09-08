from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate

load_dotenv()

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

def run_skill_gaps(target_role: str, background: str) -> str:
    msg = PROMPT.format_messages(
        background=background,
        target_role=target_role
    )
    resp = llm.invoke(msg)
    return resp.content

if __name__ == "__main__":
    # Try your own values here
    role = "Data Analyst"
    bg = "Junior accountant, strong Excel; beginner SQL; no Python"
    print(run_skill_gaps(role, bg))
