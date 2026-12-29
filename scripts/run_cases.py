"""Run every test case for real and write RESULTS.md. Each case starts from freshly seeded test databases."""
import os
import sys
from datetime import datetime

os.environ["PG_DSN"] = "postgresql://repair:repair@localhost:5433/repair_test"  # demo data stays untouched
os.environ["MONGO_DB"] = "repair_test"

from app import pg, seed
from app.config import ROOT, setting
from app.runner import get_state
from scripts.cases import CASES, play


def facts(visit_id: int) -> dict:
    booking, visit = pg.get_booking(visit_id), pg.get_visit(visit_id)
    queued = pg.row("SELECT priority, reason FROM human_queue WHERE visit_id = %s ORDER BY id LIMIT 1", visit_id)
    return {"booking": f"{booking['status']} {booking['slot_id']}", "do_not_call": visit["do_not_call"],
            "problem": visit["problem"], "landmark": visit["landmark"],
            "human_queue": f"{queued['priority']}: {queued['reason']}" if queued else None,
            "call_responses": [r["meaning"] for r in pg.rows(
                "SELECT meaning FROM call_responses WHERE visit_id = %s ORDER BY id", visit_id)]}


def run(case) -> tuple[bool, str]:
    case_id, title, visit_id, actions, check = case
    seed.reset()
    before = facts(visit_id)
    try:
        call_id = play(visit_id, actions)
        state = get_state(call_id)
        after = facts(visit_id)
        checks = check(call_id, visit_id)
    except Exception as e:  # a crash is a failed case, not a reason to skip the others
        return False, f"## Case {case_id}: {title} — FAIL\n\nCrashed: `{type(e).__name__}: {e}`\n"
    ok = all(checks.values())
    changes = [f"`{k}`: {before[k]} → {after[k]}" for k in before if before[k] != after[k]] or ["no change"]
    talk = [f"> **{t['speaker'].title()}:** {t['text']}  " for t in state["transcript"]]
    return ok, "\n".join([
        f"## Case {case_id}: {title} — {'PASS' if ok else 'FAIL'}", "",
        f"**Input:** {', '.join(f'`{a}`' for a in actions)}", "",
        f"**Path:** {' → '.join(state['path'])}", "",
        "**Conversation:**", "", *talk, "",
        "**Database change:**", "", *[f"- {c}" for c in changes], "",
        "**Checks:**", "", *[f"- {'✅' if good else '❌'} {name}" for name, good in checks.items()], ""])


def main() -> int:
    results = [run(case) for case in CASES]
    passed = sum(ok for ok, _ in results)
    provider = setting("LLM_PROVIDER", "groq")
    if provider == "fake":
        model = "OFFLINE FAKE MODEL (keyword stub). This checks the rules and the flow, not language understanding."
    else:
        model = f"{provider} `{setting('LLM_MODEL')}`"
    emb = "word-hash stand-in" if setting("EMBEDDINGS", "e5") == "fake" else "multilingual-e5-small"
    rows = [f"| {c[0]} | {c[1]} | {'PASS' if ok else 'FAIL'} |" for c, (ok, _) in zip(CASES, results)]
    (ROOT / "RESULTS.md").write_text("\n".join([
        "# Test case results", "",
        f"Written by `make test-cases` on {datetime.now():%Y-%m-%d %H:%M}. Do not edit by hand.", "",
        f"- Model: {model}", f"- Embeddings: {emb}", f"- Passed: {passed} of {len(CASES)}", "",
        "| Case | Customer | Result |", "|---|---|---|", *rows, "", *[text for _, text in results]]))
    print("\n".join(rows))
    print(f"{passed} of {len(CASES)} passed with {model}\nWrote RESULTS.md")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
