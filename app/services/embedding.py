"""Embedding backends.

EmbeddingBackend  – abstract interface
SentenceTransformerBackend – real model (loads all-MiniLM-L6-v2 once at startup)
DummyBackend – deterministic, hash-based, offline (used in tests)
"""
from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod

import numpy as np

_DIM = 384  # all-MiniLM-L6-v2 output dimension


class EmbeddingBackend(ABC):
    """Embed a batch of texts into L2-normalised float32 vectors."""

    @abstractmethod
    def embed(self, texts: list[str]) -> np.ndarray:
        """Return (N, DIM) float32 array of L2-normalised vectors."""

    @property
    @abstractmethod
    def model_version(self) -> str:
        """Short identifier stored with each embedding row."""


class SentenceTransformerBackend(EmbeddingBackend):
    """Wraps sentence-transformers all-MiniLM-L6-v2."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer
        self._model = SentenceTransformer(model_name)
        self._model_name = model_name

    def embed(self, texts: list[str]) -> np.ndarray:
        vecs = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.array(vecs, dtype=np.float32)

    @property
    def model_version(self) -> str:
        return self._model_name


class DummyBackend(EmbeddingBackend):
    """Deterministic hash-based embeddings – no internet or GPU needed.

    Each text token contributes to a specific dimension via MD5 hashing.
    Texts sharing words will have higher cosine similarity than random.
    """

    def embed(self, texts: list[str]) -> np.ndarray:
        result = np.zeros((len(texts), _DIM), dtype=np.float32)
        for i, text in enumerate(texts):
            vec = np.zeros(_DIM, dtype=np.float32)
            tokens = text.lower().split()
            if not tokens:
                tokens = ["__empty__"]
            for token in tokens:
                digest = hashlib.md5(token.encode()).digest()
                # Use first 8 bytes to determine two dimensions and a weight
                dim1 = int.from_bytes(digest[0:2], "little") % _DIM
                dim2 = int.from_bytes(digest[2:4], "little") % _DIM
                weight = (int.from_bytes(digest[4:8], "little") / 0xFFFFFFFF) + 0.1
                vec[dim1] += weight
                vec[dim2] += weight * 0.5
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec /= norm
            result[i] = vec
        return result

    @property
    def model_version(self) -> str:
        return "dummy-v1"


def get_backend(name: str, model_name: str = "all-MiniLM-L6-v2") -> EmbeddingBackend:
    """Factory: return the appropriate backend based on the env setting."""
    if name == "sentence_transformers":
        return SentenceTransformerBackend(model_name)
    elif name == "dummy":
        return DummyBackend()
    else:
        raise ValueError(f"Unknown EMBEDDING_BACKEND '{name}'. Choose 'sentence_transformers' or 'dummy'.")
