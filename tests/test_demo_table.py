"""tests/test_demo_table.py – unit tests for scripts/demo.py::format_results_table.

These tests import the pure function directly and assert on the returned string
without making any network calls or hitting the real API.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Allow importing from scripts/ without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from demo import format_results_table  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_result(rank: int = 1, score: float = 85.5, name: str = "Expert Plumber",
                 category: str = "Plumbing", city: str = "Jaipur",
                 total_cost: float = 1200.0,
                 reasons: list[str] | None = None) -> dict:
    return {
        "match_id": rank,
        "rank": rank,
        "service_id": rank,
        "code": f"SVC-{rank:03d}",
        "name": name,
        "category": category,
        "provider_name": "Provider A",
        "city": city,
        "total_cost": total_cost,
        "score": score,
        "similarity": 0.9,
        "reasons": reasons if reasons is not None else ["Great match for your query"],
        "eligible": True,
        "violations": [],
    }


def _make_response(results: list[dict], message: str = "ok") -> dict:
    return {
        "request_id": 1,
        "count": len(results),
        "message": message,
        "results": results,
    }


def _make_request(service_needed: str = "Fix water leak",
                  city: str = "Jaipur",
                  budget: float = 3000.0,
                  duration_hours: float | None = 2.0) -> dict:
    req: dict = {"service_needed": service_needed, "city": city, "budget": budget}
    if duration_hours is not None:
        req["duration_hours"] = duration_hours
    return req


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestFormatResultsTableNormal:
    """A standard non-empty response produces a well-formed table."""

    def setup_method(self):
        self.request = _make_request()
        results = [_make_result(rank=i, score=90.0 - i, total_cost=1000.0 + i * 100)
                   for i in range(1, 4)]
        self.response = _make_response(results)
        self.output = format_results_table(self.request, self.response)

    def test_first_line_contains_service_needed(self):
        lines = self.output.splitlines()
        assert lines[0].startswith("Request: Fix water leak")

    def test_first_line_contains_city(self):
        assert "Jaipur" in self.output.splitlines()[0]

    def test_first_line_contains_duration(self):
        assert "2.0 hrs" in self.output.splitlines()[0]

    def test_first_line_contains_budget(self):
        assert "budget 3000.0" in self.output.splitlines()[0]

    def test_second_line_shows_count(self):
        lines = self.output.splitlines()
        assert lines[1] == "Results: 3"

    def test_header_row_present(self):
        assert "Rank" in self.output
        assert "Score" in self.output
        assert "Name" in self.output
        assert "Category" in self.output
        assert "City" in self.output
        assert "Cost" in self.output
        assert "Why" in self.output

    def test_three_data_rows(self):
        # Count lines that start with a digit (rank column)
        data_lines = [l for l in self.output.splitlines() if l and l[0].isdigit()]
        assert len(data_lines) == 3

    def test_separator_lines_present(self):
        sep_lines = [l for l in self.output.splitlines() if l.startswith("-")]
        assert len(sep_lines) == 3  # top, after header, bottom

    def test_no_trailer_when_within_limit(self):
        assert "... and" not in self.output


class TestFormatResultsTableEmpty:
    """count == 0 → no table, message is shown instead."""

    def setup_method(self):
        self.request = _make_request()
        self.response = _make_response([], message="No eligible services found for your request.")
        self.output = format_results_table(self.request, self.response)

    def test_first_line_header(self):
        assert self.output.splitlines()[0].startswith("Request:")

    def test_second_line_zero_count(self):
        assert self.output.splitlines()[1] == "Results: 0"

    def test_third_line_is_message(self):
        assert "No eligible services" in self.output.splitlines()[2]

    def test_no_table_columns(self):
        assert "Rank" not in self.output
        assert "Score" not in self.output

    def test_no_separator_lines(self):
        assert "-" * 5 not in self.output


class TestFormatResultsTableMaxRows:
    """When results > max_rows, only max_rows rows are shown and a trailer appears."""

    def setup_method(self):
        self.request = _make_request()
        results = [_make_result(rank=i) for i in range(1, 16)]  # 15 results
        self.response = _make_response(results)
        self.output = format_results_table(self.request, self.response, max_rows=5)

    def test_only_five_data_rows_shown(self):
        data_lines = [l for l in self.output.splitlines() if l and l[0].isdigit()]
        assert len(data_lines) == 5

    def test_trailer_shows_remaining_count(self):
        assert "... and 10 more" in self.output

    def test_count_line_still_shows_total(self):
        assert "Results: 15" in self.output


class TestFormatResultsTableLongName:
    """Names longer than 28 characters are truncated with an ellipsis."""

    def setup_method(self):
        long_name = "A" * 50  # 50 chars, well over the 28-char limit
        results = [_make_result(name=long_name)]
        self.response = _make_response(results)
        self.request = _make_request()
        self.output = format_results_table(self.request, self.response)

    def test_long_name_is_truncated(self):
        # Find the data row (starts with "1 ")
        data_row = next(l for l in self.output.splitlines() if l and l[0] == "1")
        # The name column is 28 chars wide; extract it (plus a few chars buffer
        # so the trailing "..." is always captured even when right on the edge)
        # Layout: Rank(4) + space + Score(6) + space + Name(28) ...
        name_start = 4 + 1 + 6 + 1  # rank + sep + score + sep
        name_field = data_row[name_start: name_start + 28 + 3]
        assert "..." in name_field
        # The actual name portion (28 chars) must not exceed the column width
        assert len(data_row[name_start: name_start + 28].rstrip()) <= 28

    def test_original_long_name_not_in_output(self):
        assert "A" * 50 not in self.output


class TestFormatResultsTableMissingDuration:
    """When duration_hours is absent from the request, that part is omitted."""

    def setup_method(self):
        self.request = _make_request(duration_hours=None)
        results = [_make_result()]
        self.response = _make_response(results)
        self.output = format_results_table(self.request, self.response)

    def test_no_hrs_in_header(self):
        first_line = self.output.splitlines()[0]
        assert "hrs" not in first_line

    def test_header_still_has_budget(self):
        first_line = self.output.splitlines()[0]
        assert "budget" in first_line

    def test_header_starts_with_request(self):
        assert self.output.startswith("Request:")

    def test_table_still_renders(self):
        assert "Rank" in self.output


class TestFormatResultsTableWhyTruncation:
    """First reason longer than 60 chars is truncated in the Why column."""

    def setup_method(self):
        long_reason = "X" * 80
        results = [_make_result(reasons=[long_reason])]
        self.response = _make_response(results)
        self.request = _make_request()
        self.output = format_results_table(self.request, self.response)

    def test_long_reason_truncated(self):
        assert "X" * 80 not in self.output

    def test_truncated_reason_ends_with_ellipsis(self):
        data_row = next(l for l in self.output.splitlines() if l and l[0] == "1")
        assert "..." in data_row


def test_product_key_specs_column_is_relevant_and_short():
    result = _make_result()
    result.update({"item_type":"product", "specs":{"ram_gb":16,"storage_gb":512,"screen_inches":15.6,"processor":"Intel Core i5"}, "parsed_specs":{"ram_gb":16,"storage_gb":512,"screen_inches":15}})
    output = format_results_table(_make_request(), _make_response([result]))
    assert "Key specs" in output
    assert "RAM 16GB, Storage 512GB" in output
    data_row = next(l for l in output.splitlines() if l and l[0] == "1")
    assert len(data_row) < 250
