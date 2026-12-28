import contextlib
import io
import json
import os
import shutil
import subprocess  # nosec B404
import tempfile
import unittest
from pathlib import Path
from typing import cast

from slice_orient import (
    CONFIG_FILE_NAME,
    build_adr_index,
    build_orientation,
    discover_layout,
    format_adr_index_markdown,
    main,
    parse_backlog_items,
)


def _write(root: Path, rel: str, content: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _sample_repo(root: Path) -> None:
    _write(
        root,
        "docs/backlog.md",
        "# Backlog\n\n| ID | Capability | State |\n| --- | --- | --- |\n"
        "| SL-001 | Init (ADR-0001) | shipped |\n"
        "| SL-002 | Sidebar collapse (GAP-004, ADR-0002) | **open ← next** |\n",
    )
    _write(
        root,
        "docs/slices/SL-002-sidebar.md",
        "# SL-002 — Sidebar\n\nRefs: ADR-0001, GAP-009.\n\n## Tasks\n"
        "```markdown\n- [ ] fake task in fence\n```\n"
        "- [x] T1 — Model. After this task: model works.\n"
        "- [ ] T2 — UI toggle. After this task: user collapses row.\n"
        "- [ ] T3 — Persist state. After this task: reload keeps collapse.\n",
    )
    _write(
        root,
        "docs/adr/0000-template.md",
        "# ADR-0000 — Template\n",
    )
    _write(
        root,
        "docs/adr/0001-split-by-lifetime.md",
        "# ADR-0001 — Split durable from ephemeral\n\nStatus: accepted\nDate: 2026-01-01\n\n## Context\nx\n",
    )
    _write(
        root,
        "docs/adr/0002-use-sqlite.md",
        "---\nstatus: accepted\ndate: 2026-01-02\n---\n\n# ADR-0002 — Use SQLite\n\n## Context\nx\n",
    )
    _write(root, "docs/architecture.md", "# Architecture\n\n## 1. Intro\n")


class WhenOrientingSession(unittest.TestCase):
    def test_orients_next_item_tasks_and_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _sample_repo(root)
            payload = build_orientation(root)
            next_item = payload["next_item"]
            assert isinstance(next_item, dict)
            self.assertEqual(next_item["id"], "SL-002")
            self.assertEqual(next_item["prd_path"], "docs/slices/SL-002-sidebar.md")
            self.assertEqual(next_item["total_tasks"], 3)
            self.assertEqual(next_item["completed_tasks"], 1)
            self.assertEqual(next_item["next_task"], "T2 — UI toggle. After this task: user collapses row.")
            self.assertEqual(next_item["referenced_adrs"], ["ADR-0001", "ADR-0002"])
            self.assertEqual(next_item["referenced_gaps"], ["GAP-004", "GAP-009"])
            self.assertEqual(payload["warnings"], [])

    def test_reports_git_dirty_multiple_next_and_missing_prd_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "maintainer/backlog.md",
                "| # | Deliverable | Validation | State |\n| --- | --- | --- | --- |\n"
                "| M1 | First | ok | shipped ← next |\n"
                "| M2 | Second | ok | open ← next |\n",
            )
            git_bin = shutil.which("git")
            assert git_bin is not None
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"})
            subprocess.run([git_bin, "-C", str(root), "init", "-q"], env=env, check=True)  # noqa: S603  # nosec B603
            subprocess.run([git_bin, "-C", str(root), "add", "maintainer/backlog.md"], env=env, check=True)  # noqa: S603  # nosec B603
            subprocess.run([git_bin, "-C", str(root), "commit", "-q", "-m", "init"], env=env, check=True)  # noqa: S603  # nosec B603
            _write(root, "untracked.txt", "wip\n")

            payload = build_orientation(root, commit_limit=5)
            git_info = payload["git"]
            assert isinstance(git_info, dict)
            self.assertTrue(git_info["is_repo"])
            self.assertTrue(git_info["dirty"])
            recent = cast(list[object], git_info["recent_commits"])
            self.assertEqual(len(recent), 1)
            warnings = cast(list[object], payload["warnings"])
            joined = "\n".join(str(w) for w in warnings)
            self.assertIn("uncommitted", joined)
            self.assertIn("Multiple '← next'", joined)
            self.assertIn("shipped", joined)
            self.assertIn("No PRD file found", joined)

    def test_warns_when_no_next_marker_and_truncates_long_summary(self) -> None:
        long_summary = "x" * 300
        md = (
            f"| ID | Capability | State |\n| --- | --- | --- |\n| SL-001 | {long_summary} | open |\n\n"
            "| Milestone | Capability | State |\n| --- | --- | --- |\n| Classes and skills | Seven classes | open |\n\n"
            "| Slice | Capability | State |\n| --- | --- | --- |\n| SL-002 | Vertical slice | open |\n"
        )
        items = parse_backlog_items(md)
        self.assertEqual(len(items), 3)
        self.assertEqual(items[1].item_id, "Classes and skills")
        self.assertEqual(items[2].item_id, "SL-002")
        self.assertTrue(items[0].summary.endswith("..."))
        self.assertLessEqual(len(items[0].summary), 240)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "docs/backlog.md", md)
            payload = build_orientation(root, max_row_bytes=100)
            self.assertIsNone(payload["next_item"])
            warnings = cast(list[object], payload["warnings"])
            self.assertTrue(any("No row carries" in str(w) for w in warnings))
            self.assertTrue(any("exceed 100 bytes" in str(w) for w in warnings))

    def test_row_shorter_than_header_keeps_its_id_with_an_empty_summary(self) -> None:
        # Regression (ADR-0002): rows lacking only the summary cell were dropped, while find-doc-drift kept them.
        md = "| Status | # | Slice |\n| --- | --- | --- |\n| open ← next | SL-001 |\n| shipped | SL-002 | Named |\n"
        items = parse_backlog_items(md)
        self.assertEqual([(i.item_id, i.summary, i.state, i.is_next) for i in items], [
            ("SL-001", "", "open ← next", True),
            ("SL-002", "Named", "shipped", False),
        ])

    def test_config_file_name_is_the_documented_public_contract(self) -> None:
        # Pinned literal: other tests import the constant, so only this one catches a wrong value.
        self.assertEqual(CONFIG_FILE_NAME, ".engineering-kit.json")

    def test_config_overrides_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "custom/bl.md", "| ID | State |\n| --- | --- |\n| SL-1 | open ← next |\n")
            _write(root, CONFIG_FILE_NAME, json.dumps({"docs": {"backlog": "custom/bl.md", "research_dirs": ["refs"]}}))
            (root / "refs").mkdir()
            layout = discover_layout(root)
            self.assertEqual(layout.backlog, root / "custom/bl.md")
            self.assertEqual(layout.research_dirs, (root / "refs",))

            _write(root, CONFIG_FILE_NAME, json.dumps("bad"))
            with self.assertRaises(ValueError):
                discover_layout(root)
            _write(root, CONFIG_FILE_NAME, json.dumps({"docs": []}))
            with self.assertRaises(ValueError):
                discover_layout(root)


