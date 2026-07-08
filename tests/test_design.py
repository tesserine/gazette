"""Design contract gates for gazette#14."""

from __future__ import annotations

import importlib
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from projection.core import DESIGN_COMMIT, DESIGN_VERSION
from tests.test_projection import (
    ROOT,
    TextCollector,
    check_design_closure,
    check_markdown_links,
    parse_css_rules,
    project_fixture,
)

DESIGN_CONTRACT_PATH = ROOT / "contracts" / "design.md"
DESIGN_REQUIRED_SECTIONS = [
    "## Discipline",
    "## Declared Substrate",
    "## Floors",
    "## The Design Reckoning",
    "## Obligations of a New Surface",
    "## Conformance Criteria",
    "## Doctrine Trace",
]
CONFORMANCE_HEADER = "| ID | Layer | Kind | Deciding assay or gate | Grounding principles | Reckoning locus |"
CONFORMANCE_IDS = ["DS1", "DF1", "DF2", "DF3", "DF4", "DF5", "DR1"]
KIND_VOCABULARY = {"checkable", "reckonable"}
TEST_REFERENCE = re.compile(r"tests/([a-z_]+)\.py::([A-Za-z]+)")
CONTRAST_FLOOR = 4.5


def conformance_rows(text: str) -> list[dict[str, str]] | None:
    lines = text.splitlines()
    if CONFORMANCE_HEADER not in lines:
        return None
    start = lines.index(CONFORMANCE_HEADER)
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows.append(dict(zip(["id", "layer", "kind", "deciding", "principles", "locus"], cells)))
    return rows


def check_design_contract_document(path: Path) -> list[str]:
    if not path.is_file():
        return [f"{path} is missing"]
    text = path.read_text(encoding="utf-8")
    failures = []
    for section in DESIGN_REQUIRED_SECTIONS:
        if section not in text:
            failures.append(f"missing section: {section}")
    rows = conformance_rows(text)
    if rows is None:
        failures.append("missing conformance table header")
        rows = []
    row_ids = [row.get("id", "") for row in rows]
    if row_ids != CONFORMANCE_IDS:
        failures.append(f"conformance ids {row_ids} are not {CONFORMANCE_IDS}")
    for row in rows:
        row_id = row.get("id", "?")
        kind = row.get("kind", "")
        deciding = row.get("deciding", "")
        principles = row.get("principles", "")
        locus = row.get("locus", "")
        if kind not in KIND_VOCABULARY:
            failures.append(f"{row_id}: kind {kind!r} is outside checkable|reckonable")
            continue
        if kind == "checkable":
            references = TEST_REFERENCE.findall(deciding)
            if not references:
                failures.append(f"{row_id}: checkable row names no deciding assay")
            for module_name, class_name in references:
                try:
                    module = importlib.import_module(f"tests.{module_name}")
                except ModuleNotFoundError:
                    failures.append(f"{row_id}: deciding assay tests/{module_name}.py does not resolve")
                    continue
                if not isinstance(getattr(module, class_name, None), type):
                    failures.append(
                        f"{row_id}: deciding assay tests/{module_name}.py::{class_name} does not resolve"
                    )
            for cell_name, cell in [("principles", principles), ("locus", locus)]:
                if cell != "—":
                    failures.append(f"{row_id}: checkable row spends judgment in its {cell_name} cell: {cell!r}")
        else:
            if deciding in {"", "—"}:
                failures.append(f"{row_id}: reckonable row binds no gate")
            if TEST_REFERENCE.search(deciding):
                failures.append(f"{row_id}: reckonable row is decided by a test reference: {deciding!r}")
            if principles in {"", "—"}:
                failures.append(f"{row_id}: reckonable row names no grounding principles")
            if locus in {"", "—"}:
                failures.append(f"{row_id}: reckonable row names no reckoning locus")
    commits = set(
        re.findall(r"raw\.githubusercontent\.com/tesserine/commons/([0-9a-f]{7,40})/design/v1", text)
    )
    if commits != {DESIGN_COMMIT}:
        failures.append(f"declared design citation commits {sorted(commits)} are not [{DESIGN_COMMIT!r}]")
    versions = set(re.findall(r"semver `([^`]+)`", text))
    if versions != {DESIGN_VERSION}:
        failures.append(f"declared design semver {sorted(versions)} is not [{DESIGN_VERSION!r}]")
    failures.extend(check_markdown_links(path, text))
    return failures


