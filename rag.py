"""RAG over the Obsidian vault: Ollama embeddings (bge-m3 or qwen3-embedding) in Chroma or
Postgres/pgvector (hybrid dense + French full-text search), with optional CPU reranking."""

import argparse
import os
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).parent
VAULT = Path(os.environ.get("RAG_VAULT_DIR") or Path.home() / "SecondBrain")
# Public demo corpus shipped with the repo, so the evaluation can be reproduced.
DEMO_VAULT = ROOT / "demo_vault"
CORPORA = {"vault": VAULT, "demo": DEMO_VAULT}
CHROMA_DIR = ROOT / "chroma_vault"
# The private index (include_local) never shares storage with the public one: its own
# Chroma root, and its own Postgres schema on which the Postgres MCP role has no right.
CHROMA_PRIVATE_DIR = ROOT / "chroma_vault_local"
PRIVATE_SCHEMA = "private"
# 127.0.0.1, not "localhost": Windows tries IPv6 first there, and Ollama listens on IPv4 only,
# so each new connection waits about 2 s. Any other host receives the text of the notes.
OLLAMA_URL = os.environ.get("RAG_OLLAMA_URL") or "http://127.0.0.1:11434"
DEFAULT_EMBED = "bge-m3"
LLM_MODEL = "qwen3:8b"
TOP_K = 5
EMBED_DIM = 1024  # bge-m3 and qwen3-embedding:0.6b
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
PG_PARAMS = {
    "host": "127.0.0.1",
    "port": "5432",
    "database": "ragdb",
    "user": "postgres",
}

# Pruned by path, never opened: private zone at the root, tool folders anywhere.
PRIVATE_DIR = "5 Local"
EXCLUDED_ROOT_DIRS = {PRIVATE_DIR, "graphify-out", "copilot"}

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


def iter_vault_notes(vault: Path, include_local: bool = False):
    """Yield (relative path, text) for every indexable note of the vault.

    include_local keeps the private zone (5 Local and zone: local notes): only for an
    index that never leaves the machine (Jarvis), never for the MCP server.
    """
    excluded = (
        EXCLUDED_ROOT_DIRS - {PRIVATE_DIR} if include_local else EXCLUDED_ROOT_DIRS
    )
    for root, dirs, files in os.walk(vault):
        at_root = Path(root) == vault
        dirs[:] = [
            d for d in dirs if not d.startswith(".") and not (at_root and d in excluded)
        ]
        for name in files:
            if not name.endswith(".md"):
                continue
            path = Path(root) / name
            text = path.read_text(encoding="utf-8", errors="replace")
            if not include_local and is_zone_local(text):
                continue
            yield path.relative_to(vault), text


def load_documents(vault: Path = VAULT, include_local: bool = False):
    from llama_index.core import Document

    docs = []
    for rel, text in iter_vault_notes(vault, include_local):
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


def chroma_dir(model: str, include_local: bool = False, corpus: str = "vault") -> Path:
    if include_local:
        return CHROMA_PRIVATE_DIR / slug(model)
    return (CHROMA_DIR if corpus == "vault" else ROOT / f"chroma_{corpus}") / slug(
        model
    )


def chroma_collection(
    model: str, reset: bool = False, include_local: bool = False, corpus: str = "vault"
):
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(
        path=str(chroma_dir(model, include_local, corpus)),
        settings=Settings(anonymized_telemetry=False),
    )
    if reset and "vault" in [c.name for c in client.list_collections()]:
        client.delete_collection("vault")
    return client.get_or_create_collection("vault", metadata={"hnsw:space": "cosine"})


def pg_password() -> str:
    """Read from the environment only (uv run --env-file .env), never from the code."""
    password = os.environ.get("PG_RAG_PASSWORD")
    if not password:
        raise SystemExit(
            "PG_RAG_PASSWORD is not set: run with `uv run --env-file .env`"
        )
    return password


def pg_table(model: str, corpus: str = "vault") -> str:
    return f"{corpus}_" + re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


def pg_schema(include_local: bool = False) -> str:
    """No model name can reach the private schema: only include_local selects it."""
    return PRIVATE_SCHEMA if include_local else "public"


def pg_store(model: str, include_local: bool = False, corpus: str = "vault"):
    from llama_index.vector_stores.postgres import PGVectorStore

    return PGVectorStore.from_params(
        **PG_PARAMS,
        password=pg_password(),
        table_name=pg_table(model, corpus),
        schema_name=pg_schema(include_local),
        embed_dim=EMBED_DIM,
        hybrid_search=True,
        text_search_config="french",
    )


