"""The LLM comparison: public questions only, and a strict check of tool calls."""

import csv

from eval import compare_llms
from eval.evaluate import QUESTIONS


def test_llm_questions_are_public_demo_questions_or_unanswerable():
    with QUESTIONS["demo"].open(encoding="utf-8", newline="") as f:
        demo = {(r["question"], r["expected_note"]) for r in csv.DictReader(f)}
    with compare_llms.QUESTIONS.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    answerable = [r for r in rows if r["expected_note"]]
    assert len(rows) - len(answerable) == 2
    assert all((r["question"], r["expected_note"]) in demo for r in answerable)
    assert all(r["expected_answer"] for r in rows)


def test_prompt_holds_the_question_and_every_passage():
    prompt = compare_llms.build_prompt(
        "Pourquoi ?", [{"note": "A", "text": "un"}, {"note": "B", "text": "deux"}]
    )
    assert "[A]\nun" in prompt and "[B]\ndeux" in prompt
    assert prompt.endswith("Question : Pourquoi ?")


def test_tool_call_needs_one_call_with_the_right_name_and_argument():
    call = {"function": {"name": "set_timer", "arguments": {"minutes": 10}}}
    assert compare_llms.tool_call_ok([call], "set_timer", "10")
    assert not compare_llms.tool_call_ok([], "set_timer", "10")
    assert not compare_llms.tool_call_ok([call, call], "set_timer", "10")
    assert not compare_llms.tool_call_ok([call], "search_notes", "10")
    assert not compare_llms.tool_call_ok([call], "set_timer", "5")
