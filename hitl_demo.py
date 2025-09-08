# hitl_demo.py
from orchestrator_graph import build_orchestrator_graph

def interactive_hitl():
    app = build_orchestrator_graph()

    # Collect basics once
    try:
        role = input("Target role (default: Data Analyst): ").strip() or "Data Analyst"
        bg = input("Background (1–2 lines, default: 'Junior accountant, strong Excel; beginner SQL; no Python'): ").strip() \
             or "Junior accountant, strong Excel; beginner SQL; no Python"
    except KeyboardInterrupt:
        print("\nAborted.")
        return

    # Initial state (no approval yet)
    state = {"target_role": role, "background": bg}

    while True:
        out = app.invoke(state)

        # If roadmap exists, we're done
        if out.get("roadmap_md"):
            print("\n=== ROADMAP (Final) ===\n")
            print(out["roadmap_md"])
            break

        # Otherwise, we expect a preview from the approval gate
        preview = out.get("preview_md", "")
        if not preview:
            print("\nNo preview available (nothing to approve). Exiting.")
            break

        print("\n=== PREVIEW (Human Review) ===\n")
        print(preview)

        try:
            ans = input("\nApprove this plan? (y = yes, n = rework, q = quit): ").strip().lower()
        except KeyboardInterrupt:
            print("\nAborted.")
            return

        if ans == "q":
            print("Exiting without finalizing.")
            break

        # Refresh state from latest output each loop
        state = dict(out)

        if ans == "y":
            state["approved"] = True
            state.pop("feedback", None)
            continue  # next invoke will build the roadmap

        # Rework path
        fb = input("Feedback for rework (blank = 'refresh trends and books'): ").strip()
        if not fb:
            fb = "Outdated or weak coverage in trends and books; refresh with latest sources and add more Python + SQL resources."
        state["approved"] = False
        state["feedback"] = fb
        # next loop: router → analyze_feedback → rework → new preview

if __name__ == "__main__":
    interactive_hitl()
