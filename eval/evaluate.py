"""hit@5 of the vault RAG on eval/questions.csv, plus a zone-local leak check."""

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import (
    TOP_K,
    VAULT,
    is_zone_local,
    load_index,
    normalize,
    retrieve,
    slug,
)

EVAL_DIR = Path(__file__).parent


def leaked(path: str) -> bool:
    if path.startswith("5 Local/"):
        return True
    return is_zone_local((VAULT / path).read_text(encoding="utf-8", errors="replace"))


def evaluate(model: str, questions: list[dict]) -> float:
    index = load_index(model)
    rows, hits, leaks = [], 0, []
    for q in questions:
        results = retrieve(index, q["question"], TOP_K)
        names = [normalize(r["note"]) for r in results]
        hit = normalize(q["expected_note"]) in names
        hits += hit
        leaks += [r["path"] for r in results if leaked(r["path"])]
        rows.append(
            {
                "question": q["question"],
                "expected_note": q["expected_note"],
                "hit": int(hit),
                "rank": names.index(normalize(q["expected_note"])) + 1 if hit else "",
                "top5": " | ".join(r["note"] for r in results),
            }
        )
        if not hit:
            print(f"  MISS  {q['question']}\n        attendu : {q['expected_note']}")
    score = hits / len(questions)

    out = EVAL_DIR / "results" / f"{slug(model)}.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"{model}: hit@{TOP_K} = {hits}/{len(questions)} = {score:.1%}")
    print(f"{model}: sources zone local renvoyées = {len(leaks)} {leaks or ''}")
    return score


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", nargs="+", default=["bge-m3"])
    args = parser.parse_args()
    with (EVAL_DIR / "questions.csv").open(encoding="utf-8", newline="") as f:
        questions = list(csv.DictReader(f))
    for model in args.embed:
        evaluate(model, questions)


if __name__ == "__main__":
    main()
