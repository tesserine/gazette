from __future__ import annotations

import argparse
import html
import json
import shutil
from pathlib import Path
from typing import Any

PROJECTION_VERSION = "1.0.0"
DESIGN_COMMIT = "bd9a7e4"
DESIGN_VERSION = "1.0.0"
DESIGN_CANONICAL_BASE = (
    "https://raw.githubusercontent.com/tesserine/commons/"
    f"{DESIGN_COMMIT}/design/v1"
)
DESIGN_FILES = {
    "tokens": "tokens.json",
    "type_scale": "type-scale.json",
    "section_grammar": "section-grammar.json",
}
STRUCTURAL_RESET_ELEMENTS = (
    "html",
    "body",
    "header",
    "main",
    "section",
    "article",
    "aside",
    "nav",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "p",
    "blockquote",
    "figure",
    "figcaption",
    "ul",
    "ol",
    "li",
    "dl",
    "dt",
    "dd",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "th",
    "td",
)

CHROME = frozenset(
    {
        "Archive",
        "Archive Gaps Reported",
        "Archive gaps reported",
        "Cadence",
        "Chronicle",
        "Citation",
        "Committed",
        "Covered",
        "Date",
        "Design commit",
        "Design version",
        "Direction",
        "Edition",
        "Editions",
        "Feeds",
        "Headline",
        "History begins",
        "Kind",
        "Last issue",
        "Lede",
        "Limits",
        "Machine entry",
        "Metric",
        "Metrics",
        "Movement",
        "Name",
        "Note",
        "Omitted",
        "Open threads",
        "Panel",
        "Panels",
        "Prior record",
        "Projection version",
        "Published",
        "Qualified claim",
        "Record",
        "Section",
        "Sections",
        "Series",
        "Source",
        "Statistics",
        "Story",
        "Stories",
        "Summary",
        "Telemetry",
        "Thread",
        "Title",
        "Unit",
        "Unresolved",
        "Value",
    }
)

