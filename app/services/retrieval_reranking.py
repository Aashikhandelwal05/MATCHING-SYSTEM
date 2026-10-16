"""Bounded semantic retrieval followed by deterministic constraint reranking."""
from __future__ import annotations

import os
import threading
from typing import Any

import numpy as np

_cross_encoder: Any | None = None
_cross_encoder_checked = False
_cross_encoder_lock = threading.Lock()


def _get_cross_encoder() -> Any | None:
    """Load a local cross encoder once; never attempt a network download."""
    global _cross_encoder, _cross_encoder_checked
    if os.getenv("CROSS_ENCODER_ENABLED", "true").strip().lower() not in {"1", "true", "yes", "on"}:
        return None
    if _cross_encoder_checked:
        return _cross_encoder
    with _cross_encoder_lock:
        if _cross_encoder_checked:
            return _cross_encoder
        try:
            from huggingface_hub import snapshot_download
            from sentence_transformers import CrossEncoder
            model_name = os.getenv("CROSS_ENCODER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
            # Resolve the snapshot explicitly in offline mode. Passing
            # local_files_only only to the underlying transformers loaders can
            # still trigger a Hub metadata HEAD request in some versions.
            local_model_path = snapshot_download(model_name, local_files_only=True)
            _cross_encoder = CrossEncoder(
                local_model_path,
                automodel_args={"local_files_only": True},
                tokenizer_args={"local_files_only": True},
            )
        except Exception:
            _cross_encoder = None
        _cross_encoder_checked = True
    return _cross_encoder


def sigmoid(values: np.ndarray | list[float]) -> np.ndarray:
    values = np.asarray(values, dtype=np.float32)
    return 1.0 / (1.0 + np.exp(-np.clip(values, -30, 30)))


def rerank_semantics(query: str, texts: list[str], bi_scores: list[float]) -> list[float]:
    """Cross-rerank a small candidate set, falling back to cosine scores."""
    model = _get_cross_encoder()
    if model is None or not texts:
        return [float(np.clip(score, 0.0, 1.0)) for score in bi_scores]
    try:
        logits = model.predict([(query, text) for text in texts], show_progress_bar=False)
        scores = sigmoid(logits).reshape(-1)
        if len(scores) == len(texts) and np.all(np.isfinite(scores)):
            return scores.astype(float).tolist()
    except Exception:
        pass
    return [float(np.clip(score, 0.0, 1.0)) for score in bi_scores]


def service_constraint_score(service: Any, city: str | None, budget: float | None,
                             duration: float | None) -> tuple[float, str, list[str]]:
    """Return soft service-constraint score, tier, and concise explanations."""
    score = 1.0
    notes: list[str] = []
    exact = True
    if city:
        same_city = service.city.strip().casefold() == city.strip().casefold()
        if not same_city:
            exact = False
            score -= 0.35
            notes.append(f"Different city ({service.city}; requested {city})")
        else:
            notes.append("City matches")
    if budget is not None:
        cost = service.price * duration if service.price_type == "hourly" and duration else service.price
        if cost > budget:
            exact = False
            over_ratio = (cost - budget) / budget
            penalty = 0.20 if over_ratio <= 0.25 else min(0.45, 0.20 + (over_ratio - 0.25) * 0.50)
            score -= penalty
            notes.append(f"{over_ratio:.0%} over budget")
        else:
            notes.append("Within budget")
    if duration is not None and (duration < (service.min_duration_hours or 0)
                                 or duration > (service.max_duration_hours or float("inf"))):
        exact = False
        score -= 0.15
        notes.append("Duration is outside the listed range")
    if not service.available:
        exact = False
        score -= 0.15
        notes.append("Currently unavailable")
    return max(0.0, min(1.0, score)), ("exact" if exact else "relaxed"), notes


def product_spec_score(specs: dict[str, Any], requested: dict[str, Any]) -> tuple[float, list[str], list[str]]:
    from app.services.product_matching import feature_is_met
    if not requested:
        return 1.0, [], []
    matched = [key for key, wanted in requested.items() if feature_is_met(key, wanted, specs.get(key))]
    missing = [key for key in requested if key not in matched]
    return len(matched) / len(requested), matched, missing


def compose_score(semantic: float, constraint: float, admin: float = 0.5) -> float:
    return 100.0 * (0.55 * semantic + 0.35 * constraint + 0.10 * admin)
