"""hit@5 of the RAG, plus a zone-local leak check.

Corpus `vault`: the private vault, questions in eval/questions.csv (not versioned).
Corpus `demo`: demo_vault/ and eval/demo_questions.csv, both public and reproducible.
"""

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import (
    CORPORA,
    PRIVATE_DIR,
    TOP_K,
    is_zone_local,
    load_index,
    normalize,
    reranker,
    retrieve,
    slug,
)

EVAL_DIR = Path(__file__).parent
QUESTIONS = {
    "vault": EVAL_DIR / "questions.csv",
    "demo": EVAL_DIR / "demo_questions.csv",
}


def leaked(path: str, vault: Path) -> bool:
    if path.startswith(f"{PRIVATE_DIR}/"):
        return True
    return is_zone_local((vault / path).read_text(encoding="utf-8", errors="replace"))


def load_questions(corpus: str) -> list[dict]:
    with QUESTIONS[corpus].open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def evaluate(
    model: str,
    questions: list[dict],
    backend: str = "chroma",
    rerank: bool = False,
    corpus: str = "vault",
) -> float:
    label = f"{model} [{corpus}, {backend}{' + rerank' if rerank else ''}]"
    index = load_index(model, backend, corpus=corpus)
    rr = reranker(top_n=TOP_K * 8) if rerank else None
    rows, hits, leaks = [], 0, []
    for q in questions:
        results = retrieve(index, q["question"], TOP_K, backend, rr)
        names = [normalize(r["note"]) for r in results]
        hit = normalize(q["expected_note"]) in names
        hits += hit
        leaks += [r["path"] for r in results if leaked(r["path"], CORPORA[corpus])]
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

    prefix = "" if corpus == "vault" else f"{corpus}-"
    suffix = ("" if backend == "chroma" else f"-{backend}") + (
        "-rerank" if rerank else ""
    )
    out = EVAL_DIR / "results" / f"{prefix}{slug(model)}{suffix}.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    ranks = [row["rank"] for row in rows if row["rank"]]
    print(f"{label}: hit@{TOP_K} = {hits}/{len(questions)} = {score:.1%}")
    print(
        f"{label}: hit@1 = {ranks.count(1)}/{len(questions)}, "
        f"MRR@{TOP_K} = {mrr(ranks, len(questions)):.3f}"
    )
    print(f"{label}: sources zone local renvoyées = {len(leaks)} {leaks or ''}")
    return score


def mrr(ranks: list[int], n_questions: int) -> float:
    """Mean reciprocal rank of the expected note; a miss counts 0."""
    return sum(1 / rank for rank in ranks) / n_questions


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", nargs="+", default=["bge-m3"])
    parser.add_argument("--backend", choices=["chroma", "pg"], default="chroma")
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--corpus", choices=sorted(QUESTIONS), default="vault")
    args = parser.parse_args()
    questions = load_questions(args.corpus)
    for model in args.embed:
        evaluate(model, questions, args.backend, args.rerank, args.corpus)


if __name__ == "__main__":
    main()