DECLARED_PROJECTION_VALUES = frozenset(
    {
        PROJECTION_VERSION,
        DESIGN_VERSION,
        DESIGN_COMMIT,
        "masthead.json",
        "ledger.json",
        "telemetry.json",
        "assets/derived.css",
        f"{DESIGN_CANONICAL_BASE}/tokens.json",
        f"{DESIGN_CANONICAL_BASE}/type-scale.json",
        f"{DESIGN_CANONICAL_BASE}/section-grammar.json",
    }
)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def _contained_path(root: Path, relative_path: Path | str, label: str) -> Path:
    path = Path(relative_path)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"{label} must be a relative path contained by {root}: {path}")
    resolved = (root / path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{label} escapes {root}: {path}") from exc
    return resolved


def _route_component(value: str, label: str) -> str:
    if value in {"", ".", ".."} or "/" in value or "\\" in value:
        raise ValueError(f"{label} must be a single route component: {value}")
    return value


def _canonical_url(filename: str) -> str:
    return f"{DESIGN_CANONICAL_BASE}/{filename}"


def load_design(design_root: Path) -> dict[str, dict[str, Any]]:
    design = {}
    for key, filename in DESIGN_FILES.items():
        payload = _read_json(design_root / filename)
        canonical = payload.get("x-tesserine-canonical", {})
        expected = {"url": _canonical_url(filename), "version": DESIGN_VERSION}
        if canonical != expected:
            raise ValueError(f"{filename} does not cite {expected}")
        if payload.get("version") != DESIGN_VERSION:
            raise ValueError(f"{filename} is not version {DESIGN_VERSION}")
        design[key] = payload
    return design


def load_corpus(corpus_root: Path) -> dict[str, Any]:
    corpus_root = Path(corpus_root).resolve()
    masthead = _read_json(_contained_path(corpus_root, "masthead.json", "masthead location"))
    feed_paths = _published_feed_paths(masthead)
    ledger = _read_json(_contained_path(corpus_root, feed_paths["ledger"], "ledger_location"))
    feed_paths = _published_feed_paths(masthead, ledger)
    telemetry = None
    if "telemetry" in feed_paths:
        telemetry = _read_json(_contained_path(corpus_root, feed_paths["telemetry"], "telemetry_location"))
    _contained_path(corpus_root, masthead["editions_home"], "editions_home")
    editions = []
    for edition_key in ledger["issues_published"]:
        edition = _read_json(
            _contained_path(
                corpus_root,
                feed_paths[f"edition:{edition_key}"],
                f"edition key {edition_key}",
            )
        )
        editions.append({"key": edition_key, "edition": edition})
    return {
        "root": corpus_root,
        "masthead": masthead,
        "ledger": ledger,
        "telemetry": telemetry,
        "editions": editions,
    }


def project(
    corpus_root: Path | str,
    design_root: Path | str,
    output_root: Path | str,
) -> None:
    corpus_root = Path(corpus_root).resolve()
    design_root = Path(design_root).resolve()
    output_root = Path(output_root).resolve()

    if output_root.exists() and any(output_root.iterdir()):
        raise ValueError(f"output root {output_root} must be empty")
    output_root.mkdir(parents=True, exist_ok=True)

    design = load_design(design_root)
    corpus = load_corpus(corpus_root)
    pages = _pages(corpus)

    _guard_duplicate_rendered_routes(pages)
    _guard_reserved_output_paths(corpus, pages)
    _copy_machine_layer(corpus, output_root)
    _write_text(output_root / "assets" / "derived.css", build_derived_css(design))
    for relative_path, title, artifact, body in pages:
        destination = _contained_path(output_root, relative_path, "rendered route")
        _write_text(
            destination,
            _document(corpus["masthead"]["name"], title, artifact, body),
        )


def _guard_duplicate_rendered_routes(pages: list[tuple[str, str, str, str]]) -> None:
    seen: dict[Path, str] = {}
    for relative_path, title, artifact, _ in pages:
        rendered_route = Path(relative_path)
        if rendered_route in seen:
            raise ValueError(
                "duplicate rendered route: "
                f"{rendered_route.as_posix()} from {seen[rendered_route]} and {title} ({artifact})"
            )
        seen[rendered_route] = f"{title} ({artifact})"


def _guard_reserved_output_paths(corpus: dict[str, Any], pages: list[tuple[str, str, str, str]]) -> None:
    generated_paths = [Path("assets/derived.css")]
    generated_paths.extend(Path(relative_path) for relative_path, _, _, _ in pages)
    for feed_path in _machine_feed_paths(corpus):
        for generated_path in generated_paths:
            if _paths_overlap(feed_path, generated_path):
                raise ValueError(
                    "machine feed path collides with reserved generated output path: "
                    f"{feed_path.as_posix()} conflicts with {generated_path.as_posix()}"
                )


def _paths_overlap(first: Path, second: Path) -> bool:
    return first == second or _is_relative_to(first, second) or _is_relative_to(second, first)


def _is_relative_to(path: Path, possible_parent: Path) -> bool:
    try:
        path.relative_to(possible_parent)
    except ValueError:
        return False
    return path != possible_parent


def _published_feed_paths(masthead: dict[str, Any], ledger: dict[str, Any] | None = None) -> dict[str, Path]:
    paths = {
        "masthead": Path("masthead.json"),
        "ledger": Path(masthead["ledger_location"]),
    }
    if ledger is None:
        return paths
    if ledger.get("telemetry_location"):
        paths["telemetry"] = Path(ledger["telemetry_location"])
    for edition_key in ledger["issues_published"]:
        paths[f"edition:{edition_key}"] = Path(masthead["editions_home"]) / f"{edition_key}.json"
    return paths


def _machine_feed_paths(corpus: dict[str, Any]) -> list[Path]:
    masthead = corpus["masthead"]
    ledger = corpus["ledger"]
    return list(_published_feed_paths(masthead, ledger).values())


def _copy_machine_layer(corpus: dict[str, Any], output_root: Path) -> None:
    root = corpus["root"]
    for relative_path in _machine_feed_paths(corpus):
        source = _contained_path(root, relative_path, f"feed source {relative_path}")
        destination = _contained_path(output_root, relative_path, f"feed destination {relative_path}")
        _copy_file(source, destination)


def _pages(corpus: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    feed_paths = _published_feed_paths(corpus["masthead"], corpus["ledger"])
    pages = [
        ("index.html", corpus["masthead"]["name"], feed_paths["masthead"].as_posix(), _front_page(corpus)),
        ("archive/index.html", "Archive", feed_paths["ledger"].as_posix(), _archive_page(corpus)),
    ]
    if corpus["telemetry"]:
        pages.append(
            (
                "statistics/index.html",
                "Statistics",
                feed_paths["telemetry"].as_posix(),
                _statistics_page(corpus),
            )
        )
    for section in sorted(corpus["masthead"]["sections"], key=lambda item: item["section_id"]):
        section_id = _route_component(section["section_id"], "section_id")
        pages.append(
            (
                f"sections/{section_id}/index.html",
                section["name"],
                "masthead.json",
                _section_page(corpus, section),
            )
        )
    for edition_record in corpus["editions"]:
        edition = edition_record["edition"]
        edition_id = _route_component(edition["edition_id"], "edition_id")
        feed = feed_paths[f"edition:{edition_record['key']}"].as_posix()
        pages.append(
            (
                f"editions/{edition_id}/index.html",
                edition["title"],
                feed,
                _edition_page(edition),
            )
        )
        for member in edition["members"]:
            if member["content_type"] == "story":
                story_id = _route_component(member["story_id"], "story_id")
                pages.append(
                    (
                        f"stories/{story_id}/index.html",
                        member["headline"],
                        feed,
                        _story_page(member),
                    )
                )
    return sorted(pages, key=lambda item: item[0])


def _document(paper_name: str, title: str, artifact: str, body: str) -> str:
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            '  <meta charset="utf-8">',
            f"  <title>{_e(title)}</title>",
            '  <link rel="stylesheet" href="/assets/derived.css">',
            "</head>",
            '<body class="ts-section-surface">',
            '  <header class="ts-section-masthead">',
            f'    <h1 class="ts-type-display ts-weight-structure"><span>{_e(paper_name)}</span></h1>',
            f'    <p class="ts-type-caption ts-color-ink-muted"><span>Record</span><span>{_e(artifact)}</span></p>',
            "  </header>",
            body,
            '  <footer class="ts-section-colophon">',
            f'    <p class="ts-type-caption ts-color-ink-muted"><span>Projection version</span><span>{PROJECTION_VERSION}</span></p>',
            f'    <p class="ts-type-caption ts-color-ink-muted"><span>Design commit</span><span>{DESIGN_COMMIT}</span></p>',
            f'    <p class="ts-type-caption ts-color-ink-muted"><span>Design version</span><span>{DESIGN_VERSION}</span></p>',
            f'    <p class="ts-type-caption ts-color-reference"><span>Citation</span><span>{_e(artifact)}</span></p>',
            "  </footer>",
            "</body>",
            "</html>",
            "",
        ]
    )


