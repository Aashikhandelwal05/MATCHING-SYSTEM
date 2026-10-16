"""Product specification parsing, scoring, and display helpers."""
from __future__ import annotations

import re
from typing import Any

SPEC_KEYS = {
    "ram_gb", "storage_gb", "storage_type", "screen_inches", "processor", "gpu",
    "battery_hours", "weight_kg", "os", "battery_mah", "camera_mp", "five_g",
    "type", "megapixels", "video", "lens_mount", "capacity", "capacity_litres",
    "energy_rating_stars", "power_watts", "capacity_unit", "material", "seats", "color",
    "max_user_weight_kg", "foldable", "induction_compatible", "format", "pages", "brand",
}
DISPLAY = {
    "ram_gb": "RAM", "storage_gb": "storage", "storage_type": "storage",
    "screen_inches": "screen", "processor": "processor", "gpu": "graphics",
    "battery_hours": "battery", "weight_kg": "weight", "os": "OS",
    "battery_mah": "battery", "camera_mp": "camera", "five_g": "5G",
    "megapixels": "camera", "video": "video", "lens_mount": "lens mount",
    "capacity": "capacity", "capacity_litres": "capacity", "energy_rating_stars": "rating",
    "capacity_unit": "capacity unit", "power_watts": "power", "material": "material",
    "seats": "seats", "color": "color", "max_user_weight_kg": "max user weight",
    "foldable": "foldable", "induction_compatible": "induction compatible",
    "format": "format", "pages": "pages", "brand": "brand",
}
NUMERIC = {"ram_gb", "storage_gb", "screen_inches", "battery_hours", "weight_kg", "battery_mah", "camera_mp", "megapixels", "capacity", "capacity_litres", "energy_rating_stars", "power_watts", "seats", "max_user_weight_kg", "pages"}
INTEGER_NUMERIC = {"ram_gb", "storage_gb", "battery_mah", "camera_mp", "megapixels", "capacity", "capacity_litres", "energy_rating_stars", "power_watts", "seats", "max_user_weight_kg", "pages"}


def parse_specs(text: str) -> tuple[dict[str, Any], list[str]]:
    low = text.lower()
    found: dict[str, Any] = {}
    patterns = [
        ("ram_gb", r"(?P<n>\d+)\s*gb\s*(?:ram|memory)|(?P<n2>\d+)\s*gb(?!\s*(?:ssd|hdd|storage))\b"),
        ("storage_gb", r"(?P<n>\d+)\s*gb\s*(?:ssd|hdd|storage)|(?P<tb>\d+(?:\.\d+)?)\s*tb\b"),
        ("screen_inches", r"(?P<n>\d+(?:\.\d+)?)\s*(?:inch(?:es)?|\")"),
        ("processor", r"\b(i[357]|ryzen\s*[57]|m[123])\b"),
        ("five_g", r"\b(5g)\b"), ("video", r"\b(4k|1080p)\b"),
        ("battery_mah", r"(?P<n>\d+)\s*mah\b"), ("camera_mp", r"(?P<n>\d+)\s*mp\b"),
        ("energy_rating_stars", r"(?P<n>[1-5])\s*(?:star|stars)\b"),
        ("capacity", r"(?P<n>\d+(?:\.\d+)?)\s*(?P<unit>kg|litres?|l)\b"),
    ]
    for key, pattern in patterns:
        matches = list(re.finditer(pattern, low))
        m = matches[-1] if matches else None
        if not m: continue
        if key == "processor": found[key] = m.group(1).replace(" ", "")
        elif key == "five_g": found[key] = True
        elif key == "video": found[key] = m.group(1)
        elif key == "storage_gb" and m.groupdict().get("tb"):
            found[key] = int(float(m.group("tb")) * 1024)
        else:
            value = m.groupdict().get("n") or m.groupdict().get("n2")
            if value is not None:
                number = float(value)
                found[key] = int(number) if number.is_integer() else number
                if key == "capacity":
                    found["capacity_unit"] = "kg" if m.group("unit").startswith("kg") else "litres"
    for key, pattern in (("storage_type", r"\b(ssd|hdd)\b"), ("gpu", r"\b(dedicated graphics|integrated graphics|dedicated|integrated)\b")):
        m = re.search(pattern, low)
        if m: found[key] = m.group(1)
    required: list[str] = []
    for key, value in found.items():
        label = DISPLAY[key].split()[0]
        match = re.search(rf"(?:at least|minimum|must have)\s+(?:\d+(?:\.\d+)?\s*)?(?:gb\s*)?{re.escape(label)}", low)
        if match or re.search(r"(?:at least|minimum|must have)\s+.{0,28}" + re.escape(str(value).lower()), low):
            required.append(key)
    return found, required


