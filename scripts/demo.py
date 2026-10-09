"""demo.py – sends sample requests from data/sample_requests.json and prints results.

Usage:
    python scripts/demo.py [--base-url http://localhost:8000] [--api-key YOUR_KEY]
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo: send sample match requests")
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()

    api_key = os.getenv("API_KEY")
    if not api_key:
        print("API_KEY environment variable is required. Set it before running this demo.")
        sys.exit(1)

    requests_data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    headers = {"X-API-Key": api_key}

    for i, req in enumerate(requests_data, 1):
        print(f"\n{'='*60}")
        print(f"Request {i}: {req.get('service_needed', '')[:60]}")
        print(f"  City: {req.get('city')}, Budget: ₹{req.get('budget')}, Duration: {req.get('duration_hours')}h")

        try:
            resp = httpx.post(f"{args.base_url}/api/v1/match", json=req, headers=headers, timeout=30)
            data = resp.json()
        except Exception as exc:
            print(f"  ERROR: {exc}")
            continue

        print(f"  → {data.get('count', 0)} results | {data.get('message', '')}")
        for r in data.get("results", [])[:3]:
            print(f"    #{r['rank']} {r['name']} ({r['category']}) – Score {r['score']} – ₹{r['total_cost']:.0f}")
            for reason in r.get("reasons", []):
                print(f"       • {reason}")


if __name__ == "__main__":
    main()
