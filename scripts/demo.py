"""demo.py – sends match requests to the API and prints a ranked results table.

Usage examples:
    # Run sample request 1 (default)
    python scripts/demo.py

    # Run sample request 3 from data/sample_requests.json
    python scripts/demo.py --sample 3

    # Run all sample requests
    python scripts/demo.py --all

    # Run a custom request
    python scripts/demo.py --service-needed "plumber for leak" --city Jaipur --budget 3000

    # Custom request with optional duration and row limit
    python scripts/demo.py --service-needed "yoga trainer" --city Mumbai --budget 2000 --duration 1.5 --limit 5

    # Show ineligible results too
    python scripts/demo.py --sample 2 --include-ineligible

    # Point at a different server
    python scripts/demo.py --base-url http://localhost:9000 --sample 1
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

try:
    import httpx
except ImportError:
    print("Install httpx: pip install httpx")
    sys.exit(1)

DATA_FILE = Path(__file__).parent.parent / "data" / "sample_requests.json"
ENV_FILE = Path(__file__).parent.parent / ".env"

# ── Column widths ────────────────────────────────────────────────────────────
_W_RANK = 4
_W_SCORE = 6
_W_NAME = 28
_W_CAT = 20
_W_TYPE = 9
_W_SPECS = 42
_W_CITY = 12
_W_COST = 10
_W_WHY = 60


# ---------------------------------------------------------------------------
# Pure formatting function (no I/O, no network)
# ---------------------------------------------------------------------------

def format_results_table(request: dict, response: dict, max_rows: int = 10) -> str:
    """Return a formatted string representing the match results.

    Parameters
    ----------
    request:
        The dict that was POSTed to /api/v1/match (keys: service_needed, city,
        duration_hours [optional], budget, ...).
    response:
        The JSON response dict returned by the API (keys: count, message,
        results, ...).
    max_rows:
        Maximum number of result rows to include; a "... and N more" trailer is
        added when the total exceeds this value.

    Returns
    -------
    str
        Multi-line formatted text ready to be printed.
    """
    lines: list[str] = []

    # -- Header line ----------------------------------------------------------
    service_needed = request.get("service_needed", "")
    city = request.get("city", "")
    budget = request.get("budget", "")
    duration = request.get("duration_hours")

    header_parts = [f"Request: {service_needed}", f"{city}"]
    if duration is not None:
        header_parts.append(f"{duration} hrs")
    header_parts.append(f"budget {budget}")
    lines.append(" | ".join(header_parts))

    # -- Count line -----------------------------------------------------------
    count = response.get("count", 0)
    message = response.get("message", "")
    results = response.get("results", [])

    if count == 0:
        lines.append("Results: 0")
        lines.append(message)
        return "\n".join(lines)

    lines.append(f"Results: {response.get('returned', len(results))}")

    # -- Table header ---------------------------------------------------------
    sep = (
        f"{'-' * _W_RANK}-"
        f"{'-' * _W_SCORE}-"
        f"{'-' * _W_NAME}-"
        f"{'-' * _W_CAT}-"
        f"{'-' * _W_TYPE}-"
        f"{'-' * _W_SPECS}-"
        f"{'-' * _W_CITY}-"
        f"{'-' * _W_COST}-"
        f"{'-' * _W_WHY}"
    )
    header = (
        f"{'Rank':<{_W_RANK}} "
        f"{'Score':>{_W_SCORE}} "
        f"{'Name':<{_W_NAME}} "
        f"{'Category':<{_W_CAT}} "
        f"{'Type':<{_W_TYPE}} "
        f"{'Key specs':<{_W_SPECS}} "
        f"{'City':<{_W_CITY}} "
        f"{'Cost':>{_W_COST}} "
        f"{'Why':<{_W_WHY}}"
    )
    lines.append(sep)
    lines.append(header)
    lines.append(sep)

    # -- Rows -----------------------------------------------------------------
    shown = results[:max_rows]
    for item in shown:
        rank = item.get("rank", "")
        score = item.get("score", 0.0)
        name = item.get("name", "")
        category = item.get("category", "")
        item_type = item.get("item_type", "")
        specs = item.get("specs", {}) or {}
        requested_keys = list((item.get("parsed_specs") or request.get("specs") or {}).keys())
        key_order = requested_keys + [key for key in specs if key != "brand" and key not in requested_keys]
        key_parts = [_short_spec(k, specs[k]) for k in key_order if k in specs][:3]
        key_specs = ", ".join(key_parts) if item_type == "product" else ""
        if len(key_specs) > 40:
            key_specs = key_specs[:37] + "..."
        item_city = item.get("city", "")
        total_cost = item.get("total_cost", item.get("price", 0.0))
        reasons = item.get("reasons", [])
        why = reasons[0] if reasons else ""

        # Truncate to keep columns aligned
        if len(name) > _W_NAME:
            name = name[: _W_NAME - 1] + "..."
        if len(why) > _W_WHY:
            why = why[: _W_WHY - 1] + "..."

        row = (
            f"{rank:<{_W_RANK}} "
            f"{score:>{_W_SCORE}.2f} "
            f"{name:<{_W_NAME}} "
            f"{category:<{_W_CAT}} "
            f"{item_type:<{_W_TYPE}} "
            f"{key_specs:<{_W_SPECS}} "
            f"{item_city:<{_W_CITY}} "
            f"{total_cost:>{_W_COST}.0f} "
            f"{why:<{_W_WHY}}"
        )
        lines.append(row)

    lines.append(sep)

    # -- Trailer --------------------------------------------------------------
    remaining = len(results) - max_rows
    if remaining > 0:
        lines.append(f"... and {remaining} more")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# API key resolution
# ---------------------------------------------------------------------------

def _load_env_file(path: Path) -> dict[str, str]:
    """Parse a simple KEY=VALUE .env file; ignore comments and blank lines."""
    env: dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    return env


def _parse_cli_specs(raw: str) -> dict:
    parsed = {}
    for pair in raw.split(","):
        if "=" not in pair:
            raise ValueError(f"Expected key=value in --specs: {pair}")
        key, value = (part.strip() for part in pair.split("=", 1))
        if value.lower() in ("true", "false"):
            parsed[key] = value.lower() == "true"
        else:
            try:
                number = float(value)
                parsed[key] = int(number) if number.is_integer() else number
            except ValueError:
                parsed[key] = value
    return parsed


def _short_spec(key: str, value: object) -> str:
    if key == "ram_gb": return f"RAM {value}GB"
    if key == "storage_gb": return f"Storage {value}GB"
    if key == "screen_inches": return f"Screen {value}\""
    if key == "processor": return f"CPU {value}"
    if key == "battery_mah": return f"Battery {value}mAh"
    if key in ("camera_mp", "megapixels"): return f"Camera {value}MP"
    if key == "five_g": return "5G" if value else "No 5G"
    if key == "video": return str(value)
    if key == "energy_rating_stars": return f"{value} star"
    if key == "capacity_litres": return f"{value}L"
    if key == "max_user_weight_kg": return f"{value}kg max"
    return f"{key.replace('_', ' ')} {value}"


def _get_api_key() -> str:
    """Return API_KEY from environment or .env file; exit with message if absent."""
    key = os.getenv("API_KEY")
    if key:
        return key
    env = _load_env_file(ENV_FILE)
    key = env.get("API_KEY", "")
    if key:
        return key
    print(
        "ERROR: API_KEY is not set. "
        "Export it as an environment variable or add API_KEY=<value> to the .env file."
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# Request runner
# ---------------------------------------------------------------------------

def _run_request(
    client: "httpx.Client",
    base_url: str,
    request_body: dict,
    limit: int,
    include_ineligible: bool,
) -> None:
    """POST one request to the API and print the formatted table."""
    payload = dict(request_body)
    payload["limit"] = limit
    if include_ineligible:
        payload["include_ineligible"] = True

    try:
        resp = client.post(f"{base_url}/api/v1/match", json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except httpx.ConnectError:
        print(
            f"ERROR: Cannot connect to {base_url}. "
            "Make sure the API server is running."
        )
        sys.exit(1)
    except httpx.HTTPStatusError as exc:
        print(f"ERROR: Server returned {exc.response.status_code}: {exc.response.text}")
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}")
        sys.exit(1)

    print(format_results_table(request_body, data, max_rows=limit))


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Demo: send match requests and print a ranked results table",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # Mode selection (--sample and --all are mutually exclusive)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--sample",
        type=int,
        metavar="N",
        help="Run sample request number N (1-based) from data/sample_requests.json",
    )
    mode.add_argument(
        "--all",
        action="store_true",
        help="Run every sample request one after another",
    )

    # Custom request fields
    parser.add_argument(
        "--item-type",
        choices=["service", "product", "any"],
        help="Listing type to match (default: any)",
    )
    parser.add_argument(
        "--service-needed",
        metavar="TEXT",
        help="Service description (required for custom request)",
    )
    parser.add_argument(
        "--city",
        metavar="CITY",
        help="City name (required for custom request)",
    )
    parser.add_argument(
        "--duration",
        type=float,
        metavar="HOURS",
        help="Duration in hours (optional for custom request)",
    )
    parser.add_argument(
        "--budget",
        type=float,
        metavar="AMOUNT",
        help="Budget in currency units (required for custom request)",
    )
    parser.add_argument("--specs", help="Requested product specs as key=value pairs, e.g. ram_gb=16,storage_gb=512")
    parser.add_argument("--require", help="Comma-separated required spec names, e.g. ram_gb,storage_gb")

    # Output / behaviour
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        metavar="N",
        help="Max rows to print (default: 10)",
    )
    parser.add_argument(
        "--include-ineligible",
        action="store_true",
        help="Pass include_ineligible=true to the API",
    )
    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        metavar="URL",
        help="API base URL (default: http://localhost:8000)",
    )

    args = parser.parse_args()

    # -- Validate custom-request arguments ------------------------------------
    custom_fields = [args.service_needed, args.city, args.budget, args.item_type]
    any_custom = any(f is not None for f in custom_fields)
    if any_custom:
        missing = []
        if args.service_needed is None:
            missing.append("--service-needed")
        product_only = args.item_type == "product"
        if args.city is None and not product_only:
            missing.append("--city")
        if args.budget is None and not product_only:
            missing.append("--budget")
        if missing:
            parser.error(
                "Custom request requires --service-needed, --city, and --budget. "
                f"Missing: {', '.join(missing)}"
            )

    api_key = _get_api_key()
    headers = {"X-API-Key": api_key}

    with httpx.Client(headers=headers) as client:
        # -- Custom request ---------------------------------------------------
        if any_custom:
            req: dict = {
                "service_needed": args.service_needed,
            }
            if args.city is not None:
                req["city"] = args.city
            if args.budget is not None:
                req["budget"] = args.budget
            if args.duration is not None:
                req["duration_hours"] = args.duration
            if args.item_type is not None:
                req["item_type"] = args.item_type
            if args.specs:
                req["specs"] = _parse_cli_specs(args.specs)
            if args.require:
                req["required_specs"] = [item.strip() for item in args.require.split(",") if item.strip()]
            _run_request(client, args.base_url, req, args.limit, args.include_ineligible)
            return

        # -- Load sample requests ---------------------------------------------
        if not DATA_FILE.exists():
            print(f"ERROR: Sample requests file not found: {DATA_FILE}")
            sys.exit(1)

        sample_requests: list[dict] = json.loads(DATA_FILE.read_text(encoding="utf-8"))

        if args.all:
            for i, req in enumerate(sample_requests, 1):
                print(f"\n{'=' * 80}")
                print(f"Sample {i}/{len(sample_requests)}")
                print("=" * 80)
                _run_request(client, args.base_url, req, args.limit, args.include_ineligible)
            return

        # Default / --sample N
        n = args.sample if args.sample is not None else 1
        if n < 1 or n > len(sample_requests):
            print(
                f"ERROR: --sample must be between 1 and {len(sample_requests)} "
                f"(got {n})."
            )
            sys.exit(1)

        req = sample_requests[n - 1]
        print(f"\nSample request {n}/{len(sample_requests)}")
        _run_request(client, args.base_url, req, args.limit, args.include_ineligible)


if __name__ == "__main__":
    main()
