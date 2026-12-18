"""Small evaluation: does it find the right source, answer correctly, and refuse when it should?"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.gateway import Gateway  # noqa: E402


def evaluate():
    gw, rows = Gateway(), json.loads((ROOT / "eval/questions.json").read_text())
    res = {"source_found": [], "answer_correct": [], "refused_correctly": []}
    misses = []
    for r in rows:
        out = gw.ask(r["key"], r["q"])
        if r.get("refuse"):
            ok = not out["sources"]
            res["refused_correctly"].append(ok)
        else:
            res["source_found"].append(r["source"] in out["sources"])
            ok = r["contains"] in out["answer"]
            res["answer_correct"].append(ok)
        if not ok:
            misses.append((r["q"], out["answer"]))
    return {k: f"{sum(v)}/{len(v)}" for k, v in res.items()}, misses


if __name__ == "__main__":
    scores, misses = evaluate()
    print(json.dumps(scores, indent=2))
    for q, a in misses:
        print(f"MISS: {q}\n   -> {a}")
