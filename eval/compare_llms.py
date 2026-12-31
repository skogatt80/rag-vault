"""Compare local LLMs on the public demo corpus: same questions, passages and prompt.

The passages are retrieved once, before any LLM is loaded, then reused for every model.
Answers go to eval/results/ (not versioned) and are graded by hand from a shuffled,
anonymous sheet. Speed, memory and tool calls are measured here.
"""

import argparse
import csv
import json
import random
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import DEFAULT_EMBED, TOP_K, load_index

# Not "localhost": Windows tries IPv6 first, which adds about 2 s to each connection.
OLLAMA_URL = "http://127.0.0.1:11434"
EVAL_DIR = Path(__file__).parent
RESULTS = EVAL_DIR / "results"
QUESTIONS = EVAL_DIR / "llm_questions.csv"
OPTIONS = {"num_ctx": 8192, "temperature": 0, "seed": 0, "num_predict": 512}
SYSTEM = (
    "Tu réponds en français, en trois phrases au plus, uniquement à partir des extraits "
    "de notes fournis. Si la réponse n'y figure pas, dis que les notes ne le précisent "
    "pas. Cite entre crochets le titre de la note utilisée."
)


def tool(name: str, description: str, **properties: str) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {k: {"type": v} for k, v in properties.items()},
                "required": list(properties),
            },
        },
    }


TOOLS = [
    tool("search_notes", "Cherche dans les notes de l'utilisateur.", query="string"),
    tool("set_timer", "Lance un minuteur.", minutes="integer"),
    tool("create_note", "Crée une note.", title="string", content="string"),
]
# request, expected tool, text expected in the arguments
TOOL_CASES = [
    ("Que disent mes notes sur la recherche hybride ?", "search_notes", "hybride"),
    ("Mets un minuteur de dix minutes.", "set_timer", "10"),
    (
        "Crée une note intitulée Courses avec le contenu : lait et pain.",
        "create_note",
        "lait",
    ),
]


def build_prompt(question: str, passages: list[dict]) -> str:
    blocks = "\n\n".join(f"[{p['note']}]\n{p['text']}" for p in passages)
    return f"Extraits de notes :\n\n{blocks}\n\nQuestion : {question}"


def tool_call_ok(calls: list[dict], name: str, expected: str) -> bool:
    if len(calls) != 1 or calls[0]["function"]["name"] != name:
        return False
    arguments = calls[0]["function"]["arguments"]
    return expected in json.dumps(arguments, ensure_ascii=False).casefold()


