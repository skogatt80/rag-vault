from pathlib import Path

import pytest

from rag import (
    is_zone_local,
    iter_vault_notes,
    normalize,
    pg_password,
    pg_table,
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


def test_iter_vault_notes_excludes_private_zone(tmp_path):
    write(tmp_path / "1 Projects" / "ok.md", "---\nzone: perso\n---\nOK")
    write(tmp_path / "3 Resources" / "secret.md", "---\nzone: local\n---\nNO")
    write(tmp_path / "5 Local" / "hidden.md", "---\nzone: perso\n---\nNO")
    write(tmp_path / "1 Projects" / "5 Local" / "nested.md", "OK nested")
    write(tmp_path / ".obsidian" / "x.md", "NO")
    write(tmp_path / "1 Projects" / ".trash" / "y.md", "NO")
    write(tmp_path / "graphify-out" / "wiki.md", "NO")
    write(tmp_path / "copilot" / "skills" / "s.md", "NO")
    write(tmp_path / "0 Inbox" / "data.txt", "NO")

    found = {p.as_posix() for p, _ in iter_vault_notes(tmp_path)}

    assert found == {"1 Projects/ok.md", "1 Projects/5 Local/nested.md"}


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


def test_search_kwargs_hybrid_only_on_pg():
    assert search_kwargs("chroma", 20) == {"similarity_top_k": 20}
    assert search_kwargs("pg", 20) == {
        "similarity_top_k": 20,
        "vector_store_query_mode": "hybrid",
        "sparse_top_k": 20,
    }
