"""MCP server (stdio) giving Claude Code search over the vault: excerpts only, no LLM.

Run through `uv run --env-file .env server.py` (the pg backend needs PG_RAG_PASSWORD).
Nothing may be printed to stdout: it carries the MCP protocol.
"""

import os
from functools import cache

from fastmcp import FastMCP

import rag

BACKEND = os.environ.get("VAULT_RAG_BACKEND", "pg")
RERANK = os.environ.get("VAULT_RAG_RERANK") == "1"
MAX_K = 10
EXCERPT_CHARS = 1500
# Already excluded at indexing time; checked again so a stale index cannot leak it.
PRIVATE_PREFIX = "5 Local/"

mcp = FastMCP("vault-rag")


@cache
def engine():
    """Index and optional reranker, loaded on first call so the server starts at once."""
    index = rag.load_index(rag.DEFAULT_EMBED, BACKEND)
    return index, (rag.reranker(MAX_K * 4) if RERANK else None)


def search(index, question: str, k: int, rerank=None) -> list[dict]:
    """Best excerpt of each of the top-k distinct notes, best first."""
    retriever = index.as_retriever(**rag.search_kwargs(BACKEND, k * 4))
    hits = retriever.retrieve(question)
    if rerank is not None:
        hits = rerank.postprocess_nodes(hits, query_str=question)
    notes: dict[str, dict] = {}
    for hit in hits:
        path = hit.node.metadata["path"]
        if path.startswith(PRIVATE_PREFIX) or path in notes:
            continue
        notes[path] = {
            "path": path,
            "score": hit.score,
            "text": hit.node.get_content()[:EXCERPT_CHARS],
        }
        if len(notes) == k:
            break
    return list(notes.values())


def format_results(results: list[dict]) -> str:
    if not results:
        return "Aucune note pertinente."
    return "\n\n".join(
        f"[source: {r['path']} | score {r['score']:.3f}]\n{r['text']}" for r in results
    )


@mcp.tool
def search_notes(question: str, k: int = 5) -> str:
    """Search the user's Obsidian vault (perso/études zones only) and return the most
    relevant excerpts, each headed by its note path. Answer from these excerpts and
    cite the paths."""
    index, rerank = engine()
    return format_results(search(index, question, max(1, min(k, MAX_K)), rerank))


if __name__ == "__main__":
    mcp.run()