class WhenBuildingAdrIndexAndCli(unittest.TestCase):
    def test_builds_adr_index_with_query_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _sample_repo(root)
            all_adrs = build_adr_index(root)
            self.assertEqual([(a.id, a.status, a.date) for a in all_adrs], [
                ("ADR-0001", "accepted", "2026-01-01"),
                ("ADR-0002", "accepted", "2026-01-02"),
            ])
            filtered = build_adr_index(root, query="sqlite")
            self.assertEqual([a.id for a in filtered], ["ADR-0002"])
            md = format_adr_index_markdown(filtered)
            self.assertIn("| ADR-0002 | accepted | 2026-01-02 | Use SQLite |", md)

    def test_cli_modes_and_error_exits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _sample_repo(root)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main([str(root)])
            self.assertEqual(rc, 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["next_item"]["id"], "SL-002")

            out_json = io.StringIO()
            with contextlib.redirect_stdout(out_json):
                rc_j = main([str(root), "--adr-index", "--format", "json"])
            self.assertEqual(rc_j, 0)
            self.assertEqual(len(json.loads(out_json.getvalue())), 2)

            out_md = io.StringIO()
            with contextlib.redirect_stdout(out_md):
                rc_m = main([str(root), "--adr-index", "--format", "markdown", "--query", "lifetime"])
            self.assertEqual(rc_m, 0)
            self.assertIn("ADR-0001", out_md.getvalue())

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["/nonexistent/path/for/slice-orient"]), 2)

        with tempfile.TemporaryDirectory() as empty_dir:
            err2 = io.StringIO()
            with contextlib.redirect_stderr(err2):
                self.assertEqual(main([empty_dir]), 2)


