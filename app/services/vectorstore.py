"""
Per-KB FAISS vector store. Each knowledge base gets its own isolated
FAISS index stored under <base_dir>/<vector_collection_name>/.
"""

import threading
from pathlib import Path
from typing import List, Optional

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStoreRetriever

from app.config import settings
from app.services.embeddings import get_embeddings

_locks: dict[str, threading.Lock] = {}


def _get_lock(collection: str) -> threading.Lock:
    if collection not in _locks:
        _locks[collection] = threading.Lock()
    return _locks[collection]


def _index_path(collection: str) -> Path:
    return Path(settings.faiss_index_dir) / collection / "index"


def load_index(collection: str) -> Optional[FAISS]:
    path = _index_path(collection)
    if path.exists():
        return FAISS.load_local(
            str(path), get_embeddings(), allow_dangerous_deserialization=True
        )
    return None


def _save_index(collection: str, store: FAISS):
    _index_path(collection).parent.mkdir(parents=True, exist_ok=True)
    store.save_local(str(_index_path(collection)))


def add_documents(chunks: List[Document], collection: str) -> int:
    if not chunks:
        return 0
    lock = _get_lock(collection)
    with lock:
        store = load_index(collection)
        if store is None:
            store = FAISS.from_documents(chunks, get_embeddings())
        else:
            store.add_documents(chunks)
        _save_index(collection, store)
    return len(chunks)


def get_retriever(collection: str, k: int | None = None) -> VectorStoreRetriever:
    store = load_index(collection)
    if store is None:
        raise ValueError(f"No vector store found for collection '{collection}'. Upload documents first.")
    return store.as_retriever(search_kwargs={"k": k or settings.top_k})


def count_documents(collection: str) -> int:
    try:
        store = load_index(collection)
        if store is None:
            return 0
        return store.index.ntotal
    except Exception:
        return -1


def collection_exists(collection: str) -> bool:
    return _index_path(collection).exists()


def delete_collection(collection: str) -> bool:
    """Remove a KB's FAISS index directory from disk."""
    import shutil
    dir_path = _index_path(collection).parent
    if dir_path.exists():
        shutil.rmtree(dir_path, ignore_errors=True)
        return True
    return False