def _front_page(corpus: dict[str, Any]) -> str:
    masthead = corpus["masthead"]
    ledger = corpus["ledger"]
    return _main(
        {"data-artifact-type": "masthead", "data-artifact-id": masthead["paper_id"]},
        [
            _entry("Machine entry", ["masthead.json"]),
            _entry("Chronicle", [ledger["chronicle"]]),
            _entry("Sections", [section["name"] for section in masthead["sections"]]),
            _entry("Editions", ledger["issues_published"]),
            _entry("Feeds", _machine_paths(corpus)),
        ],
    )


def _section_page(corpus: dict[str, Any], section: dict[str, Any]) -> str:
    values = [section["section_id"], section["name"]]
    description = section.get("description")
    if description is not None:
        values.append(description)
    for edition_record in corpus["editions"]:
        edition = edition_record["edition"]
        for member in edition["members"]:
            if member.get("section_id") == section["section_id"]:
                values.append(member.get("headline") or member.get("title"))
    return _main(
        {"data-artifact-type": "section", "data-artifact-id": section["section_id"]},
        [_entry("Section", values)],
    )


def _edition_page(edition: dict[str, Any]) -> str:
    parts = [
        _entry("Edition", [edition["edition_id"], edition["date"], edition["title"]]),
    ]
    for member in edition["members"]:
        identity = member.get("story_id") or member.get("panel_id")
        title = member.get("headline") or member.get("title")
        parts.append(_entry(member["content_type"].title(), [identity, title]))
    parts.append(_coverage(edition["coverage_accounting"]))
    return _main(
        {"data-artifact-type": "edition", "data-artifact-id": edition["edition_id"]},
        parts,
    )


