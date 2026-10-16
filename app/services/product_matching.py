"""Product-only feature matching; deliberately independent of service rules."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.product_models import Product
from app.services.embedding import EmbeddingBackend
from app.services.spec_service import parse_specs
from app.services.spec_service import normalize_requested_specs, required_spec_satisfied, spec_reason
from app.services.vector_store import VectorStore


@dataclass(frozen=True)
class ProductWeights:
    feature: float
    similarity: float
    price: float

    @classmethod
    def from_env(cls) -> "ProductWeights":
        weights = cls(
            float(os.getenv("PRODUCT_W_FEATURE", "0.60")),
            float(os.getenv("PRODUCT_W_SIMILARITY", "0.30")),
            float(os.getenv("PRODUCT_W_PRICE", "0.10")),
        )
        if any(w < 0 for w in (weights.feature, weights.similarity, weights.price)) or abs(sum((weights.feature, weights.similarity, weights.price)) - 1.0) > 1e-9:
            raise ValueError("PRODUCT_W_FEATURE, PRODUCT_W_SIMILARITY and PRODUCT_W_PRICE must be non-negative and sum to 1.0")
        return weights


def detect_product_category(text: str) -> str | None:
    low = text.lower()
    categories = (
        (r"\b(laptop|notebook|macbook)\b", "laptop"),
        (r"\b(phone|smartphone|mobile|iphone|android)\b", "mobile"),
        (r"\b(camera|dslr|mirrorless|action camera)\b", "Cameras"),
        (r"\b(appliance|washer|washing machine|refrigerator|fridge|microwave|dishwasher|air purifier|vacuum|oven)\b", "Home Appliances"),
        (r"\b(furniture|sofa|chair|table|desk|bed|wardrobe|bookshelf|recliner)\b", "Furniture"),
        (r"\b(treadmill|dumbbell|exercise bike|yoga mat|kettlebell|resistance bands|gym bench|skipping rope|foam roller|elliptical)\b", "Fitness Equipment"),
        (r"\b(book|paperback|hardcover|stationery|notebook|gel pen|journal|sketchbook|planner)\b", "Books & Stationery"),
        (r"\b(cooker|kitchenware|cookware|pan|pot|bottle|mixer grinder|cooktop|kettle)\b", "Kitchenware"),
    )
    for pattern, category in categories:
        if re.search(pattern, low):
            return category
    return None


def feature_is_met(key: str, wanted: Any, actual: Any) -> bool:
    if actual is None:
        return False
    if isinstance(wanted, bool):
        return isinstance(actual, bool) and actual is wanted
    if isinstance(wanted, (int, float)) and not isinstance(wanted, bool):
        return isinstance(actual, (int, float)) and not isinstance(actual, bool) and float(actual) >= float(wanted)
    actual_text, wanted_text = str(actual).strip().casefold(), str(wanted).strip().casefold()
    if key == "processor":
        # The parser emits short CPU families (i5, ryzen7, m2), while catalog
        # features may spell them as "Intel Core i5" or "Ryzen 7".
        compact_wanted = re.sub(r"\s+", "", wanted_text)
        if compact_wanted in {"i3", "i5", "i7", "ryzen3", "ryzen5", "ryzen7", "m1", "m2", "m3"}:
            return compact_wanted in re.sub(r"\s+", "", actual_text)
        return actual_text == wanted_text
    return actual_text == wanted_text


def _product_text(product: Product) -> str:
    features = ", ".join(f"{key}: {value}" for key, value in product.specs.items())
    return f"{product.name}. {product.category}. {product.description}. {features}"


def match_products(
    requirement: str,
    max_price: float | None,
    products: list[Product],
    backend: EmbeddingBackend,
    requested_specs: dict[str, Any] | None = None,
    required_specs: list[str] | None = None,
    vector_store: VectorStore | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any] | None]:
    """Return parsed features, ordered result objects, and recommendation."""
    parsed, required = normalize_requested_specs(requested_specs, required_specs, requirement)
    category = detect_product_category(requirement)
    # Category matching is a product-only narrowing step; unknown categories
    # deliberately compare against the full product catalog.
    pool = [p for p in products if (not category or p.category == category) and (max_price is None or p.price <= max_price)
            and all(required_spec_satisfied(k, parsed[k], p.specs.get(k)) for k in required)]
    if not pool:
        return parsed, [], None

    if vector_store is not None:
        query = backend.embed([requirement])[0]
        sim_by_id = dict(vector_store.similarity(query, "product"))
        similarities = np.asarray([sim_by_id.get(p.id, 0.0) for p in pool], dtype=np.float32)
    else:
        vectors = backend.embed([requirement, *(_product_text(p) for p in pool)])
        similarities = np.clip(vectors[1:] @ vectors[0], 0.0, 1.0)
    base = ProductWeights.from_env()
    feature_weight = base.feature + (base.price if max_price is None else 0.0)
    price_weight = base.price if max_price is not None else 0.0

    ranked: list[dict[str, Any]] = []
    for product, similarity in zip(pool, similarities):
        matches = [{"spec": key, "wanted": value, "actual": product.specs.get(key),
                    "score": 1.0 if feature_is_met(key, value, product.specs.get(key)) else 0.0}
                   for key, value in parsed.items()]
        matched = [row["spec"] for row in matches if row["score"] == 1.0]
        missing = [key for key in parsed if key not in matched]
        feature_score = sum(row["score"] for row in matches) / len(matches) if matches else 0.0
        price_score = max(0.0, min(1.0, 1.0 - product.price / max_price)) if max_price else 0.0
        score = 100.0 * (feature_weight * feature_score + base.similarity * float(similarity) + price_weight * price_score)
        reasons: list[str] = []
        reasons.extend(spec_reason(row) for row in matches[:2])
        if missing and len(reasons) < 3:
            reasons.append(f"Missing {missing[0].replace('_', ' ')}")
        if max_price is not None and len(reasons) < 3:
            reasons.append(f"Within your maximum price of ₹{max_price:,.0f}")
        if not reasons:
            reasons = [f"Matches the {category or 'product'} category", "Ranked by product features and text similarity"]
        elif len(reasons) < 2:
            reasons.append("Text is similar to your product request")
        ranked.append({
            "score": round(score, 2), "product": product, "matched_features": matched,
            "missing_features": missing, "reasons": reasons[:3],
        })

    ranked.sort(key=lambda row: (row["score"], len(row["matched_features"]), -row["product"].price), reverse=True)
    results = [
        {"rank": index, "score": row["score"], "name": row["product"].name,
         "brand": row["product"].brand, "category": row["product"].category,
         "price": row["product"].price,
         "matched_features": row["matched_features"], "missing_features": row["missing_features"],
         "reasons": row["reasons"], "specs": row["product"].specs,
         "spec_matches": [{"spec": key, "wanted": parsed[key], "actual": row["product"].specs.get(key),
                           "score": 1.0 if feature_is_met(key, parsed[key], row["product"].specs.get(key)) else 0.0} for key in parsed],
         "parsed_specs": parsed, "item_type": "product"}
        for index, row in enumerate(ranked, 1)
    ]
    best = ranked[0]
    meets = not best["missing_features"]
    why = "it meets all requested features" if meets else f"it matches {len(best['matched_features'])} of {len(parsed)} requested features"
    recommendation = {"name": best["product"].name, "brand": best["product"].brand,
                      "price": best["product"].price,
                      "reason": f"Recommended because {why} and ranked highest for your request."}
    return parsed, results, recommendation
