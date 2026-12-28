"""Per-skill copies of shared helpers must stay AST-identical (ADR-0002).

Each skill runs standalone after `npx skills add --skill X`, so helpers are copied
into every script that needs them instead of shared through a module. This test is
the only thing keeping those copies from drifting apart.
"""
import ast
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

from engineering_kit._loader import skills_root


@dataclass(frozen=True)
class SharedHelpers:
    """Top-level names that must be identical in every listed `(skill, script)` copy."""

    copies: tuple[tuple[str, str], ...]
    names: tuple[str, ...]


_SCANNERS = (
    ("find-feature-envy", "find_feature_envy"),
    ("find-nested-branches", "find_nested_branches"),
    ("find-pass-through-functions", "find_pass_through"),
    ("find-swallowed-errors", "find_swallowed_errors"),
    ("find-tautological-assertions", "find_tautological_assertions"),
    ("find-train-wrecks", "find_train_wrecks"),
)
_NOT_TRAIN_WRECKS = tuple(copy for copy in _SCANNERS if copy[0] != "find-train-wrecks")
_DRIFT_AND_ORIENT = (("find-doc-drift", "find_doc_drift"), ("slice-session", "slice_orient"))
_FEATURE_ENVY_AND_PASS_THROUGH = (_SCANNERS[0], _SCANNERS[2])
_SWALLOWED_AND_TAUTOLOGICAL = (_SCANNERS[3], _SCANNERS[4])
_FEATURE_ENVY_PASS_THROUGH_TRAIN_WRECKS = (_SCANNERS[0], _SCANNERS[2], _SCANNERS[5])
_FEATURE_ENVY_NESTED_PASS_THROUGH = _SCANNERS[:3]

SHARED_HELPERS = (
    SharedHelpers(
        _SCANNERS,
        ("MissingTreeSitter", "_FAMILY", "_LANGUAGES", "_SKIP_DIRS", "_scan_file", "main", "node_text", "source_files"),
    ),
    SharedHelpers(_NOT_TRAIN_WRECKS, ("_FUNCTIONS", "_function_name")),
    SharedHelpers(_FEATURE_ENVY_NESTED_PASS_THROUGH, ("FunctionNode",)),
    SharedHelpers(_FEATURE_ENVY_PASS_THROUGH_TRAIN_WRECKS, ("_RECEIVERS",)),
    SharedHelpers(_FEATURE_ENVY_AND_PASS_THROUGH, ("_PARAMS",)),
    SharedHelpers(_SWALLOWED_AND_TAUTOLOGICAL, ("_enclosing", "_enclosing_name")),
    # CONFIG_FILE_NAME, _UNESCAPED_PIPE and _ITEM_ID are what `_load_config`, `_split_row`
    # and `_clean_item_id` depend on.
    SharedHelpers(
        _DRIFT_AND_ORIENT,
        (
            "CONFIG_FILE_NAME",
            "_ADR_NUM",
            "_ITEM_ID",
            "_UNESCAPED_PIPE",
            "_clean_item_id",
            "_configured_list",
            "_configured_path",
            "_first_existing",
            "_git_output",
            "_is_separator_row",
            "_load_config",
            "_needs_cell",
            "_needs_column",
            "_parse_needs",
            "_split_row",
        ),
    ),
)


def top_level_sources(script_path: Path) -> dict[str, str]:
    """Map each top-level function, class or simple assignment name to its `ast.unparse` text.

    Example: `top_level_sources(path)["main"]` is the normalised source of `main`.
    """
    sources: dict[str, str] = {}
    for node in ast.parse(script_path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            sources[node.name] = ast.unparse(node)
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            sources[node.targets[0].id] = ast.unparse(node)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            sources[node.target.id] = ast.unparse(node)
    return sources


def divergent_copies(helper: str, copies: dict[str, dict[str, str]]) -> list[str]:
    """Name the files whose copy of `helper` is missing or differs from the first file's copy."""
    reference_file, *others = copies
    reference = copies[reference_file].get(helper)
    return [other for other in others if copies[other].get(helper) != reference] + (
        [reference_file] if reference is None else []
    )


class WhenSkillScriptsCopySharedHelpers(unittest.TestCase):
    def test_every_copy_of_a_shared_helper_is_ast_identical(self) -> None:
        for group in SHARED_HELPERS:
            paths = {f"{skill}/scripts/{script}.py": skills_root() / skill / "scripts" / f"{script}.py" for skill, script in group.copies}
            sources = {name: top_level_sources(path) for name, path in paths.items()}
            for helper in group.names:
                with self.subTest(helper=helper):
                    differing = divergent_copies(helper, sources)
                    if differing:
                        self.fail(
                            f"`{helper}` must be AST-identical in {list(sources)} (ADR-0002 per-skill copies); "
                            f"missing or different in: {differing}. Edit every copy together."
                        )


class WhenCheckingDivergence(unittest.TestCase):
    def test_names_files_that_differ_or_lack_the_helper(self) -> None:
        copies = {"a.py": {"h": "x = 1"}, "b.py": {"h": "x = 1"}, "c.py": {"h": "x = 2"}, "d.py": {}}
        self.assertEqual(divergent_copies("h", copies), ["c.py", "d.py"])

    def test_names_the_reference_file_when_it_lacks_the_helper(self) -> None:
        self.assertEqual(divergent_copies("h", {"a.py": {}, "b.py": {}}), ["a.py"])

    def test_identical_copies_report_nothing(self) -> None:
        self.assertEqual(divergent_copies("h", {"a.py": {"h": "x"}, "b.py": {"h": "x"}}), [])

    def test_collects_functions_classes_and_assignments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.py"
            path.write_text("A = 1\nB: int = 2\ndef f():\n    return A\nclass C:\n    pass\nx, y = 1, 2\n", encoding="utf-8")
            self.assertEqual(sorted(top_level_sources(path)), ["A", "B", "C", "f"])


if __name__ == "__main__":
    unittest.main()