def _story_page(story: dict[str, Any]) -> str:
    parts = [
        _entry(
            "Story",
            [
                story["story_id"],
                story["kind"],
                story["section_id"],
                story["headline"],
                story["body"],
            ],
        )
    ]
    for claim in story.get("qualified_claims", []):
        parts.append(
            _entry(
                "Qualified claim",
                [claim["claim_id"], claim["statement"], claim["limits"]],
            )
        )
    return _main(
        {"data-artifact-type": "story", "data-artifact-id": story["story_id"]},
        parts,
    )


def _statistics_page(corpus: dict[str, Any]) -> str:
    telemetry = corpus["telemetry"] or {"metrics": [], "series": [], "ledes": []}
    parts = []
    for metric in telemetry["metrics"]:
        source = metric["source"]
        parts.append(
            _entry(
                "Metric",
                [
                    metric["metric_id"],
                    metric["name"],
                    metric["unit"],
                    source["label"],
                    source["pointer"],
                    metric["cadence"],
                ],
                {"data-artifact-type": "metric", "data-artifact-id": metric["metric_id"]},
            )
        )
    for series in telemetry["series"]:
        values = [
            series["series_id"],
            series["metric_id"],
            series["history_begins"],
            series["prior_record"],
        ]
        for sample in series["samples"]:
            values.extend([sample["observed"], sample["value"]])
            if sample.get("edition_id"):
                values.append(sample["edition_id"])
        parts.append(
            _entry(
                "Series",
                values,
                {"data-artifact-type": "series", "data-artifact-id": series["series_id"]},
            )
        )
    for edition_record in corpus["editions"]:
        edition = edition_record["edition"]
        for member in edition["members"]:
            if member["content_type"] != "panel":
                continue
            payload = member["telemetry_payload"]
            values = [member["panel_id"], member["section_id"], member["title"]]
            values.extend(payload.get("series_ids", []))
            if payload.get("note"):
                values.append(payload["note"])
            parts.append(
                _entry(
                    "Panel",
                    values,
                    {"data-artifact-type": "panel", "data-artifact-id": member["panel_id"]},
                )
            )
    for lede in telemetry.get("ledes", []):
        movement = lede["movement"]
        parts.append(
            _entry(
                "Lede",
                [
                    lede["lede_id"],
                    lede["series_id"],
                    movement["from_observed"],
                    movement["to_observed"],
                    movement["direction"],
                    lede["story_id"],
                    lede["edition_id"],
                ],
            )
        )
    return _main({"data-artifact-type": "telemetry", "data-artifact-id": "telemetry"}, parts)


def _archive_page(corpus: dict[str, Any]) -> str:
    ledger = corpus["ledger"]
    parts = [
        _entry("Archive", [ledger["chronicle"], ledger["last_issue"]]),
        _entry("Editions", ledger["issues_published"]),
    ]
    for thread in ledger["open_threads"]:
        parts.append(_entry("Thread", [thread["thread_id"], thread["summary"], thread["origin_issue"]]))
    for covered in ledger["covered"]:
        parts.append(_entry("Covered", [covered["candidate_id"], covered["issue_id"], covered["headline"]]))
    return _main({"data-artifact-type": "ledger", "data-artifact-id": "ledger"}, parts)


def _coverage(coverage: dict[str, Any]) -> str:
    values: list[Any] = [coverage["summary"]]
    for key in ("committed", "published", "unresolved", "archive_gaps_reported"):
        values.append(key.replace("_", " ").title())
        values.extend(coverage[key])
    for omission in coverage["omitted"]:
        values.extend([omission["candidate_id"], omission["reason"], omission["disposition"]])
        if omission.get("thread_id"):
            values.append(omission["thread_id"])
    return _entry("Summary", values)


def _main(attributes: dict[str, str], parts: list[str]) -> str:
    attrs = " ".join(f'{_a(key)}="{_a(value)}"' for key, value in sorted(attributes.items()))
    return "\n".join([f"  <main {attrs}>", *parts, "  </main>"])


