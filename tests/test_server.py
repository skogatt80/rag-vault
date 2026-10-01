import asyncio

from fastmcp import Client
from llama_index.core.schema import NodeWithScore, TextNode

import server


def hit(path: str, text: str, score: float) -> NodeWithScore:
    return NodeWithScore(node=TextNode(text=text, metadata={"path": path}), score=score)


class FakeIndex:
    def __init__(self, hits):
        self.hits = hits
        self.kwargs = None

    def as_retriever(self, **kwargs):
        self.kwargs = kwargs
        return self

    def retrieve(self, question):
        return self.hits


def test_search_dedupes_notes_and_drops_private_zone():
    index = FakeIndex(
        [
            hit("5 Local/secret.md", "private", 0.99),
            hit("3 Resources/a.md", "best a", 0.9),
            hit("3 Resources/a.md", "second a", 0.8),
            hit("0 Inbox/b.md", "b", 0.7),
            hit("1 Projects/c.md", "c", 0.6),
        ]
    )
    results = server.search(index, "q", k=2)
    assert [r["path"] for r in results] == ["3 Resources/a.md", "0 Inbox/b.md"]
    assert results[0]["text"] == "best a"
    assert index.kwargs["similarity_top_k"] == 8


def test_search_truncates_excerpts():
    index = FakeIndex([hit("a.md", "x" * 5000, 0.5)])
    assert len(server.search(index, "q", k=1)[0]["text"]) == server.EXCERPT_CHARS


def test_format_results():
    assert server.format_results([]) == "Aucune note pertinente."
    text = server.format_results([{"path": "a.md", "score": 0.5, "text": "hello"}])
    assert text == "[source: a.md | score 0.500]\nhello"


def test_engine_never_loads_the_private_index(monkeypatch):
    calls = []
    monkeypatch.setattr(
        server.rag, "load_index", lambda *a, **kw: calls.append((a, kw))
    )
    server.engine.__wrapped__()
    assert calls == [((server.rag.DEFAULT_EMBED, server.BACKEND), {})]


def test_tool_is_registered():
    async def names():
        async with Client(server.mcp) as client:
            return [t.name for t in await client.list_tools()]

    assert asyncio.run(names()) == ["search_notes"]
