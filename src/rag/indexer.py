from __future__ import annotations

import os
from pathlib import Path

import faiss
from llama_index.core import (
    SimpleDirectoryReader,
    StorageContext,
    VectorStoreIndex,
    Settings,
    load_index_from_storage,
)
from llama_index.vector_stores.faiss import FaissVectorStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding


def _get_embed_model(model_name: str, device: str = "cuda") -> HuggingFaceEmbedding:
    return HuggingFaceEmbedding(model_name=model_name, device=device)


def build_index(data_dir: str, index_dir: str, embed_model_name: str, embed_device: str = "cuda") -> None:
    """Read documents from data_dir, build a FAISS index, persist to index_dir."""
    data_path = Path(data_dir)
    if not data_path.exists() or not any(data_path.iterdir()):
        raise FileNotFoundError(
            f"Data directory '{data_dir}' is empty or does not exist. "
            "Place .txt / .md / .pdf files there first."
        )

    embed_model = _get_embed_model(embed_model_name, device=embed_device)
    Settings.embed_model = embed_model
    Settings.llm = None  # we handle LLM separately

    documents = SimpleDirectoryReader(str(data_path)).load_data()
    print(f"  Loaded {len(documents)} document chunk(s) from {data_dir}")

    dimension = 384  # all-MiniLM-L6-v2
    faiss_index = faiss.IndexFlatL2(dimension)
    vector_store = FaissVectorStore(faiss_index=faiss_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex.from_documents(
        documents,
        storage_context=storage_context,
        show_progress=True,
    )

    os.makedirs(index_dir, exist_ok=True)
    index.storage_context.persist(persist_dir=index_dir)
    print(f"  Index persisted to {index_dir}")


def load_index(index_dir: str, embed_model_name: str, embed_device: str = "cuda") -> VectorStoreIndex:
    """Load a previously-built FAISS index from disk."""
    embed_model = _get_embed_model(embed_model_name, device=embed_device)
    Settings.embed_model = embed_model
    Settings.llm = None

    vector_store = FaissVectorStore.from_persist_dir(index_dir)
    storage_context = StorageContext.from_defaults(
        vector_store=vector_store,
        persist_dir=index_dir,
    )
    return load_index_from_storage(storage_context=storage_context)
