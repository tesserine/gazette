"""Projection contract gates for gazette#13."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from jsonschema import ValidationError

from projection.core import (
    CHROME,
    DECLARED_PROJECTION_VALUES,
    DESIGN_COMMIT,
    DESIGN_VERSION,
    PROJECTION_VERSION,
    STRUCTURAL_RESET_ELEMENTS,
    _machine_paths,
    load_corpus as load_projection_corpus,
    project,
)
from tests.test_schemas import SUBSTRATE_CONTENT_TYPES, TELEMETRY_CONTENT_TYPES
from tests.test_substrate import offline_sibling_registry, validator_for

ROOT = Path(__file__).resolve().parents[1]
CORPUS_ROOT = ROOT / "examples" / "weforge-gazette"
DESIGN_ROOT = ROOT / "projection" / "design" / "v1"
CONTRACT_PATH = ROOT / "contracts" / "projection.md"
REQUIRED_SECTIONS = [
    "## Surface Inventory",
    "## Determinism",
    "## Origination",
    "## Machine Feeds",
    "## Design Consumption",
    "## Publication Routing",
    "## Conformance Criteria",
    "## Doctrine Trace",
]
CRITERION_IDS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "D1", "D2", "Q1", "Q2", "Q3", "Q4"]
EXPECTED_SURFACES = {
    "Front page",
    "Section page",
    "Edition page",
    "Story page",
    "Statistics dashboard",
    "Archive",
    "Machine feeds",
}
IGNORED_NON_RENDERED_TAGS = {"head", "link", "meta", "script", "style", "title"}
INLINE_TEXT_TAGS = {"a", "br", "code", "em", "span", "strong"}
RESET_SPACE_PROPERTIES = ("margin", "padding", "gap")
SPACE_CLOSED_PROPERTIES = re.compile(
    r"^(?:margin|padding)(?:-.+)?$|^(?:gap|row-gap|column-gap|border-spacing)$"
)
CSS_RULE_PATTERN = re.compile(r"([^{}]+)\{([^{}]+)\}", re.MULTILINE)
CSS_COMMENT_PATTERN = re.compile(r"/\*.*?\*/", re.DOTALL)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def project_fixture(root: Path) -> Path:
    output = root / "published"
    project(CORPUS_ROOT, DESIGN_ROOT, output)
    return output


def copy_fixture_corpus(root: Path) -> Path:
    corpus = root / "corpus"
    shutil.copytree(CORPUS_ROOT, corpus)
    return corpus


def copy_b5_distinct_ledger_key_corpus(root: Path) -> tuple[Path, str, str, str]:
    corpus = copy_fixture_corpus(root)
    ledger = read_json(corpus / "ledger.json")
    original_key = ledger["issues_published"][0]
    ledger_key = f"{original_key}-feed"
    edition_path = corpus / "editions" / f"{original_key}.json"
    edition = read_json(edition_path)
    edition_path.rename(corpus / "editions" / f"{ledger_key}.json")
    ledger["issues_published"][0] = ledger_key
    write_json(corpus / "ledger.json", ledger)
    story_id = next(member["story_id"] for member in edition["members"] if member["content_type"] == "story")
    return corpus, ledger_key, edition["edition_id"], story_id


def copy_configured_feed_location_corpus(root: Path) -> tuple[Path, str, str]:
    corpus = copy_fixture_corpus(root)
    masthead = read_json(corpus / "masthead.json")
    ledger = read_json(corpus / "ledger.json")
    ledger_location = "machine/archive-feed.json"
    telemetry_location = "machine/statistics-feed.json"
    (corpus / "machine").mkdir()
    (corpus / "ledger.json").rename(corpus / ledger_location)
    (corpus / "telemetry.json").rename(corpus / telemetry_location)
    masthead["ledger_location"] = ledger_location
    ledger["telemetry_location"] = telemetry_location
    write_json(corpus / "masthead.json", masthead)
    write_json(corpus / ledger_location, ledger)
    return corpus, ledger_location, telemetry_location


def copy_noncanonical_feed_location_corpus(root: Path) -> tuple[Path, str, str]:
    corpus, ledger_location, telemetry_location = copy_configured_feed_location_corpus(root)
    masthead = read_json(corpus / "masthead.json")
    ledger = read_json(corpus / ledger_location)
    masthead["editions_home"] = "editions/"
    masthead["ledger_location"] = f"./{ledger_location}"
    ledger["telemetry_location"] = f"./{telemetry_location}"
    write_json(corpus / "masthead.json", masthead)
    write_json(corpus / ledger_location, ledger)
    return corpus, ledger_location, telemetry_location


def copy_missing_section_description_corpus(root: Path) -> tuple[Path, dict, str]:
    corpus = copy_fixture_corpus(root)
    masthead = read_json(corpus / "masthead.json")
    section = next(item for item in masthead["sections"] if item["section_id"] == "operations")
    removed_description = section.pop("description")
    write_json(corpus / "masthead.json", masthead)
    return corpus, section, removed_description


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def relative_files(root: Path) -> dict[str, Path]:
    return {
        path.relative_to(root).as_posix(): path
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def check_tree_identical(first: Path, second: Path) -> list[str]:
    failures = []
    first_files = relative_files(first)
    second_files = relative_files(second)
    if set(first_files) != set(second_files):
        failures.append(f"path set differs: {sorted(set(first_files) ^ set(second_files))}")
    for relative_path in sorted(set(first_files) & set(second_files)):
        if first_files[relative_path].read_bytes() != second_files[relative_path].read_bytes():
            failures.append(f"bytes differ: {relative_path}")
    return failures


def check_contract_document(path: Path) -> list[str]:
    if not path.is_file():
        return [f"{path} is missing"]
    text = path.read_text(encoding="utf-8")
    failures = []
    for section in REQUIRED_SECTIONS:
        if section not in text:
            failures.append(f"missing section: {section}")
    for criterion_id in CRITERION_IDS:
        if not re.search(rf"\|\s*{criterion_id}\s*\|", text):
            failures.append(f"missing criterion row: {criterion_id}")
    if "[Surface Inventory](#surface-inventory)" not in text:
        failures.append("publication routing does not cite surface inventory")
    failures.extend(check_markdown_links(path, text))
    return failures


def check_markdown_links(path: Path, text: str) -> list[str]:
    failures = []
    headings = {
        anchor_for(match.group(1))
        for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", text, re.MULTILINE)
    }
    for label, target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", text):
        if target.startswith("http"):
            continue
        if target.startswith("#"):
            if target[1:] not in headings:
                failures.append(f"{label} links to missing {target}")
            continue
        path_text, _, fragment = target.partition("#")
        target_path = (path.parent / path_text).resolve()
        if not target_path.exists():
            failures.append(f"{label} links to missing {target}")
            continue
        if fragment:
            linked_text = target_path.read_text(encoding="utf-8")
            linked_headings = {
                anchor_for(match.group(1))
                for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", linked_text, re.MULTILINE)
            }
            if fragment not in linked_headings:
                failures.append(f"{label} links to missing {target}")
    return failures


def anchor_for(heading: str) -> str:
    anchor = heading.strip().lower()
    anchor = re.sub(r"`([^`]+)`", r"\1", anchor)
    anchor = re.sub(r"[^a-z0-9 -]", "", anchor)
    anchor = re.sub(r"\s+", "-", anchor)
    return anchor


def surface_inventory(text: str) -> list[dict[str, str]]:
    lines = text.splitlines()
    start = lines.index("| Surface | Route | Renders | Feed |")
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        cells = [cell.strip().strip("`") for cell in line.strip("|").split("|")]
        rows.append(dict(zip(["surface", "route", "renders", "feed"], cells)))
    return rows


def check_inventory(text: str) -> list[str]:
    rows = surface_inventory(text)
    failures = []
    surfaces = {row["surface"] for row in rows}
    if surfaces != EXPECTED_SURFACES:
        failures.append(f"surface set differs: {sorted(EXPECTED_SURFACES ^ surfaces)}")
    expected_types = set(SUBSTRATE_CONTENT_TYPES) | set(TELEMETRY_CONTENT_TYPES)
    declared = set()
    undefined = set()
    for row in rows:
        row_types = {value.strip().strip("`") for value in row["renders"].split(",")}
        declared |= row_types
        undefined |= row_types - expected_types
    if expected_types != declared:
        failures.append(f"type coverage differs: {sorted(expected_types ^ declared)}")
    if undefined:
        failures.append(f"undefined render types: {sorted(undefined)}")
    return failures


def load_corpus(root: Path) -> dict:
    masthead = read_json(root / "masthead.json")
    ledger = read_json(root / masthead["ledger_location"])
    paths = [Path("masthead.json"), Path(masthead["ledger_location"])]
    telemetry = None
    if ledger.get("telemetry_location"):
        paths.append(Path(ledger["telemetry_location"]))
        telemetry = read_json(root / ledger["telemetry_location"])
    editions = []
    for edition_id in ledger["issues_published"]:
        path = Path(masthead["editions_home"]) / f"{edition_id}.json"
        paths.append(path)
        editions.append(read_json(root / path))
    return {
        "masthead": masthead,
        "ledger": ledger,
        "telemetry": telemetry,
        "editions": editions,
        "paths": paths,
    }


def corpus_identity_sets(corpus: dict) -> dict[str, set[str]]:
    identities = {
        "edition": {edition["edition_id"] for edition in corpus["editions"]},
        "story": set(),
        "panel": set(),
        "metric": set(),
        "series": set(),
    }
    for edition in corpus["editions"]:
        for member in edition["members"]:
            if member["content_type"] == "story":
                identities["story"].add(member["story_id"])
            if member["content_type"] == "panel":
                identities["panel"].add(member["panel_id"])
    if corpus["telemetry"]:
        identities["metric"] = {metric["metric_id"] for metric in corpus["telemetry"]["metrics"]}
        identities["series"] = {series["series_id"] for series in corpus["telemetry"]["series"]}
    return identities


def check_feed_layer(output: Path, corpus_root: Path = CORPUS_ROOT) -> list[str]:
    failures = []
    try:
        published = load_corpus(output)
    except FileNotFoundError as exc:
        return [f"canonical path missing file: {exc.filename}"]
    registry = offline_sibling_registry()
    try:
        validator_for("masthead", registry=registry).validate(published["masthead"])
        validator_for("ledger", registry=registry).validate(published["ledger"])
        if published["telemetry"]:
            validator_for("telemetry", registry=registry).validate(published["telemetry"])
        for edition in published["editions"]:
            validator_for("edition", registry=registry).validate(edition)
    except ValidationError as exc:
        failures.append(f"feed validation failed: {exc.message}")

    original = load_corpus(corpus_root)
    for relative_path in original["paths"]:
        if (corpus_root / relative_path).read_bytes() != (output / relative_path).read_bytes():
            failures.append(f"feed is not byte-identical: {relative_path.as_posix()}")
    if corpus_identity_sets(original) != corpus_identity_sets(published):
        failures.append("feed coverage differs from corpus")
    if set(original["paths"]) != set(published["paths"]):
        failures.append("canonical path traversal differs")
    return failures


def check_rendered_completeness(output: Path, corpus_root: Path = CORPUS_ROOT) -> list[str]:
    failures = []
    corpus = load_corpus(corpus_root)
    has_telemetry = corpus["telemetry"] is not None
    for section in corpus["masthead"]["sections"]:
        require_file(failures, output / "sections" / section["section_id"] / "index.html", section["section_id"])
    for edition in corpus["editions"]:
        require_contains(failures, output / "editions" / edition["edition_id"] / "index.html", f'data-artifact-id="{edition["edition_id"]}"')
        for member in edition["members"]:
            if member["content_type"] == "story":
                require_contains(failures, output / "stories" / member["story_id"] / "index.html", f'data-artifact-id="{member["story_id"]}"')
            if has_telemetry and member["content_type"] == "panel":
                require_contains(failures, output / "statistics" / "index.html", f'data-artifact-id="{member["panel_id"]}"')
    if has_telemetry:
        for series in corpus["telemetry"]["series"]:
            require_contains(failures, output / "statistics" / "index.html", f'data-artifact-id="{series["series_id"]}"')
        for metric in corpus["telemetry"]["metrics"]:
            require_contains(failures, output / "statistics" / "index.html", f'data-artifact-id="{metric["metric_id"]}"')
    for thread in corpus["ledger"]["open_threads"]:
        require_contains(failures, output / "archive" / "index.html", thread["thread_id"])
    return failures


def check_cited_feeds_exist(output: Path) -> list[str]:
    published_feeds = published_feed_paths(output)
    failures = []
    for path, cited in cited_feed_strings(output):
        if cited not in published_feeds:
            failures.append(f"{path} cites missing feed: {cited}")
    return failures


def published_feed_paths(output: Path) -> set[str]:
    return {
        path.relative_to(output).as_posix()
        for path in sorted(output.rglob("*.json"))
        if path.is_file()
    }


def cited_feed_strings(output: Path) -> list[tuple[str, str]]:
    citations = []
    pattern = re.compile(r"<span>([^<]+\.json)</span>")
    for path in sorted(output.rglob("*.html")):
        for cited in pattern.findall(path.read_text(encoding="utf-8")):
            if "://" not in cited:
                citations.append((path.relative_to(output).as_posix(), cited))
    return citations


def require_file(failures: list[str], path: Path, label: str) -> None:
    if not path.is_file():
        failures.append(f"missing rendered artifact: {label}")


def require_contains(failures: list[str], path: Path, needle: str) -> None:
    if not path.is_file():
        failures.append(f"missing rendered file: {path}")
        return
    if needle not in path.read_text(encoding="utf-8"):
        failures.append(f"{path.relative_to(path.parents[2]).as_posix()} lacks {needle}")


class TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_style_or_script = False
        self.text: list[str] = []
        self.classes: list[str] = []
        self.inline_styles: list[str] = []
        self.tags: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.add(tag)
        if tag in {"style", "script"}:
            self.in_style_or_script = True
        attr_map = dict(attrs)
        if attr_map.get("class"):
            self.classes.extend(attr_map["class"].split())
        if attr_map.get("style"):
            self.inline_styles.append(attr_map["style"])

    def handle_endtag(self, tag: str) -> None:
        if tag in {"style", "script"}:
            self.in_style_or_script = False

    def handle_data(self, data: str) -> None:
        if self.in_style_or_script:
            return
        value = data.strip()
        if value:
            self.text.append(value)


def corpus_scalars(root: Path) -> set[str]:
    values: set[str] = set()
    for path in sorted(root.rglob("*.json")):
        walk_scalars(read_json(path), values)
    return values


def walk_scalars(value, values: set[str]) -> None:
    if isinstance(value, dict):
        for child in value.values():
            walk_scalars(child, values)
    elif isinstance(value, list):
        for child in value:
            walk_scalars(child, values)
    elif isinstance(value, bool):
        values.add("true" if value else "false")
    elif value is None:
        values.add("null")
    else:
        values.add(str(value))


def projection_values(output: Path) -> set[str]:
    values = set(DECLARED_PROJECTION_VALUES)
    values.update({PROJECTION_VERSION, DESIGN_VERSION, DESIGN_COMMIT})
    values.update(relative_files(output))
    return values


def check_origination(output: Path) -> list[str]:
    allowed = corpus_scalars(CORPUS_ROOT) | set(CHROME) | projection_values(output)
    failures = []
    for path in sorted(output.rglob("*.html")):
        parser = TextCollector()
        parser.feed(path.read_text(encoding="utf-8"))
        for value in parser.text:
            if value not in allowed:
                failures.append(f"{path.relative_to(output).as_posix()} has untraced text: {value}")
    return failures


def design_members() -> dict[str, str]:
    members = {}
    for member in read_json(DESIGN_ROOT / "tokens.json")["members"]:
        members[member["id"]] = member["value"]
    for member in read_json(DESIGN_ROOT / "type-scale.json")["members"]:
        members[member["id"]] = member["size"]
        members[f"{member['id']}.line-height"] = str(member["line_height"])
    for member in read_json(DESIGN_ROOT / "section-grammar.json")["members"]:
        members[member["id"]] = member["id"]
    return members


def class_to_member(class_name: str) -> str | None:
    if not class_name.startswith("ts-"):
        return None
    parts = class_name[3:].split("-")
    if parts[0] in {"color", "space", "stroke", "measure", "weight", "font", "type", "section"}:
        return parts[0] + "." + "-".join(parts[1:])
    return None


def parse_css_rules(css: str) -> list[tuple[set[str], dict[str, str]]]:
    rules: list[tuple[set[str], dict[str, str]]] = []
    for match in CSS_RULE_PATTERN.finditer(CSS_COMMENT_PATTERN.sub("", css)):
        selector_text, declaration_text = match.groups()
        selectors = {selector.strip() for selector in selector_text.split(",")}
        declarations: dict[str, str] = {}
        for declaration in declaration_text.split(";"):
            if ":" not in declaration:
                continue
            property_name, value = declaration.split(":", 1)
            declarations[property_name.strip()] = value.strip()
        rules.append((selectors, declarations))
    return rules


def element_declarations(rules: list[tuple[set[str], dict[str, str]]], element: str) -> dict[str, str]:
    declarations: dict[str, str] = {}
    for selectors, rule_declarations in rules:
        if element in selectors:
            declarations.update(rule_declarations)
    return declarations


def space_value_is_closed(value: str) -> bool:
    parts = value.split()
    return bool(parts) and all(
        part == "0" or re.fullmatch(r"var\(--ts-space-[a-z0-9-]+\)", part) for part in parts
    )


def check_design_closure(output: Path) -> list[str]:
    failures = []
    members = design_members()
    for member_file in ["tokens.json", "type-scale.json", "section-grammar.json"]:
        data = read_json(DESIGN_ROOT / member_file)
        canonical = data.get("x-tesserine-canonical", {})
        if canonical.get("version") != DESIGN_VERSION or DESIGN_COMMIT not in canonical.get("url", ""):
            failures.append(f"{member_file} lacks immutable citation")

    rendered_structure: set[str] = set()
    for path in sorted(output.rglob("*.html")):
        parser = TextCollector()
        parser.feed(path.read_text(encoding="utf-8"))
        rendered_structure |= parser.tags - IGNORED_NON_RENDERED_TAGS - INLINE_TEXT_TAGS
        if parser.inline_styles:
            failures.append(f"{path.relative_to(output).as_posix()} has inline style")
        for class_name in parser.classes:
            member = class_to_member(class_name)
            if member and member not in members:
                failures.append(f"{path.relative_to(output).as_posix()} uses off-substrate class {class_name}")

    css = (output / "assets" / "derived.css").read_text(encoding="utf-8")
    member_values = set(members.values())
    for declaration in re.finditer(r"([^{};]+):\s*([^;{}]+);", css):
        prop = declaration.group(1).strip()
        value = declaration.group(2).strip()
        if prop.startswith("--ts-"):
            if value not in member_values:
                failures.append(f"{prop} resolves to non-member value {value}")
            continue
        if re.search(r"#[0-9A-Fa-f]{3,6}\b|\b\d+(?:\.\d+)?(?:px|rem|ch)\b|(?:serif|monospace)", value) and "var(--ts-" not in value:
            failures.append(f"raw design literal in {prop}: {value}")

    rules = parse_css_rules(css)
    for tag in sorted(rendered_structure - set(STRUCTURAL_RESET_ELEMENTS)):
        failures.append(f"rendered structural element <{tag}> is not covered by the UA-spacing reset")
    for element in STRUCTURAL_RESET_ELEMENTS:
        declarations = element_declarations(rules, element)
        for property_name in RESET_SPACE_PROPERTIES:
            if declarations.get(property_name) != "0":
                failures.append(f"<{element}> does not reset {property_name} to explicit zero")
    table_declarations = element_declarations(rules, "table")
    if table_declarations.get("border-spacing") != "0":
        failures.append("<table> does not reset border-spacing to explicit zero")
    if table_declarations.get("border-collapse") != "collapse":
        failures.append("<table> does not collapse UA table spacing")
    for _, declarations in rules:
        for property_name, value in declarations.items():
            if SPACE_CLOSED_PROPERTIES.match(property_name) and not space_value_is_closed(value):
                failures.append(f"{property_name} uses {value!r}, not explicit zero or a space.* member")
    return failures


class ProjectionContractDocumentTests(unittest.TestCase):
    def test_projection_contract_structure_links_and_rows(self) -> None:
        self.assertEqual([], check_contract_document(CONTRACT_PATH))

    def test_contract_document_negative_rejects_dangling_link_and_missing_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "projection.md"
            text = CONTRACT_PATH.read_text(encoding="utf-8")
            text = text.replace("## Determinism\n", "")
            text += "\n[bad](missing.md)\n"
            copy.write_text(text, encoding="utf-8")
            failures = check_contract_document(copy)
            self.assertTrue(any("missing section" in failure for failure in failures))
            self.assertTrue(any("links to missing" in failure for failure in failures))


class ProjectionInventoryTests(unittest.TestCase):
    def test_surface_inventory_is_complete_against_content_type_lists(self) -> None:
        self.assertEqual([], check_inventory(CONTRACT_PATH.read_text(encoding="utf-8")))

    def test_inventory_negative_rejects_missing_and_undefined_types(self) -> None:
        text = CONTRACT_PATH.read_text(encoding="utf-8")
        text = text.replace("telemetry_payload", "invented_type", 1)
        failures = check_inventory(text)
        self.assertTrue(any("type coverage differs" in failure for failure in failures))
        self.assertTrue(any("undefined render types" in failure for failure in failures))


class ProjectionDeterminismTests(unittest.TestCase):
    def test_two_fixture_projections_are_byte_identical(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "first"
            second = root / "second"
            project(CORPUS_ROOT, DESIGN_ROOT, first)
            project(CORPUS_ROOT, DESIGN_ROOT, second)
            self.assertEqual([], check_tree_identical(first, second))

    def test_determinism_negative_names_deep_changed_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = project_fixture(root / "a")
            second = root / "b" / "published"
            shutil.copytree(first, second)
            target = second / "stories" / "weforge-001-c1" / "index.html"
            target.write_text(target.read_text(encoding="utf-8") + "varying", encoding="utf-8")
            self.assertIn("bytes differ: stories/weforge-001-c1/index.html", check_tree_identical(first, second))

    def test_projector_refuses_non_empty_output_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            output.mkdir()
            (output / "residue").write_text("state", encoding="utf-8")
            with self.assertRaises(ValueError):
                project(CORPUS_ROOT, DESIGN_ROOT, output)


class ProjectionFeedTests(unittest.TestCase):
    def test_feeds_validate_cover_the_paper_and_preserve_canonical_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            self.assertEqual([], check_feed_layer(output))

    def test_edition_page_citations_use_ledger_key_feed_when_internal_id_differs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus, ledger_key, edition_id, story_id = copy_b5_distinct_ledger_key_corpus(root / "distinct-key")
            output = root / "published"

            project(corpus, DESIGN_ROOT, output)

            cited_feed = f"editions/{ledger_key}.json"
            edition_page = output / "editions" / edition_id / "index.html"
            story_page = output / "stories" / story_id / "index.html"
            self.assertTrue((output / cited_feed).is_file())
            self.assertFalse((output / "editions" / f"{edition_id}.json").exists())
            self.assertIn(f"<span>Citation</span><span>{cited_feed}</span>", edition_page.read_text(encoding="utf-8"))
            self.assertIn(f"<span>Citation</span><span>{cited_feed}</span>", story_page.read_text(encoding="utf-8"))
            self.assertEqual([], check_cited_feeds_exist(output))
            self.assertEqual([], check_feed_layer(output, corpus))
            self.assertEqual([], check_rendered_completeness(output, corpus))

    def test_archive_and_statistics_citations_use_configured_feed_locations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus, ledger_location, telemetry_location = copy_configured_feed_location_corpus(
                root / "configured-feeds"
            )
            output = root / "published"

            project(corpus, DESIGN_ROOT, output)

            archive_page = output / "archive" / "index.html"
            statistics_page = output / "statistics" / "index.html"
            self.assertTrue((output / ledger_location).is_file())
            self.assertTrue((output / telemetry_location).is_file())
            self.assertFalse((output / "ledger.json").exists())
            self.assertFalse((output / "telemetry.json").exists())
            self.assertIn(
                f"<span>Citation</span><span>{ledger_location}</span>",
                archive_page.read_text(encoding="utf-8"),
            )
            self.assertIn(
                f"<span>Citation</span><span>{telemetry_location}</span>",
                statistics_page.read_text(encoding="utf-8"),
            )
            self.assertEqual([], check_cited_feeds_exist(output))
            self.assertEqual([], check_feed_layer(output, corpus))
            self.assertEqual([], check_rendered_completeness(output, corpus))

    def test_feed_citations_match_published_paths_for_noncanonical_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus, ledger_location, telemetry_location = copy_noncanonical_feed_location_corpus(
                root / "noncanonical-feeds"
            )
            output = root / "published"

            project(corpus, DESIGN_ROOT, output)

            published_feeds = published_feed_paths(output)
            cited_feeds = {cited for _, cited in cited_feed_strings(output)}
            machine_paths = set(_machine_paths(load_projection_corpus(corpus)))
            self.assertEqual(published_feeds, machine_paths)
            self.assertEqual(published_feeds, cited_feeds)
            self.assertIn(ledger_location, cited_feeds)
            self.assertIn(telemetry_location, cited_feeds)
            self.assertNotIn(f"./{ledger_location}", cited_feeds)
            self.assertNotIn(f"./{telemetry_location}", cited_feeds)
            self.assertTrue(any(feed.startswith("editions/") for feed in cited_feeds))
            self.assertFalse(any(feed.startswith("editions//") for feed in cited_feeds))
            self.assertEqual([], check_cited_feeds_exist(output))
            self.assertEqual([], check_feed_layer(output, corpus))

    def test_feed_path_guard_rejects_absolute_and_parent_escaping_paths(self) -> None:
        cases = [
            ("ledger_location", lambda corpus: (corpus / "masthead.json", "ledger_location", str(corpus / "ledger.json"))),
            ("telemetry_location", lambda corpus: (corpus / "ledger.json", "telemetry_location", "../telemetry.json")),
            ("editions_home", lambda corpus: (corpus / "masthead.json", "editions_home", "../editions")),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index, (label, mutate) in enumerate(cases):
                with self.subTest(label=label):
                    corpus = copy_fixture_corpus(root / f"case-{index}")
                    path, field, value = mutate(corpus)
                    payload = read_json(path)
                    payload[field] = value
                    write_json(path, payload)
                    with self.assertRaisesRegex(ValueError, label):
                        project(corpus, DESIGN_ROOT, root / f"out-{index}")

            corpus = copy_fixture_corpus(root / "case-edition-key")
            ledger = read_json(corpus / "ledger.json")
            ledger["issues_published"][0] = "../outside"
            write_json(corpus / "ledger.json", ledger)
            with self.assertRaisesRegex(ValueError, "edition key"):
                project(corpus, DESIGN_ROOT, root / "out-edition-key")

    def test_feed_path_guard_rejects_reserved_generated_output_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = copy_fixture_corpus(root / "route-collision")
            masthead = read_json(corpus / "masthead.json")
            ledger = read_json(corpus / "ledger.json")
            collision = Path("archive/index.html")
            (corpus / collision.parent).mkdir()
            write_json(corpus / collision, ledger)
            (corpus / "ledger.json").unlink()
            masthead["ledger_location"] = collision.as_posix()
            write_json(corpus / "masthead.json", masthead)

            with self.assertRaisesRegex(ValueError, "reserved generated output path"):
                project(corpus, DESIGN_ROOT, root / "published")

    def test_feed_negative_rejects_removed_panel_and_broken_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing_panel = project_fixture(root / "missing-panel")
            edition = read_json(missing_panel / "editions" / "002.json")
            edition["members"] = [member for member in edition["members"] if member["content_type"] != "panel"]
            (missing_panel / "editions" / "002.json").write_text(json.dumps(edition, indent=2), encoding="utf-8")
            panel_failures = check_feed_layer(missing_panel)
            self.assertTrue(any("feed is not byte-identical" in failure for failure in panel_failures))
            self.assertTrue(any("feed coverage differs" in failure for failure in panel_failures))

            broken_entry = project_fixture(root / "broken-entry")
            (broken_entry / "masthead.json").unlink()
            entry_failures = check_feed_layer(broken_entry)
            self.assertTrue(any("canonical path missing file" in failure for failure in entry_failures))

    def test_cited_feed_negative_rejects_edition_id_feed_for_ledger_keyed_corpus(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus, ledger_key, edition_id, story_id = copy_b5_distinct_ledger_key_corpus(root / "distinct-key")
            output = root / "published"
            project(corpus, DESIGN_ROOT, output)

            expected_feed = f"editions/{ledger_key}.json"
            missing_feed = f"editions/{edition_id}.json"
            for page in [
                output / "editions" / edition_id / "index.html",
                output / "stories" / story_id / "index.html",
            ]:
                page.write_text(
                    page.read_text(encoding="utf-8").replace(expected_feed, missing_feed),
                    encoding="utf-8",
                )

            failures = check_cited_feeds_exist(output)
            self.assertTrue(any(f"cites missing feed: {missing_feed}" in failure for failure in failures))

    def test_cited_feed_negative_rejects_default_names_for_configured_feed_locations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus, ledger_location, telemetry_location = copy_configured_feed_location_corpus(
                root / "configured-feeds"
            )
            output = root / "published"
            project(corpus, DESIGN_ROOT, output)

            replacements = [
                (output / "archive" / "index.html", ledger_location, "ledger.json"),
                (output / "statistics" / "index.html", telemetry_location, "telemetry.json"),
            ]
            for path, configured, default in replacements:
                path.write_text(
                    path.read_text(encoding="utf-8").replace(configured, default),
                    encoding="utf-8",
                )

            failures = check_cited_feeds_exist(output)
            self.assertTrue(any("cites missing feed: ledger.json" in failure for failure in failures))
            self.assertTrue(any("cites missing feed: telemetry.json" in failure for failure in failures))

    def test_cited_feed_negative_rejects_raw_joined_edition_feed_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus, ledger_location, _ = copy_noncanonical_feed_location_corpus(root / "raw-join-feeds")
            ledger = read_json(corpus / ledger_location)
            edition_key = ledger["issues_published"][0]
            edition = read_json(corpus / "editions" / f"{edition_key}.json")
            story_id = next(member["story_id"] for member in edition["members"] if member["content_type"] == "story")
            output = root / "published"
            project(corpus, DESIGN_ROOT, output)

            expected_feed = f"editions/{edition_key}.json"
            raw_joined_feed = f"editions//{edition_key}.json"
            for page in [
                output / "editions" / edition["edition_id"] / "index.html",
                output / "stories" / story_id / "index.html",
            ]:
                page.write_text(
                    page.read_text(encoding="utf-8").replace(expected_feed, raw_joined_feed),
                    encoding="utf-8",
                )

            failures = check_cited_feeds_exist(output)
            self.assertTrue(any(f"cites missing feed: {raw_joined_feed}" in failure for failure in failures))

    def test_telemetry_absent_corpus_omits_dashboard_and_has_no_missing_cited_feed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = copy_fixture_corpus(root / "telemetry-absent")
            ledger = read_json(corpus / "ledger.json")
            ledger.pop("telemetry_location")
            write_json(corpus / "ledger.json", ledger)
            (corpus / "telemetry.json").unlink()

            output = root / "published"
            project(corpus, DESIGN_ROOT, output)

            self.assertFalse((output / "statistics" / "index.html").exists())
            self.assertEqual([], check_rendered_completeness(output, corpus))
            self.assertEqual([], check_feed_layer(output, corpus))
            self.assertEqual([], check_cited_feeds_exist(output))


class ProjectionRenderedCompletenessTests(unittest.TestCase):
    def test_every_fixture_artifact_has_its_declared_rendered_surface(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            self.assertEqual([], check_rendered_completeness(output))

    def test_section_page_renders_when_optional_description_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus, section, removed_description = copy_missing_section_description_corpus(
                root / "missing-section-description"
            )
            output = root / "published"

            validator_for("section").validate(section)
            project(corpus, DESIGN_ROOT, output)

            section_page = output / "sections" / section["section_id"] / "index.html"
            self.assertTrue(section_page.is_file())
            page_text = section_page.read_text(encoding="utf-8")
            self.assertIn(f'data-artifact-id="{section["section_id"]}"', page_text)
            self.assertIn(f"<span>{section['name']}</span>", page_text)
            self.assertNotIn(removed_description, page_text)
            self.assertEqual([], check_rendered_completeness(output, corpus))

    def test_rendered_route_guard_rejects_identifier_route_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = [
                (
                    "section_id",
                    lambda corpus: (
                        corpus / "masthead.json",
                        lambda payload: payload["sections"][0].__setitem__("section_id", "../../outside"),
                    ),
                ),
                (
                    "edition_id",
                    lambda corpus: (
                        corpus / "editions" / "001.json",
                        lambda payload: payload.__setitem__("edition_id", "../../outside"),
                    ),
                ),
                (
                    "story_id",
                    lambda corpus: (
                        corpus / "editions" / "001.json",
                        lambda payload: payload["members"][0].__setitem__("story_id", "../../outside"),
                    ),
                ),
            ]
            for index, (label, target) in enumerate(cases):
                with self.subTest(label=label):
                    corpus = copy_fixture_corpus(root / f"route-{index}")
                    path, mutate = target(corpus)
                    payload = read_json(path)
                    mutate(payload)
                    write_json(path, payload)
                    with self.assertRaisesRegex(ValueError, label):
                        project(corpus, DESIGN_ROOT, root / f"out-route-{index}")

    def test_rendered_route_guard_rejects_duplicate_artifact_route_identity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            duplicate_edition = copy_fixture_corpus(root / "duplicate-edition")
            ledger = read_json(duplicate_edition / "ledger.json")
            edition = read_json(duplicate_edition / "editions" / "001.json")
            duplicate_key = "001-copy"
            ledger["issues_published"].append(duplicate_key)
            write_json(duplicate_edition / "ledger.json", ledger)
            write_json(duplicate_edition / "editions" / f"{duplicate_key}.json", edition)
            validator_for("ledger").validate(ledger)
            validator_for("edition").validate(edition)
            output = root / "out-duplicate-edition"
            with self.assertRaisesRegex(ValueError, r"duplicate rendered route: editions/001/index\.html"):
                project(duplicate_edition, DESIGN_ROOT, output)
            self.assertFalse(any(output.rglob("*")))

            duplicate_story = copy_fixture_corpus(root / "duplicate-story")
            source_edition = read_json(duplicate_story / "editions" / "001.json")
            story = next(member for member in source_edition["members"] if member["content_type"] == "story")
            target_path = duplicate_story / "editions" / "002.json"
            target_edition = read_json(target_path)
            target_edition["members"].append(story)
            write_json(target_path, target_edition)
            validator_for("edition").validate(target_edition)
            output = root / "out-duplicate-story"
            with self.assertRaisesRegex(
                ValueError,
                r"duplicate rendered route: stories/weforge-001-c1/index\.html",
            ):
                project(duplicate_story, DESIGN_ROOT, output)
            self.assertFalse(any(output.rglob("*")))

    def test_rendered_completeness_negative_rejects_deleted_story_and_quiet_edition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            shutil.rmtree(output / "stories" / "weforge-001-c1")
            shutil.rmtree(output / "editions" / "004")
            failures = check_rendered_completeness(output)
            self.assertTrue(any("weforge-001-c1" in failure or "004" in failure for failure in failures))


class ProjectionOriginationTests(unittest.TestCase):
    def test_rendered_text_traces_to_corpus_chrome_or_projection_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            self.assertEqual([], check_origination(output))

    def test_origination_negative_rejects_fabricated_sentence_statistic_and_headline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            target = output / "index.html"
            text = target.read_text(encoding="utf-8")
            target.write_text(text.replace("</main>", "<p>Fabricated sentence</p><p>999999</p><p>Invented headline</p></main>"), encoding="utf-8")
            failures = check_origination(output)
            self.assertTrue(any("Fabricated sentence" in failure for failure in failures))
            self.assertTrue(any("999999" in failure for failure in failures))
            self.assertTrue(any("Invented headline" in failure for failure in failures))


class ProjectionDesignClosureTests(unittest.TestCase):
    def test_rendered_values_close_over_vendored_design_members(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            self.assertEqual([], check_design_closure(output))

    def test_design_closure_negative_rejects_stripped_ua_spacing_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            css = output / "assets" / "derived.css"
            text = css.read_text(encoding="utf-8")
            stripped = text.replace("  margin: 0;\n  padding: 0;\n  gap: 0;\n", "")
            self.assertNotEqual(text, stripped)
            css.write_text(stripped, encoding="utf-8")
            failures = check_design_closure(output)
            self.assertTrue(any("does not reset margin to explicit zero" in failure for failure in failures))

    def test_design_closure_negative_rejects_hex_px_and_off_grammar_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = project_fixture(Path(tmp))
            css = output / "assets" / "derived.css"
            css.write_text(css.read_text(encoding="utf-8") + "\n.bad { color: #123456; margin: 13px; }\n", encoding="utf-8")
            page = output / "index.html"
            page.write_text(page.read_text(encoding="utf-8").replace("ts-section-entry", "ts-section-invented", 1), encoding="utf-8")
            failures = check_design_closure(output)
            self.assertTrue(any("#123456" in failure for failure in failures))
            self.assertTrue(any("13px" in failure for failure in failures))
            self.assertTrue(any("ts-section-invented" in failure for failure in failures))


if __name__ == "__main__":
    unittest.main()