class WhenListingReadyItems(unittest.TestCase):
    """`ready_items` is what may be worked on at the same time: open, needs reviewed, and every need shipped."""

    def _ready(self, rows: str) -> object:
        with tempfile.TemporaryDirectory() as tmp:
            _write(Path(tmp), "docs/backlog.md", "| ID | Needs | Capability | State |\n| --- | --- | --- | --- |\n" + rows)
            return build_orientation(Path(tmp))["ready_items"]

    def test_lists_open_rows_whose_needs_have_shipped(self) -> None:
        rows = (
            "| SL-001 | none | A | shipped |\n| SL-002 | SL-001 | B | **open ← next** |\n| SL-003 | none | C | open |\n"
            "| SL-004 | SL-001, SL-002 | D | open |\n| SL-005 | none | E | partial |\n"
        )
        self.assertEqual(self._ready(rows), ["SL-002", "SL-003"])

    def test_leaves_out_rows_whose_needs_are_blank_unreadable_or_unknown(self) -> None:
        self.assertEqual(self._ready("| SL-001 | | A | open |\n| SL-002 | unsure | B | open |\n| SL-003 | SL-009 | C | open |\n"), [])

    def test_a_need_is_met_by_shipped_alone_or_with_a_note_after_a_dash_and_by_no_other_wording(self) -> None:
        states = {"shipped": True, "**Shipped**": True, "shipped — demo on real data": True, "shipped (partly)": False, "shipped? no": False}
        for state, expected in states.items():
            with self.subTest(state=state):
                ready = self._ready(f"| SL-001 | none | A | {state} |\n| SL-002 | SL-001 | B | open |\n")
                self.assertEqual(ready, ["SL-002"] if expected else [])

    def test_two_needs_columns_make_no_row_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            head = "| ID | Capability | Needs | Needs | State |\n| --- | --- | --- | --- | --- |\n"
            _write(Path(tmp), "docs/backlog.md", head + "| SL-001 | A | none | none | open |\n| SL-002 | B | none | SL-001 | open |\n")
            self.assertEqual(build_orientation(Path(tmp))["ready_items"], [])

    def test_warns_when_the_next_row_needs_one_that_has_not_shipped(self) -> None:
        for needs, warned in (("SL-002", True), ("none", False), ("", False)):
            with self.subTest(needs=needs), tempfile.TemporaryDirectory() as tmp:
                head = "| ID | Capability | Needs | State |\n| --- | --- | --- | --- |\n"
                _write(Path(tmp), "docs/backlog.md", head + f"| SL-001 | A | {needs} | open ← next |\n| SL-002 | B | none | open |\n")
                warnings = cast(list[str], build_orientation(Path(tmp))["warnings"])
                self.assertEqual("SL-001 carries '← next' but needs SL-002, which has not shipped" in warnings, warned)

    def test_an_id_with_both_a_shipped_and_an_open_row_does_not_count_as_shipped(self) -> None:
        self.assertEqual(self._ready("| SL-001 | | A | shipped |\n| SL-001 | | A2 | open |\n| SL-002 | SL-001 | B | open |\n"), [])

    def test_a_backlog_without_the_column_has_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _sample_repo(Path(tmp))
            self.assertEqual(build_orientation(Path(tmp))["ready_items"], [])

    def test_the_needs_cell_is_not_taken_for_the_summary(self) -> None:
        (item,) = parse_backlog_items("| ID | Needs | Capability | State |\n| --- | --- | --- | --- |\n| SL-001 | none | A | open |\n")
        self.assertEqual(item.summary, "A")


if __name__ == "__main__":
    unittest.main()
