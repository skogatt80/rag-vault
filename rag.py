"""RAG over the Obsidian vault: Chroma + Ollama embeddings (bge-m3 or qwen3-embedding)."""

import argparse
import os
import re
import sys
import unicodedata
from pathlib import Path

VAULT = Path(r"C:\Users\mathy\SecondBrain")
CHROMA_DIR = Path(__file__).parent / "chroma_vault"
OLLAMA_URL = "http://localhost:11434"
DEFAULT_EMBED = "bge-m3"
LLM_MODEL = "qwen3:8b"
TOP_K = 5

# Pruned by path, never opened: private zone at the root, tool folders anywhere.
EXCLUDED_ROOT_DIRS = {"5 Local", "graphify-out", "copilot"}

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)
ZONE_LOCAL_RE = re.compile(
    r"^zone:\s*[\"']?local[\"']?\s*(?:#.*)?$", re.MULTILINE | re.IGNORECASE
)


def normalize(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold().strip()


def split_frontmatter(text: str) -> tuple[str, str]:
    text = text.lstrip("\ufeff")
    match = FRONTMATTER_RE.match(text)
    if not match:
        return "", text
    return match.group(1), text[match.end() :]


def is_zone_local(text: str) -> bool:
    frontmatter, _ = split_frontmatter(text)
    return bool(ZONE_LOCAL_RE.search(frontmatter))


def iter_vault_notes(vault: Path):
    """Yield (relative path, text) for every indexable note of the vault."""
    for root, dirs, files in os.walk(vault):
        at_root = Path(root) == vault
        dirs[:] = [
            d
            for d in dirs
            if not d.startswith(".") and not (at_root and d in EXCLUDED_ROOT_DIRS)
        ]
        for name in files:
            if not name.endswith(".md"):
                continue
            path = Path(root) / name
            text = path.read_text(encoding="utf-8", errors="replace")
            if is_zone_local(text):
                continue
            yield path.relative_to(vault), text


def load_documents(vault: Path = VAULT):
    from llama_index.core import Document

    docs = []
    for rel, text in iter_vault_notes(vault):
        _, body = split_frontmatter(text)
        if not body.strip():
            continue
        docs.append(
            Document(
                text=body,
                metadata={"note": rel.stem, "path": rel.as_posix()},
                excluded_embed_metadata_keys=["path"],
                excluded_llm_metadata_keys=["path"],
            )
        )
    return docs


def slug(model: str) -> str:
    return re.sub(r"[^a-zA-Z0-9.-]+", "-", model)


def embed_model(model: str):
    from llama_index.embeddings.ollama import OllamaEmbedding

    return OllamaEmbedding(model_name=model, base_url=OLLAMA_URL)


def chroma_collection(model: str, reset: bool = False):
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR / slug(model)),
        settings=Settings(anonymized_telemetry=False),
    )
    if reset and "vault" in [c.name for c in client.list_collections()]:
        client.delete_collection("vault")
    return client.get_or_create_collection("vault", metadata={"hnsw:space": "cosine"})


def build_index(model: str):
    from llama_index.core import StorageContext, VectorStoreIndex
    from llama_index.core.node_parser import SentenceSplitter
    from llama_index.vector_stores.chroma import ChromaVectorStore

    docs = load_documents()
    print(f"{len(docs)} notes to index with {model}")
    store = ChromaVectorStore(chroma_collection=chroma_collection(model, reset=True))
    return VectorStoreIndex.from_documents(
        docs,
        storage_context=StorageContext.from_defaults(vector_store=store),
        embed_model=embed_model(model),
        transformations=[SentenceSplitter(chunk_size=512, chunk_overlap=64)],
        show_progress=True,
    )


def load_index(model: str):
    from llama_index.core import VectorStoreIndex
    from llama_index.vector_stores.chroma import ChromaVectorStore

    store = ChromaVectorStore(chroma_collection=chroma_collection(model))
    return VectorStoreIndex.from_vector_store(store, embed_model=embed_model(model))


def retrieve(index, question: str, k: int = TOP_K) -> list[dict]:
    """Top-k distinct notes for a question, best first."""
    retriever = index.as_retriever(similarity_top_k=k * 4)
    notes: dict[str, dict] = {}
    for hit in retriever.retrieve(question):
        path = hit.node.metadata["path"]
        if path not in notes:
            notes[path] = {
                "note": hit.node.metadata["note"],
                "path": path,
                "score": hit.score,
            }
        if len(notes) == k:
            break
    return list(notes.values())


def ask(model: str, question: str) -> None:
    from llama_index.llms.ollama import Ollama

    index = load_index(model)
    llm = Ollama(
        model=LLM_MODEL,
        base_url=OLLAMA_URL,
        request_timeout=300,
        context_window=8192,
    )
    engine = index.as_query_engine(llm=llm, similarity_top_k=TOP_K)
    response = engine.query(question)
    print(response)
    print("\nSources :")
    for node in response.source_nodes:
        print(f"- {node.node.metadata['path']} ({node.score:.3f})")


def main(argv=None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["index", "ask"])
    parser.add_argument("question", nargs="?")
    parser.add_argument("--embed", default=DEFAULT_EMBED)
    args = parser.parse_args(argv)
    if args.command == "index":
        build_index(args.embed)
    elif not args.question:
        parser.error("ask needs a question")
    else:
        ask(args.embed, args.question)


if __name__ == "__main__":
    main()
