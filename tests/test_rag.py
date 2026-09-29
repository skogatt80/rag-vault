from pathlib import Path

from rag import is_zone_local, iter_vault_notes, normalize, split_frontmatter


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
