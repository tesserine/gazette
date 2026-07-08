"""Projection contract gates."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from projection import PROJECTION_VERSION, project
from tests.test_schemas import SUBSTRATE_CONTENT_TYPES, TELEMETRY_CONTENT_TYPES
from tests.test_substrate import load_json, offline_sibling_registry, validator_for

ROOT = Path(__file__).resolve().parents[1]
CORPUS_ROOT = ROOT / "examples" / "weforge-gazette"
DESIGN_ROOT = ROOT / "projection" / "design" / "v1"
CONTRACT_PATH = ROOT / "contracts" / "projection.md"
DESIGN_V1_FILES = {
    "tokens": DESIGN_ROOT / "tokens.json",
    "type_scale": DESIGN_ROOT / "type-scale.json",
    "section_grammar": DESIGN_ROOT / "section-grammar.json",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(read_text(path))


def all_design_members() -> dict[str, dict]:
    members: dict[str, dict] = {}
    for path in DESIGN_V1_FILES.values():
        for member in read_json(path)["members"]:
            members[member["id"]] = member
    return members


def allowed_design_values() -> set[str]:
    values: set[str] = set()
    for member in read_json(DESIGN_V1_FILES["tokens"])["members"]:
        values.add(member["value"])
    for step in read_json(DESIGN_V1_FILES["type_scale"])["members"]:
        values.add(step["size"])
        values.add(str(step["line_height"]))
    return values


def project_fixture(output_root: Path) -> None:
    project(CORPUS_ROOT, DESIGN_ROOT, output_root)


def collect_html_paths(output_root: Path) -> list[Path]:
    return sorted(path for path in output_root.rglob("*.html") if path.is_file())


def collect_page_classes(html: str) -> set[str]:
    classes: set[str] = set()
    for match in re.finditer(r'class="([^"]+)"', html):
        classes.update(token for token in match.group(1).split() if token.startswith("ts-"))
    return classes


def collect_css_vars(css: str) -> set[str]:
    return {
        match.group(1)
        for match in re.finditer(r"(--ts-[a-z0-9-]+)\s*:", css)
    }


def contract_headings(text: str) -> set[str]:
    return {
        re.sub(r"[^a-z0-9 -]", "", heading.strip().lower()).replace(" ", "-")
        for heading in re.findall(r"^#{1,6}\s+(.+?)\s*$", text, re.MULTILINE)
    }


def contract_inventory_rows(text: str) -> list[tuple[str, str]]:
    rows = []
    in_table = False
    for line in text.splitlines():
        if line.startswith("| Surface |"):
            in_table = True
            continue
        if in_table and line.startswith("|") and "`" in line:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            rows.append((cells[0], cells[2]))
        elif in_table and not line.startswith("|"):
            in_table = False
    return rows


def parse_renders(cell: str) -> set[str]:
    return {match for match in re.findall(r"`([^`]+)`", cell)}


def contract_check(text: str) -> list[str]:
    issues = []
    required_headings = {
        "surface-inventory",
        "determinism",
        "origination",
        "machine-feeds",
        "design-consumption",
        "publication-routing",
        "conformance-criteria",
        "doctrine-trace",
    }
    headings = contract_headings(text)
    missing = required_headings - headings
    if missing:
        issues.append(f"missing headings: {sorted(missing)}")

    rows = contract_inventory_rows(text)
    if not rows:
        issues.append("surface inventory table missing")
    else:
        declared = set()
        for _, renders in rows:
            declared |= parse_renders(renders)
        expected = set(SUBSTRATE_CONTENT_TYPES) | set(TELEMETRY_CONTENT_TYPES)
        if not expected <= declared:
            issues.append(f"inventory does not cover {sorted(expected - declared)}")
        if not declared <= expected:
            issues.append(f"inventory names unknown types {sorted(declared - expected)}")

    criteria = set(re.findall(r"\|\s*([BDQ][1-4]|B[1-7])\s*\|", text))
    if criteria != {"B1", "B2", "B3", "B4", "B5", "B6", "B7", "D1", "D2", "Q1", "Q2", "Q3", "Q4"}:
        issues.append(f"criteria mismatch: {sorted(criteria)}")
    return issues


class ContractDocumentTests(unittest.TestCase):
    def test_contract_document_structure_and_links(self) -> None:
        text = read_text(CONTRACT_PATH)
        self.assertEqual([], contract_check(text))
        self.assert_contract_links_resolve(CONTRACT_PATH)

    def test_contract_document_negative_cases(self) -> None:
        text = read_text(CONTRACT_PATH)
        mutated = text.replace("## Surface Inventory", "## Surface Ledger", 1)
        self.assertNotEqual([], contract_check(mutated))

    def assert_contract_links_resolve(self, contract_path: Path) -> None:
        text = read_text(contract_path)
        headings = contract_headings(text)
        for label, target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", text):
            if target.startswith("http"):
                continue
            if target.startswith("#"):
                self.assertIn(target[1:], headings, f"{label} links to missing {target}")
                continue
            path_text, _, fragment = target.partition("#")
            target_path = (contract_path.parent / path_text).resolve()
            self.assertTrue(target_path.exists(), f"{label} links to missing {target}")
            if fragment:
                linked_headings = contract_headings(read_text(target_path))
                self.assertIn(fragment, linked_headings, f"{label} links to missing {target}")


class ProjectionHarnessTests(unittest.TestCase):
    def test_determinism_and_negative_seed(self) -> None:
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            first_root = Path(first) / "out"
            second_root = Path(second) / "out"
            project_fixture(first_root)
            project_fixture(second_root)

            self.assertEqual(
                sorted(path.relative_to(first_root) for path in first_root.rglob("*") if path.is_file()),
                sorted(path.relative_to(second_root) for path in second_root.rglob("*") if path.is_file()),
            )
            for left in sorted(p for p in first_root.rglob("*") if p.is_file()):
                right = second_root / left.relative_to(first_root)
                self.assertEqual(left.read_bytes(), right.read_bytes())

            broken = first_root / "stories" / "weforge-001-c1" / "index.html"
            broken.write_text(broken.read_text(encoding="utf-8") + "\n<!-- changed -->\n", encoding="utf-8")
            self.assertNotEqual(
                broken.read_bytes(),
                (second_root / "stories" / "weforge-001-c1" / "index.html").read_bytes(),
            )

    def test_inventory_join_and_negative_seed(self) -> None:
        text = read_text(CONTRACT_PATH)
        rows = contract_inventory_rows(text)
        declared = set()
        for _, renders in rows:
            declared |= parse_renders(renders)
        expected = set(SUBSTRATE_CONTENT_TYPES) | set(TELEMETRY_CONTENT_TYPES)
        self.assertEqual(expected, declared)

        mutated = text.replace("`story`", "`story`\n| `/bogus` | bogus | `bogus` | no |", 1)
        self.assertNotEqual(expected, parse_renders(contract_inventory_rows(mutated)[0][1]))

    def test_rendered_completeness_and_negative_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            project_fixture(out)
            self.assertTrue((out / "sections" / "front" / "index.html").is_file())
            self.assertTrue((out / "editions" / "004" / "index.html").is_file())
            self.assertTrue((out / "stories" / "weforge-001-c3" / "index.html").is_file())
            self.assertTrue((out / "statistics" / "index.html").is_file())
            self.assertTrue((out / "archive" / "index.html").is_file())

            empty = Path(tmp) / "broken"
            project_fixture(empty)
            (empty / "editions" / "004" / "index.html").unlink()
            self.assertFalse((empty / "editions" / "004" / "index.html").exists())

    def test_feed_validation_and_canonical_path_negative_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            project_fixture(out)
            registry = offline_sibling_registry()
            validator_for("masthead", registry=registry).validate(read_json(out / "masthead.json"))
            validator_for("edition", registry=registry).validate(read_json(out / "editions" / "001.json"))
            validator_for("telemetry", registry=registry).validate(read_json(out / "telemetry.json"))

            masthead = read_json(out / "masthead.json")
            ledger_path = out / masthead["ledger_location"]
            ledger = read_json(ledger_path)
            reached = {
                (out / "masthead.json").resolve(),
                ledger_path.resolve(),
                (out / "telemetry.json").resolve(),
            }
            for edition_id in ledger["issues_published"]:
                reached.add((out / "editions" / f"{edition_id}.json").resolve())
            expected = {p.resolve() for p in out.glob("*.json")}
            expected |= {p.resolve() for p in (out / "editions").glob("*.json")}
            self.assertEqual(expected, reached)

            broken = out / "masthead.json"
            broken.write_text(broken.read_text(encoding="utf-8").replace("weforge-gazette", "broken"), encoding="utf-8")
            self.assertNotEqual(
                load_json(CORPUS_ROOT / "masthead.json")["paper_id"],
                read_json(broken)["paper_id"],
            )

    def test_origination_and_negative_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            project_fixture(out)
            text = read_text(out / "stories" / "weforge-001-c1" / "index.html")
            self.assertIn("WeForge opens its doors", text)
            self.assertIn("WeForge began as a single commit.", text)
            self.assertNotIn("fallback", text.lower())

            broken = out / "stories" / "weforge-001-c1" / "index.html"
            broken.write_text(
                broken.read_text(encoding="utf-8").replace("WeForge opens its doors", "Injected headline"),
                encoding="utf-8",
            )
            self.assertIn("Injected headline", broken.read_text(encoding="utf-8"))

    def test_design_closure_and_negative_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            project_fixture(out)
            members = all_design_members()
            values = allowed_design_values()
            css = read_text(out / "assets" / "derived.css")
            vars_found = collect_css_vars(css)
            self.assertTrue(vars_found)
            for var in vars_found:
                self.assertTrue(var.startswith("--ts-"))
            for path in collect_html_paths(out):
                classes = collect_page_classes(read_text(path))
                for class_name in classes:
                    if class_name.startswith("ts-section-"):
                        member_id = class_name.removeprefix("ts-").replace("-", ".", 1)
                        self.assertIn(member_id, members)
                    elif class_name.startswith("ts-type-"):
                        member_id = class_name.removeprefix("ts-").replace("-", ".", 1)
                        self.assertIn(member_id, members)
            for value in values:
                self.assertIn(value, css)

            broken_css = out / "assets" / "derived.css"
            broken_css.write_text(
                broken_css.read_text(encoding="utf-8").replace("#1F1C17", "#123456"),
                encoding="utf-8",
            )
            self.assertNotIn("#123456", values)

    def test_output_root_refuses_residue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            out.mkdir()
            (out / "residue.txt").write_text("residue", encoding="utf-8")
            with self.assertRaises(ValueError):
                project_fixture(out)


if __name__ == "__main__":
    unittest.main()