def normalize_requested_specs(specs: dict[str, Any] | None, required: list[str] | None, text: str) -> tuple[dict[str, Any], list[str]]:
    if specs is None:
        parsed, parsed_required = parse_specs(text)
    else:
        parsed = {}
        for key, value in specs.items():
            if key not in SPEC_KEYS: continue
            if isinstance(value, bool):
                if key not in {"five_g", "foldable", "induction_compatible"}: raise ValueError(f"Invalid value for spec {key}")
            elif key in NUMERIC:
                if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0: raise ValueError(f"Invalid value for spec {key}")
                if key in INTEGER_NUMERIC and not float(value).is_integer(): raise ValueError(f"Invalid value for spec {key}; expected a whole number")
            elif not isinstance(value, str) or not value.strip(): raise ValueError(f"Invalid value for spec {key}")
            parsed[key] = value
        parsed_required = []
    required_keys = [k for k in (required or parsed_required) if k in parsed]
    return parsed, required_keys


def spec_score(spec: str, wanted: Any, actual: Any) -> float:
    if actual is None: return 0.0
    if spec == "screen_inches":
        difference = abs(float(actual) - float(wanted))
        return 1.0 if difference <= .5 else .5 if difference <= 1.5 else 0.0
    if spec in NUMERIC:
        req, got = float(wanted), float(actual)
        if got >= req: return .8 if got > 2 * req else 1.0
        return max(0.0, got / req)
    got, req = str(actual).lower(), str(wanted).lower()
    if spec == "processor" and re.fullmatch(r"i[357]", req):
        return 1.0 if re.search(rf"\bi[357]\b", got) and req in got else 0.0
    return 1.0 if got == req or (spec == "processor" and req in got) else 0.0


def score_specs(actual: dict[str, Any] | None, requested: dict[str, Any]) -> tuple[float, list[dict[str, Any]]]:
    actual = actual or {}
    matches = [{"spec": key, "wanted": wanted, "actual": actual.get(key), "score": spec_score(key, wanted, actual.get(key))} for key, wanted in requested.items()]
    return (sum(m["score"] for m in matches) / len(matches) if matches else 0.0), matches


def required_spec_satisfied(spec: str, wanted: Any, actual: Any) -> bool:
    if actual is None:
        return False
    if spec in NUMERIC:
        return float(actual) >= float(wanted)
    if spec == "screen_inches":
        return abs(float(actual) - float(wanted)) <= 0.5
    return spec_score(spec, wanted, actual) == 1.0


def spec_reason(match: dict[str, Any]) -> str:
    key, wanted, actual = match["spec"], match["wanted"], match["actual"]
    actual_text = _reason_value(key, actual) if actual is not None else "not specified"
    wanted_text = _reason_value(key, wanted)
    return f"{actual_text} {DISPLAY.get(key, key)} (you asked for {wanted_text})"


def _reason_value(key: str, value: Any) -> str:
    units = {
        "ram_gb": "GB", "storage_gb": "GB", "screen_inches": "inch",
        "battery_mah": "mAh", "camera_mp": "MP", "megapixels": "MP",
        "energy_rating_stars": "star", "battery_hours": "hours",
        "weight_kg": "kg", "max_user_weight_kg": "kg", "power_watts": "W",
        "capacity_litres": "L", "pages": "pages",
    }
    return f"{value} {units[key]}" if key in units else str(value)


def specs_text(specs: dict[str, Any] | None) -> str:
    embedding_labels = {
        "ram_gb":"GB RAM", "storage_gb":"GB storage", "screen_inches":"inch screen",
        "storage_type":"storage", "processor":"processor", "gpu":"graphics",
        "battery_hours":"hours battery", "weight_kg":"kg weight", "battery_mah":"mAh battery",
        "camera_mp":"MP camera", "megapixels":"MP", "energy_rating_stars":"star rating",
        "power_watts":"watts", "capacity":"capacity", "capacity_unit":"capacity unit",
        "capacity_litres":"litres capacity", "five_g":"5G", "video":"video",
        "material":"material", "seats":"seats", "color":"color", "type":"type",
        "pages":"pages", "format":"format", "brand":"brand", "os":"OS",
    }
    return ", ".join(f"{v} {embedding_labels.get(k, k)}" for k, v in (specs or {}).items())