def post(path: str, payload: dict):
    request = urllib.request.Request(
        OLLAMA_URL + path,
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    return urllib.request.urlopen(request, timeout=300)


def chat(model: str, messages: list[dict], tools: list[dict] | None = None) -> dict:
    """One streamed reply, with thinking off for every model."""
    payload = {
        "model": model,
        "messages": messages,
        "think": False,
        "options": OPTIONS,
        "keep_alive": "10m",
    }
    if tools:
        payload["tools"] = tools
    text, thinking, calls, first, last = "", "", [], None, {}
    start = time.perf_counter()
    with post("/api/chat", payload) as response:
        for line in response:
            last = json.loads(line)
            message = last.get("message", {})
            if first is None and (message.get("content") or message.get("tool_calls")):
                first = time.perf_counter() - start
            text += message.get("content") or ""
            thinking += message.get("thinking") or ""
            calls += message.get("tool_calls") or []
    return {
        "text": text.strip(),
        "thinking_chars": len(thinking),
        "calls": calls,
        "ttft_s": first,
        "total_s": time.perf_counter() - start,
        "tokens": last["eval_count"],
        "tokens_per_s": last["eval_count"] / (last["eval_duration"] / 1e9),
        "prompt_tokens": last.get("prompt_eval_count"),
        "done_reason": last.get("done_reason"),
    }


def memory(model: str) -> dict:
    with urllib.request.urlopen(OLLAMA_URL + "/api/ps", timeout=30) as response:
        loaded = json.load(response)["models"]
    entry = next(m for m in loaded if m["model"] == model)
    used = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return {
        "loaded_gb": entry["size"] / 1e9,
        "gpu_share": entry["size_vram"] / entry["size"],
        "vram_used_mib": int(used.split()[0]),
    }


def unload(model: str) -> None:
    with post("/api/generate", {"model": model, "keep_alive": 0}) as response:
        response.read()
    for _ in range(30):
        with urllib.request.urlopen(OLLAMA_URL + "/api/ps", timeout=30) as response:
            if all(m["model"] != model for m in json.load(response)["models"]):
                return
        time.sleep(1)
    raise RuntimeError(f"{model} is still loaded")


def freeze_passages(questions: list[dict]) -> list[list[dict]]:
    index = load_index(DEFAULT_EMBED, corpus="demo")
    retriever = index.as_retriever(similarity_top_k=TOP_K)
    frozen = [
        [
            {"note": h.node.metadata["note"], "text": h.node.get_content()}
            for h in retriever.retrieve(q["question"])
        ]
        for q in questions
    ]
    unload(DEFAULT_EMBED)
    return frozen


def run(model: str, questions: list[dict], passages: list[list[dict]]) -> dict:
    chat(model, [{"role": "user", "content": "Bonjour"}])  # load time is not measured
    answers = []
    for q, extracts in zip(questions, passages, strict=True):
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": build_prompt(q["question"], extracts)},
        ]
        answers.append(q | chat(model, messages))
    usage = memory(model)
    tools = []
    for request, name, expected in TOOL_CASES:
        reply = chat(model, [{"role": "user", "content": request}], TOOLS)
        ok = tool_call_ok(reply["calls"], name, expected)
        tools.append({"request": request, "ok": ok} | reply)
    unload(model)
    return {"model": model, "answers": answers, "tools": tools, "memory": usage}


def summary(result: dict) -> str:
    answers, usage = result["answers"], result["memory"]
    ttft = [a["ttft_s"] for a in answers if a["ttft_s"] is not None]
    return (
        f"{result['model']}: "
        f"{statistics.median(a['tokens_per_s'] for a in answers):.1f} tok/s, "
        f"TTFT median {statistics.median(ttft):.2f} s, max {max(ttft):.2f} s, "
        f"answer median {statistics.median(a['total_s'] for a in answers):.1f} s, "
        f"{usage['loaded_gb']:.1f} GB loaded, {usage['gpu_share']:.0%} GPU, "
        f"{usage['vram_used_mib']} MiB VRAM in use, "
        f"tools {sum(t['ok'] for t in result['tools'])}/{len(result['tools'])}"
    )


def write_blind_sheet(results: list[dict]) -> None:
    """Shuffled answers without the model name; the key is kept in a separate file."""
    rows = [(a, r["model"]) for r in results for a in r["answers"]]
    random.Random(0).shuffle(rows)
    rows.sort(key=lambda row: row[0]["question"])  # stable: order stays shuffled
    sheet = [
        {
            "id": i,
            "question": a["question"],
            "expected": a["expected_answer"],
            "answer": a["text"],
        }
        for i, (a, _) in enumerate(rows)
    ]
    key = {i: model for i, (_, model) in enumerate(rows)}
    for name, data in (("llm-blind.json", sheet), ("llm-key.json", key)):
        (RESULTS / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
        )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+")
    parser.add_argument("--limit", type=int, help="only the first N questions")
    args = parser.parse_args()
    with QUESTIONS.open(encoding="utf-8", newline="") as f:
        questions = list(csv.DictReader(f))[: args.limit]
    passages = freeze_passages(questions)
    found = sum(
        q["expected_note"] in [p["note"] for p in extracts]
        for q, extracts in zip(questions, passages, strict=True)
    )
    print(f"{len(questions)} questions, expected note retrieved for {found}")
    results = []
    for model in args.models:
        results.append(run(model, questions, passages))
        print(summary(results[-1]), flush=True)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "llm-raw.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    write_blind_sheet(results)


if __name__ == "__main__":
    main()