def mutated_design_document_failures(mutate) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "design.md"
        copy.write_text(mutate(DESIGN_CONTRACT_PATH.read_text(encoding="utf-8")), encoding="utf-8")
        return check_design_contract_document(copy)


def blank_dr1_principles(text: str) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("| DR1 |"):
            cells = line.strip("|").split("|")
            cells[4] = " — "
            lines[index] = "|" + "|".join(cells) + "|"
    return "\n".join(lines) + "\n"


class DesignContractDocumentTests(unittest.TestCase):
    def test_design_contract_structure_typed_table_citation_and_links(self) -> None:
        self.assertEqual([], check_design_contract_document(DESIGN_CONTRACT_PATH))

    def test_document_negative_rejects_kind_outside_the_vocabulary(self) -> None:
        failures = mutated_design_document_failures(
            lambda text: text.replace("| checkable |", "| vibes |", 1)
        )
        self.assertTrue(any("outside checkable|reckonable" in failure for failure in failures))

    def test_document_negative_rejects_blanked_and_unresolved_deciding_cells(self) -> None:
        failures = mutated_design_document_failures(
            lambda text: text.replace(
                "| `tests/test_design.py::DesignContrastFloorTests` |", "| — |", 1
            ).replace("DesignSemanticsFloorTests", "NoSuchFloorTests")
        )
        self.assertTrue(any("DF1: checkable row names no deciding assay" in failure for failure in failures))
        self.assertTrue(
            any("tests/test_design.py::NoSuchFloorTests does not resolve" in failure for failure in failures)
        )

    def test_document_negative_rejects_blanked_reckonable_principles(self) -> None:
        failures = mutated_design_document_failures(blank_dr1_principles)
        self.assertTrue(
            any("DR1: reckonable row names no grounding principles" in failure for failure in failures)
        )

    def test_document_negative_rejects_dropped_section_and_dangling_link(self) -> None:
        failures = mutated_design_document_failures(
            lambda text: text.replace("## Floors\n", "") + "\n[bad](missing.md)\n"
        )
        self.assertTrue(any("missing section: ## Floors" in failure for failure in failures))
        self.assertTrue(any("links to missing" in failure for failure in failures))
ELEMENT_SELECTOR = re.compile(r"[a-z][a-z0-9]*")
CLASS_SELECTOR = re.compile(r"\.[a-z0-9-]+")
SECTIONING_TAGS = {"main", "section", "article", "aside", "nav"}


def rendered_pages(output: Path) -> list[Path]:
    return sorted(output.rglob("*.html"))


def collect_rendered_usage(output: Path) -> tuple[set[str], set[str]]:
    used_classes: set[str] = set()
    rendered_tags: set[str] = set()
    for path in rendered_pages(output):
        collector = TextCollector()
        collector.feed(path.read_text(encoding="utf-8"))
        used_classes.update(collector.classes)
        rendered_tags |= collector.tags
    return used_classes, rendered_tags


def custom_properties(rules: list[tuple[set[str], dict[str, str]]]) -> dict[str, str]:
    properties: dict[str, str] = {}
    for selectors, declarations in rules:
        if ":root" in selectors:
            properties.update(
                {name: value for name, value in declarations.items() if name.startswith("--")}
            )
    return properties


