# client_check.py
import sys, json, textwrap
import requests

BASE = "http://127.0.0.1:8000"

def pp(title, content, max_chars=800):
    print(f"\n=== {title} ===")
    if isinstance(content, (dict, list)):
        print(json.dumps(content, indent=2)[:max_chars])
    else:
        print(str(content)[:max_chars])

def health():
    r = requests.get(f"{BASE}/health", timeout=20)
    r.raise_for_status()
    return r.json()

def preview(target_role: str, background: str):
    r = requests.post(
        f"{BASE}/orchestrator/preview",
        json={"target_role": target_role, "background": background},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()

def approve(state: dict, approved: bool, feedback: str = ""):
    payload = {"state": state, "approved": approved, "feedback": feedback}
    r = requests.post(f"{BASE}/orchestrator/approve", json=payload, timeout=180)
    r.raise_for_status()
    return r.json()

def main():
    try:
        role = sys.argv[1] if len(sys.argv) > 1 else "Data Analyst"
        bg = sys.argv[2] if len(sys.argv) > 2 else "python, basic machine learning"
        fb = sys.argv[3] if len(sys.argv) > 3 else "Refresh trends and add more Python + SQL resources."
    except Exception:
        role, bg, fb = "Data Analyst", "python, basic machine learning", "Refresh trends and add more Python + SQL resources."

    # 1) Health
    try:
        h = health()
        pp("HEALTH", h)
    except Exception as e:
        print("Health check failed. Is the server running? Try:")
        print("  uvicorn server_hitl:app --reload")
        raise

    # 2) Preview (pass 1)
    pre = preview(role, bg)
    pp("PREVIEW_MD (first pass)", pre.get("preview_md", "(no preview)"))
    state = pre.get("state", {})
    if not state:
        print("No state returned from /preview; cannot proceed.")
        return

    # 3) Rework (pass 2): approved = False with feedback
    re = approve(state, approved=False, feedback=fb)
    pp("PREVIEW_MD (after rework)", re.get("preview_md", "(no preview)"))
    state2 = re.get("state", {})

    # 4) Approve (pass 3): approved = True
    final = approve(state2, approved=True, feedback=fb)
    pp("ROADMAP_MD (final)", final.get("roadmap_md", "(no roadmap)"))

if __name__ == "__main__":
    main()