def _entry(
    label: str,
    values: list[Any],
    attributes: dict[str, str] | None = None,
) -> str:
    attrs = " ".join(f'{_a(key)}="{_a(value)}"' for key, value in sorted((attributes or {}).items()))
    attr_text = f" {attrs}" if attrs else ""
    open_tag = f'    <section class="ts-section-entry"{attr_text}>'
    lines = [
        open_tag,
        f'      <h2 class="ts-type-title ts-weight-structure"><span>{_e(label)}</span></h2>',
    ]
    for value in values:
        lines.append(f'      <p class="ts-type-body ts-weight-text"><span>{_e(_scalar_text(value))}</span></p>')
    lines.append("    </section>")
    return "\n".join(lines)


def _machine_paths(corpus: dict[str, Any]) -> list[str]:
    masthead = corpus["masthead"]
    ledger = corpus["ledger"]
    return [path.as_posix() for path in _published_feed_paths(masthead, ledger).values()]


def build_derived_css(design: dict[str, dict[str, Any]]) -> str:
    lines = [":root {"]
    for member in design["tokens"]["members"]:
        lines.append(f"  --ts-{_class_suffix(member['id'])}: {member['value']};")
    for member in design["type_scale"]["members"]:
        suffix = _class_suffix(member["id"])
        lines.append(f"  --ts-{suffix}-size: {member['size']};")
        lines.append(f"  --ts-{suffix}-line-height: {member['line_height']};")
    lines.append("}")
    lines.extend(_ua_spacing_reset_lines())
    lines.extend(
        [
            "body {",
            "  background: var(--ts-color-paper);",
            "  color: var(--ts-color-ink);",
            "  font-family: var(--ts-font-text);",
            "  font-size: var(--ts-type-body-size);",
            "  line-height: var(--ts-type-body-line-height);",
            "  max-width: var(--ts-measure-reading);",
            "}",
            "a { color: var(--ts-color-reference); }",
            "h2, p { margin-block-start: var(--ts-space-line); }",
            ".ts-section-surface { padding: var(--ts-space-line); }",
            ".ts-section-masthead { border-bottom-width: var(--ts-stroke-hairline); border-bottom-style: solid; border-bottom-color: var(--ts-color-rule); padding-bottom: var(--ts-space-line); margin-bottom: var(--ts-space-double); }",
            ".ts-section-masthead p, .ts-section-colophon p { margin-block-start: var(--ts-space-half); }",
            ".ts-section-entry, .ts-section-evidence { margin-bottom: var(--ts-space-double); }",
            ".ts-section-colophon { border-top-width: var(--ts-stroke-hairline); border-top-style: solid; border-top-color: var(--ts-color-rule); padding-top: var(--ts-space-line); margin-top: var(--ts-space-double); }",
            ".ts-color-ink-muted { color: var(--ts-color-ink-muted); }",
            ".ts-color-reference { color: var(--ts-color-reference); }",
            ".ts-weight-text { font-weight: var(--ts-weight-text); }",
            ".ts-weight-structure { font-weight: var(--ts-weight-structure); }",
        ]
    )
    for member in design["type_scale"]["members"]:
        suffix = _class_suffix(member["id"])
        lines.append(
            f".ts-{suffix} {{ font-size: var(--ts-{suffix}-size); line-height: var(--ts-{suffix}-line-height); }}"
        )
    for member in design["section_grammar"]["members"]:
        lines.append(f".ts-{_class_suffix(member['id'])} {{ display: block; }}")
    return "\n".join(lines) + "\n"


def _ua_spacing_reset_lines() -> list[str]:
    selectors = [f"{element}," for element in STRUCTURAL_RESET_ELEMENTS[:-1]]
    selectors.append(f"{STRUCTURAL_RESET_ELEMENTS[-1]} {{")
    return [
        *selectors,
        "  margin: 0;",
        "  padding: 0;",
        "  gap: 0;",
        "}",
        "table { border-collapse: collapse; border-spacing: 0; }",
    ]


def _class_suffix(member_id: str) -> str:
    return member_id.replace(".", "-")


def _e(value: str) -> str:
    return html.escape(value, quote=False)


def _a(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _scalar_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    return str(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m projection")
    parser.add_argument("corpus_root", type=Path)
    parser.add_argument("output_root", type=Path)
    parser.add_argument(
        "--design-root",
        type=Path,
        default=Path(__file__).resolve().parent / "design" / "v1",
    )
    args = parser.parse_args(argv)
    project(args.corpus_root, args.design_root, args.output_root)
    return 0
