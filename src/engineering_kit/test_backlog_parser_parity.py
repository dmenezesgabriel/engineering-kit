"""`find_doc_drift.parse_backlog_rows` and `slice_orient.parse_backlog_items` must agree (ADR-0002).

The two skills keep separate copies of the backlog parser, so the only guard against
the copies disagreeing about which rows exist is feeding both the same tables.
"""
import unittest
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol, cast

from engineering_kit._loader import load_script_module

RowKey = tuple[str, int, int, bool, bool, str]


class ParsedRow(Protocol):
    """The fields both skills' row types expose, and the only ones parity compares."""

    item_id: str
    line_number: int
    row_bytes: int
    is_shipped: bool
    is_next: bool
    needs_cell: str


def _keys(rows: Sequence[ParsedRow]) -> list[RowKey]:
    return [(r.item_id, r.line_number, r.row_bytes, r.is_shipped, r.is_next, r.needs_cell) for r in rows]

_REPO_BACKLOG = Path(__file__).resolve().parents[2] / "docs" / "backlog.md"

FIXTURES: dict[str, str] = {
    "plain": "| ID | Capability | State |\n| --- | --- | --- |\n| SL-001 | A | open ← next |\n| SL-002 | B | **Shipped (v1)** |\n",
    "status_before_id_short_row": "| Status | # | Slice |\n| --- | --- | --- |\n| x | SL-001 |\n| y | SL-002 | Named |\n",
    "row_missing_state_cell": "| ID | Capability | State |\n| --- | --- | --- |\n| SL-001 | A |\n| SL-002 |\n",
    "id_and_state_only": "| ID | State |\n| --- | --- |\n| SL-001 | open |\n",
    "milestone_labels": "| Milestone | Capability | State |\n| --- | --- | --- |\n| Classes and skills | Seven | open |\n",
    "escaped_pipe_in_summary": "| ID | Capability | State |\n| --- | --- | --- |\n| SL-001 | a \\| b | open |\n",
    "fenced_table_ignored": "```\n| ID | Capability | State |\n| SL-001 | A | open |\n```\n",
    "no_state_column": "| ID | Capability |\n| --- | --- |\n| SL-001 | A |\n",
    "header_resets_between_tables": (
        "| ID | Capability | State |\n| --- | --- | --- |\n| SL-001 | A | open |\n\n"
        "| Other | Thing |\n| --- | --- |\n| SL-009 | ignored |\n"
    ),
    "non_id_cell_skipped": "| ID | Capability | State |\n| --- | --- | --- |\n| not an id | A | open |\n| `SL-003` | C | ~~open~~ |\n",
    "needs_column_then_table_without_one": (
        "| ID | Capability | Needs | State |\n| --- | --- | --- | --- |\n| SL-001 | A | none | open |\n| SL-002 | B | `SL-001`, SL-009 | open |\n\n"
        "| ID | Capability | State |\n| --- | --- | --- |\n| SL-003 | C | open |\n"
    ),
    "needs_column_last_and_missing": "| ID | State | Needs |\n| --- | --- | --- |\n| SL-001 | open |\n",
    "repo_backlog": _REPO_BACKLOG.read_text(encoding="utf-8") if _REPO_BACKLOG.is_file() else "",
}


def _drift_rows(markdown: str) -> list[RowKey]:
    parse = cast(Callable[[str], Sequence[ParsedRow]], load_script_module("find-doc-drift", "find_doc_drift").parse_backlog_rows)
    return _keys(parse(markdown))


def _orient_rows(markdown: str) -> list[RowKey]:
    parse = cast(Callable[[str], Sequence[ParsedRow]], load_script_module("slice-session", "slice_orient").parse_backlog_items)
    return _keys(parse(markdown))


class WhenBothSkillsParseTheSameBacklog(unittest.TestCase):
    def test_both_parsers_find_the_same_rows_in_every_fixture(self) -> None:
        for name, markdown in FIXTURES.items():
            with self.subTest(fixture=name):
                self.assertEqual(_orient_rows(markdown), _drift_rows(markdown))


if __name__ == "__main__":
    unittest.main()
