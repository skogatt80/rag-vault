import os
import subprocess
import sys
from pathlib import Path

import pytest

import rag
from rag import (
    chroma_dir,
    is_zone_local,
    iter_vault_notes,
    normalize,
    pg_password,
    pg_schema,
    pg_table,
    query_engine,
    search_kwargs,
    split_frontmatter,
)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_split_frontmatter_handles_bom_and_crlf():
    fm, body = split_frontmatter("﻿---\r\nzone: perso\r\n---\r\nCorps")
    assert fm == "zone: perso"
    assert body == "Corps"


def test_split_frontmatter_without_frontmatter():
    assert split_frontmatter("# Titre\n") == ("", "# Titre\n")


def test_is_zone_local_variants():
    assert is_zone_local("---\nzone: local\n---\n")
    assert is_zone_local("---\ntype: note\nzone: 'local'\n---\n")
    assert is_zone_local("---\nZone: Local  # privé\n---\n")
    assert not is_zone_local("---\nzone: perso\n---\n")
    assert not is_zone_local("---\nzone_concernee: local\n---\n")
    # Only the frontmatter counts, not the body.
    assert not is_zone_local("---\nzone: perso\n---\nzone: local\n")


def make_vault(root: Path) -> None:
    write(root / "1 Projects" / "ok.md", "---\nzone: perso\n---\nOK")
    write(root / "3 Resources" / "secret.md", "---\nzone: local\n---\nNO")
    write(root / "5 Local" / "hidden.md", "---\nzone: perso\n---\nNO")
    write(root / "1 Projects" / "5 Local" / "nested.md", "OK nested")
    write(root / ".obsidian" / "x.md", "NO")
    write(root / "1 Projects" / ".trash" / "y.md", "NO")
    write(root / "graphify-out" / "wiki.md", "NO")
    write(root / "copilot" / "skills" / "s.md", "NO")
    write(root / "0 Inbox" / "data.txt", "NO")


def test_iter_vault_notes_excludes_private_zone(tmp_path):
    make_vault(tmp_path)

    found = {p.as_posix() for p, _ in iter_vault_notes(tmp_path)}

    assert found == {"1 Projects/ok.md", "1 Projects/5 Local/nested.md"}


def test_iter_vault_notes_include_local_adds_private_zone_but_not_tool_dirs(tmp_path):
    make_vault(tmp_path)

    found = {p.as_posix() for p, _ in iter_vault_notes(tmp_path, include_local=True)}

    assert found == {
        "1 Projects/ok.md",
        "1 Projects/5 Local/nested.md",
        "3 Resources/secret.md",
        "5 Local/hidden.md",
    }


def test_normalize_matches_nfd_and_case():
    assert normalize("Résumé ") == normalize("résumé")


def test_pg_password_comes_from_environment_only(monkeypatch):
    monkeypatch.delenv("PG_RAG_PASSWORD", raising=False)
    with pytest.raises(SystemExit):
        pg_password()
    monkeypatch.setenv("PG_RAG_PASSWORD", "from-env")
    assert pg_password() == "from-env"


def test_pg_table_is_a_safe_identifier():
    assert pg_table("bge-m3") == "vault_bge_m3"
    assert pg_table("qwen3-embedding:0.6b") == "vault_qwen3_embedding_0_6b"
    assert pg_table("bge-m3", corpus="demo") == "demo_bge_m3"


def test_demo_index_never_shares_storage_with_the_vault():
    demo = chroma_dir("bge-m3", corpus="demo")
    assert demo == rag.ROOT / "chroma_demo" / "bge-m3"
    assert rag.CHROMA_DIR not in demo.parents
    assert rag.CHROMA_PRIVATE_DIR not in demo.parents


def test_private_index_is_refused_for_the_demo_corpus():
    # Raised before any storage is opened, let alone reset.
    with pytest.raises(ValueError):
        rag.vector_store("bge-m3", "chroma", True, include_local=True, corpus="demo")


def test_main_refuses_include_local_on_the_demo_corpus(monkeypatch):
    monkeypatch.setattr(rag, "build_index", lambda *a, **k: pytest.fail("indexed"))
    with pytest.raises(SystemExit):
        rag.main(["index", "--corpus", "demo", "--include-local"])


def test_private_index_lives_in_its_own_schema():
    assert pg_schema() == "public"
    assert pg_schema(include_local=True) == "private"


def test_private_chroma_index_has_its_own_root():
    assert chroma_dir("bge-m3") == rag.CHROMA_DIR / "bge-m3"
    assert chroma_dir("bge-m3", include_local=True) == rag.CHROMA_PRIVATE_DIR / "bge-m3"
    # No public model name can land in the private root.
    assert rag.CHROMA_PRIVATE_DIR not in chroma_dir("bge-m3-local").parents


def test_search_kwargs_hybrid_only_on_pg():
    assert search_kwargs("chroma", 20) == {"similarity_top_k": 20}
    assert search_kwargs("pg", 20) == {
        "similarity_top_k": 20,
        "vector_store_query_mode": "hybrid",
        "sparse_top_k": 20,
    }


class FakeIndex:
    def as_query_engine(self, **kwargs):
        self.kwargs = kwargs
        return self


def test_query_engine_forwards_kwargs_and_uses_the_given_llm():
    index = FakeIndex()
    query_engine(index, "pg", llm="my-llm", text_qa_template="tpl")
    assert index.kwargs == {
        "llm": "my-llm",
        "similarity_top_k": rag.TOP_K,
        "vector_store_query_mode": "hybrid",
        "sparse_top_k": rag.TOP_K,
        "text_qa_template": "tpl",
    }


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["index"], ("index", False)),
        (["index", "--include-local"], ("index", True)),
        (["ask", "q"], ("ask", False)),
        (["ask", "q", "--include-local"], ("ask", True)),
    ],
)
def test_main_reaches_the_private_index_only_with_the_flag(monkeypatch, argv, expected):
    calls = []
    monkeypatch.setattr(
        rag, "build_index", lambda *a, **k: calls.append(("index", a[-1]))
    )
    monkeypatch.setattr(rag, "ask", lambda *a, **k: calls.append(("ask", a[-1])))
    rag.main(argv)
    assert calls == [expected]


def test_ask_refuses_private_answers_outside_a_terminal(monkeypatch):
    monkeypatch.setattr(rag.sys.stdout, "isatty", lambda: False)
    monkeypatch.setattr(rag, "load_index", lambda *a: pytest.fail("index loaded"))
    with pytest.raises(SystemExit):
        rag.ask("bge-m3", "q", "pg", include_local=True)
    assert rag.can_show(include_local=False)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "http://127.0.0.1:11434"),
        ("", "http://127.0.0.1:11434"),
        ("http://127.0.0.1:9999", "http://127.0.0.1:9999"),
    ],
)
def test_ollama_address_defaults_to_the_ipv4_loopback(value, expected):
    env = {k: v for k, v in os.environ.items() if k != "RAG_OLLAMA_URL"}
    if value is not None:
        env["RAG_OLLAMA_URL"] = value
    code = "import rag; print(rag.OLLAMA_URL)"
    out = subprocess.run(
        [sys.executable, "-c", code],
        cwd=rag.ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip() == expected
