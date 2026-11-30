"""The public demo corpus: private notes stay out, and every question has its note."""

import csv

import rag
from eval.evaluate import QUESTIONS, leaked, mrr


def test_mrr_counts_misses_as_zero():
    assert mrr([1, 2], 4) == (1 + 0.5) / 4


def public_demo_notes() -> dict[str, str]:
    return {p.stem: p.as_posix() for p, _ in rag.iter_vault_notes(rag.DEMO_VAULT)}


def test_demo_vault_keeps_its_private_notes_out():
    notes = public_demo_notes()
    every = {p.as_posix() for p, _ in rag.iter_vault_notes(rag.DEMO_VAULT, True)}
    private = every - set(notes.values())
    assert len(notes) == 28
    assert private == {
        "5 Local/Accès et mots de passe.md",
        "5 Local/Journal.md",
        "3 Resources/PostgreSQL/Serveur personnel.md",
    }
    assert all(leaked(path, rag.DEMO_VAULT) for path in private)
    assert not any(leaked(path, rag.DEMO_VAULT) for path in notes.values())


def test_each_demo_question_points_to_one_public_note():
    with QUESTIONS["demo"].open(encoding="utf-8", newline="") as f:
        expected = [row["expected_note"] for row in csv.DictReader(f)]
    assert sorted(expected) == sorted(public_demo_notes())