def vector_store(
    model: str,
    backend: str,
    reset: bool = False,
    include_local: bool = False,
    corpus: str = "vault",
):
    # The private storage belongs to the real vault: a demo index must never reset it.
    if include_local and corpus != "vault":
        raise ValueError("the private index exists for the vault corpus only")
    if backend == "pg":
        store = pg_store(model, include_local, corpus)
        if reset:
            store.clear()
        return store
    from llama_index.vector_stores.chroma import ChromaVectorStore

    return ChromaVectorStore(
        chroma_collection=chroma_collection(model, reset, include_local, corpus)
    )


def build_index(
    model: str,
    backend: str = "chroma",
    include_local: bool = False,
    corpus: str = "vault",
):
    from llama_index.core import StorageContext, VectorStoreIndex
    from llama_index.core.node_parser import SentenceSplitter

    docs = load_documents(CORPORA[corpus], include_local)
    print(f"{len(docs)} notes to index with {model} ({backend}, {corpus})")
    store = vector_store(model, backend, True, include_local, corpus)
    return VectorStoreIndex.from_documents(
        docs,
        storage_context=StorageContext.from_defaults(vector_store=store),
        embed_model=embed_model(model),
        transformations=[SentenceSplitter(chunk_size=512, chunk_overlap=64)],
        show_progress=True,
    )


def load_index(
    model: str,
    backend: str = "chroma",
    include_local: bool = False,
    corpus: str = "vault",
):
    from llama_index.core import VectorStoreIndex

    store = vector_store(model, backend, include_local=include_local, corpus=corpus)
    return VectorStoreIndex.from_vector_store(store, embed_model=embed_model(model))


def reranker(top_n: int):
    """Cross-encoder pinned to the CPU so the GPU stays free for the LLM."""
    from llama_index.core.postprocessor import SentenceTransformerRerank

    return SentenceTransformerRerank(model=RERANK_MODEL, top_n=top_n, device="cpu")


def search_kwargs(backend: str, k: int) -> dict:
    kwargs = {"similarity_top_k": k}
    if backend == "pg":
        kwargs |= {"vector_store_query_mode": "hybrid", "sparse_top_k": k}
    return kwargs


def retrieve(
    index, question: str, k: int = TOP_K, backend: str = "chroma", rerank=None
) -> list[dict]:
    """Top-k distinct notes for a question, best first.

    On pg, hybrid mode returns dense hits then full-text hits, unfused: only the
    reranker puts both lists on one scale.
    """
    retriever = index.as_retriever(**search_kwargs(backend, k * 4))
    hits = retriever.retrieve(question)
    if rerank is not None:
        hits = rerank.postprocess_nodes(hits, query_str=question)
    notes: dict[str, dict] = {}
    for hit in hits:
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


def ollama_llm(thinking: bool | None = None):
    from llama_index.llms.ollama import Ollama

    return Ollama(
        model=LLM_MODEL,
        base_url=OLLAMA_URL,
        request_timeout=300,
        context_window=8192,
        thinking=thinking,
    )


def query_engine(
    index, backend: str = "chroma", rerank: bool = False, llm=None, **kwargs
):
    """Answering engine over the index; extra kwargs go to as_query_engine."""
    if llm is None:
        llm = ollama_llm()
    if rerank:
        return index.as_query_engine(
            llm=llm,
            node_postprocessors=[reranker(TOP_K)],
            **search_kwargs(backend, TOP_K * 4),
            **kwargs,
        )
    return index.as_query_engine(llm=llm, **search_kwargs(backend, TOP_K), **kwargs)


def can_show(include_local: bool) -> bool:
    """Private answers print to a real terminal only, never to a pipe an agent reads."""
    return not include_local or sys.stdout.isatty()


def ask(
    model: str,
    question: str,
    backend: str = "chroma",
    rerank: bool = False,
    include_local: bool = False,
    corpus: str = "vault",
) -> None:
    if not can_show(include_local):
        raise SystemExit("--include-local answers only print to a terminal")
    index = load_index(model, backend, include_local, corpus)
    response = query_engine(index, backend, rerank).query(question)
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
    parser.add_argument("--backend", choices=["chroma", "pg"], default="chroma")
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument(
        "--include-local",
        action="store_true",
        help="separate index that also holds the private zone (Jarvis, local only)",
    )
    parser.add_argument(
        "--corpus",
        choices=sorted(CORPORA),
        default="vault",
        help="vault (RAG_VAULT_DIR, default ~/SecondBrain) or the public demo_vault/",
    )
    args = parser.parse_args(argv)
    if args.include_local and args.corpus != "vault":
        parser.error("--include-local only applies to the vault corpus")
    if args.command == "index":
        build_index(args.embed, args.backend, args.include_local, corpus=args.corpus)
    elif not args.question:
        parser.error("ask needs a question")
    else:
        ask(
            args.embed,
            args.question,
            args.backend,
            args.rerank,
            args.include_local,
            corpus=args.corpus,
        )


if __name__ == "__main__":
    main()