def resolve_color(value: str, properties: dict[str, str]) -> str | None:
    reference = re.fullmatch(r"var\((--[a-z0-9-]+)\)", value.strip())
    resolved = properties.get(reference.group(1)) if reference else value.strip()
    if resolved is not None and re.fullmatch(r"#[0-9A-Fa-f]{6}", resolved):
        return resolved.upper()
    return None


def relative_luminance(hex_color: str) -> float:
    channels = [int(hex_color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(first_hex: str, second_hex: str) -> float:
    first = relative_luminance(first_hex)
    second = relative_luminance(second_hex)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def check_contrast_floor(output: Path) -> list[str]:
    failures: list[str] = []
    used_classes, rendered_tags = collect_rendered_usage(output)
    rules = parse_css_rules((output / "assets" / "derived.css").read_text(encoding="utf-8"))
    properties = custom_properties(rules)

    foregrounds: dict[str, str] = {}
    backgrounds: dict[str, str] = {}
    for selectors, declarations in rules:
        painted = {
            name: declarations[name]
            for name in ("color", "background", "background-color")
            if name in declarations
        }
        if not painted:
            continue
        for selector in sorted(selectors):
            if selector == ":root":
                continue
            if ELEMENT_SELECTOR.fullmatch(selector):
                if selector not in rendered_tags:
                    continue
            elif CLASS_SELECTOR.fullmatch(selector):
                if selector[1:] not in used_classes:
                    continue
            else:
                failures.append(f"selector {selector!r} paints color outside the enumerable forms")
                continue
            if "color" in painted:
                foregrounds[selector] = painted["color"]
            for name in ("background", "background-color"):
                if name in painted:
                    backgrounds[selector] = painted[name]

    pairings: set[tuple[str, str]] = set()
    for foreground_selector, foreground_value in sorted(foregrounds.items()):
        foreground = resolve_color(foreground_value, properties)
        if foreground is None:
            failures.append(f"{foreground_selector} color {foreground_value} resolves to no member color")
            continue
        for background_selector, background_value in sorted(backgrounds.items()):
            background = resolve_color(background_value, properties)
            if background is None:
                failures.append(
                    f"{background_selector} background {background_value} resolves to no member color"
                )
                continue
            pairings.add((foreground, background))
            ratio = contrast_ratio(foreground, background)
            if ratio < CONTRAST_FLOOR:
                failures.append(
                    f"{foreground_selector} color {foreground} on {background_selector} background "
                    f"{background} measures {ratio:.2f}, below the 4.5:1 floor"
                )

    paper = resolve_color("var(--ts-color-paper)", properties)
    for label, name in [("ink on paper", "--ts-color-ink"), ("muted ink on paper", "--ts-color-ink-muted")]:
        member = properties.get(name)
        if paper is None or member is None or (member.upper(), paper) not in pairings:
            failures.append(f"enumerated pairings lack {label}")
    return failures


class SemanticsCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.lang: str | None = None
        self.in_title = False
        self.title_text: list[str] = []
        self.landmarks: list[str] = []
        self.heading_levels: list[int] = []
        self.sectioning_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "html":
            self.lang = dict(attrs).get("lang")
        if tag == "title":
            self.in_title = True
        if tag == "header" and self.sectioning_depth == 0:
            self.landmarks.append("banner")
        if tag == "footer" and self.sectioning_depth == 0:
            self.landmarks.append("contentinfo")
        if tag == "main":
            self.landmarks.append("main")
        if tag in SECTIONING_TAGS:
            self.sectioning_depth += 1
        if re.fullmatch(r"h[1-6]", tag):
            self.heading_levels.append(int(tag[1]))

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        if tag in SECTIONING_TAGS:
            self.sectioning_depth -= 1

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_text.append(data)


def check_semantics_floor(output: Path) -> list[str]:
    pages = rendered_pages(output)
    if not pages:
        return ["no projected pages: the semantics floor has nothing to hold"]
    failures: list[str] = []
    for path in pages:
        page = path.relative_to(output).as_posix()
        collector = SemanticsCollector()
        collector.feed(path.read_text(encoding="utf-8"))
        if not (collector.lang or "").strip():
            failures.append(f"{page}: document language: the root element declares no lang")
        if collector.landmarks != ["banner", "main", "contentinfo"]:
            found = " ".join(collector.landmarks) or "none"
            failures.append(
                f"{page}: landmark structure: {found} is not banner main contentinfo in the record's order"
            )
        levels = collector.heading_levels
        if levels.count(1) != 1:
            failures.append(f"{page}: heading order: {levels.count(1)} h1 headings instead of exactly one")
        elif levels[0] != 1:
            failures.append(f"{page}: heading order: the first heading is h{levels[0]}, not the h1 identity line")
        for previous, current in zip(levels, levels[1:]):
            if current > previous + 1:
                failures.append(
                    f"{page}: heading order: h{previous} is followed by h{current}, skipping a level"
                )
        if not "".join(collector.title_text).strip():
            failures.append(f"{page}: titled page: the title is empty or missing")
    return failures


class DesignContrastFloorTests(unittest.TestCase):
    def test_every_used_text_background_pairing_meets_the_declared_floor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            self.assertEqual([], check_contrast_floor(output))

    def test_contrast_negative_rejects_on_substrate_rule_ink_on_a_used_class(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            css = output / "assets" / "derived.css"
            css.write_text(
                css.read_text(encoding="utf-8") + ".ts-type-body { color: var(--ts-color-rule); }\n",
                encoding="utf-8",
            )
            self.assertEqual([], check_design_closure(output))
            failures = check_contrast_floor(output)
            self.assertTrue(
                any(
                    ".ts-type-body" in failure and "1.40" in failure and "below the 4.5:1 floor" in failure
                    for failure in failures
                )
            )

    def test_contrast_negative_rejects_enumeration_missing_the_named_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            css = output / "assets" / "derived.css"
            text = css.read_text(encoding="utf-8")
            stripped = text.replace(".ts-color-ink-muted { color: var(--ts-color-ink-muted); }\n", "")
            self.assertNotEqual(text, stripped)
            css.write_text(stripped, encoding="utf-8")
            failures = check_contrast_floor(output)
            self.assertTrue(any("muted ink on paper" in failure for failure in failures))


class DesignSemanticsFloorTests(unittest.TestCase):
    def test_every_projected_page_holds_the_four_semantics_facts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            self.assertEqual([], check_semantics_floor(output))

    def test_semantics_negative_rejects_stripped_document_language(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            page = output / "index.html"
            text = page.read_text(encoding="utf-8")
            stripped = text.replace('<html lang="en">', "<html>")
            self.assertNotEqual(text, stripped)
            page.write_text(stripped, encoding="utf-8")
            failures = check_semantics_floor(output)
            self.assertTrue(any("index.html: document language" in failure for failure in failures))

    def test_semantics_negative_rejects_removed_main_landmark(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            page = output / "archive" / "index.html"
            text = page.read_text(encoding="utf-8")
            stripped = re.sub(r"  <main [^>]*>\n", "", text).replace("  </main>\n", "")
            self.assertNotEqual(text, stripped)
            page.write_text(stripped, encoding="utf-8")
            failures = check_semantics_floor(output)
            self.assertTrue(any("archive/index.html: landmark structure" in failure for failure in failures))

    def test_semantics_negative_rejects_heading_level_skip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            page = output / "index.html"
            text = page.read_text(encoding="utf-8")
            skipped = text.replace('<h2 class="ts-type-title', '<h4 class="ts-type-title', 1).replace(
                "</h2>", "</h4>", 1
            )
            self.assertNotEqual(text, skipped)
            page.write_text(skipped, encoding="utf-8")
            failures = check_semantics_floor(output)
            self.assertTrue(
                any("index.html: heading order" in failure and "skip" in failure for failure in failures)
            )


if __name__ == "__main__":
    unittest.main()
