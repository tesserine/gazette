"""Design contract gates for gazette#14."""

from __future__ import annotations

import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from tests.test_projection import (
    TextCollector,
    check_design_closure,
    parse_css_rules,
    project_fixture,
)

CONTRAST_FLOOR = 4.5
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
