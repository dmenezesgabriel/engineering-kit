"""Versions that skill scripts and `make floor` pin must equal the versions in `uv.lock`.

`make commit-check` tests what `uv.lock` resolves, but agents run `uv run scripts/find_x.py`,
which resolves only the PEP 723 header. An unpinned transitive (tree-sitter drifted to 0.27.0
while the lock had 0.26.0) means CI no longer tests the code agents execute. The `floor` target
repeats the pins in the Makefile instead of deriving them, so this test checks that copy too.
"""
import re
import unittest
from pathlib import Path

import tomllib

from engineering_kit._loader import skills_root

_REPO_ROOT = Path(__file__).resolve().parents[2]
# Reference regex from the PEP 723 specification.
_PEP723_BLOCK = re.compile(r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<content>(^#(| .*)$\s)+)^# ///$")
_EXACT_PIN = re.compile(r"^(?P<name>[A-Za-z0-9._-]+)==(?P<version>[^\s;]+)")
_FLOOR_PIN = re.compile(r"--with\s+(?P<name>[A-Za-z0-9._-]+)==(?P<version>\S+)")


def lock_versions(lock_text: str) -> dict[str, str]:
    """Map each package name in a `uv.lock` to its locked version.

    Example: `lock_versions(Path("uv.lock").read_text())["jinja2"]` is `"3.1.6"`.
    """
    packages = tomllib.loads(lock_text)["package"]
    return {package["name"]: package["version"] for package in packages}


def script_pins(script_text: str) -> dict[str, str]:
    """Map package name to version for each `name==version` dependency in a PEP 723 block."""
    for match in _PEP723_BLOCK.finditer(script_text):
        if match.group("type") != "script":
            continue
        lines = (line[2:] if line.startswith("# ") else "" for line in match.group("content").splitlines())
        dependencies = tomllib.loads("\n".join(lines)).get("dependencies", [])
        return {pin["name"].lower(): pin["version"] for pin in map(_EXACT_PIN.match, dependencies) if pin}
    return {}


def floor_pins(makefile_text: str) -> dict[str, str]:
    """Map package name to version for each `--with name==version` in the Makefile `floor` recipe."""
    recipe = makefile_text.split("\nfloor:", 1)[1].split("\n\n", 1)[0]
    return {pin["name"].lower(): pin["version"] for pin in _FLOOR_PIN.finditer(recipe)}


def mismatches(label: str, pins: dict[str, str], locked: dict[str, str]) -> list[str]:
    """Describe each pin in `pins` whose version differs from `locked`, naming `label`."""
    return [
        f"{label}: pins {name}=={version} but uv.lock has {locked.get(name, '<absent>')}"
        for name, version in sorted(pins.items())
        if locked.get(name) != version
    ]


class WhenPinsAreDeclaredOutsideTheLock(unittest.TestCase):
    def test_every_script_header_pin_equals_the_locked_version(self) -> None:
        locked = lock_versions((_REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
        problems: list[str] = []
        for script in sorted(skills_root().glob("*/scripts/*.py")):
            label = f"{script.parent.parent.name}/scripts/{script.name}"
            problems += mismatches(label, script_pins(script.read_text(encoding="utf-8")), locked)
        self.assertEqual(problems, [], "Align the PEP 723 header with uv.lock (or relock) so agents run the tested version.")

    def test_every_floor_pin_equals_the_locked_version(self) -> None:
        locked = lock_versions((_REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
        pins = floor_pins((_REPO_ROOT / "Makefile").read_text(encoding="utf-8"))
        self.assertEqual(mismatches("Makefile floor", pins, locked), [])

    def test_floor_pins_cover_every_package_the_script_headers_pin(self) -> None:
        header_names: set[str] = set()
        for script in skills_root().glob("*/scripts/*.py"):
            header_names |= set(script_pins(script.read_text(encoding="utf-8")))
        pins = floor_pins((_REPO_ROOT / "Makefile").read_text(encoding="utf-8"))
        self.assertEqual(sorted(header_names - set(pins)), [], "`make floor` must install what the headers pin.")


class WhenParsingPinSources(unittest.TestCase):
    HEADER = (
        "#!/usr/bin/env python3\n# /// script\n# requires-python = \">=3.10\"\n"
        "# dependencies = [\"a-b==1.0\", \"c>=2\", \"d==3; python_version < '3.11'\"]\n# ///\n"
    )

    def test_script_pins_keep_only_exact_pins(self) -> None:
        self.assertEqual(script_pins(self.HEADER), {"a-b": "1.0", "d": "3"})

    def test_script_without_a_block_has_no_pins(self) -> None:
        self.assertEqual(script_pins('"""doc"""\n'), {})

    def test_floor_pins_read_only_the_floor_recipe(self) -> None:
        makefile = (
            "other:\n\t--with x==9\n\n"
            "floor:\n\tuv run --with Tree-Sitter==0.26.0 --with jinja2==3.1.6 python\n\n"
            "next:\n\t--with y==8\n"
        )
        self.assertEqual(floor_pins(makefile), {"tree-sitter": "0.26.0", "jinja2": "3.1.6"})

    def test_mismatch_names_label_package_and_both_versions(self) -> None:
        message = mismatches("find-x/scripts/find_x.py", {"tree-sitter": "0.26.1"}, {"tree-sitter": "0.26.0"})
        self.assertEqual(message, ["find-x/scripts/find_x.py: pins tree-sitter==0.26.1 but uv.lock has 0.26.0"])

    def test_mismatch_reports_a_package_absent_from_the_lock(self) -> None:
        self.assertIn("<absent>", mismatches("m", {"ghost": "1"}, {})[0])

    def test_lock_versions_map_names_to_versions(self) -> None:
        self.assertEqual(lock_versions('[[package]]\nname = "a"\nversion = "1.2"\n'), {"a": "1.2"})


if __name__ == "__main__":
    unittest.main()
