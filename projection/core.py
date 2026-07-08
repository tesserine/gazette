from __future__ import annotations

import argparse
import json
import os
import shutil
from dataclasses import dataclass
from html import escape
from pathlib import Path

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


@dataclass(frozen=True)
class DesignSet:
    root: Path
    files: dict[str, dict]
    members_by_id: dict[str, dict]
    canonical_pairs: dict[str, tuple[str, str]]


@dataclass(frozen=True)
class Corpus:
    root: Path
    masthead: dict
    ledger: dict
    telemetry: dict
    editions: list[dict]
    sections_by_id: dict[str, dict]
    stories_by_id: dict[str, dict]
    panels_by_id: dict[str, dict]
    stories_by_section: dict[str, list[tuple[str, dict]]]
    panels_by_section: dict[str, list[tuple[str, dict]]]


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _copy_file(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)


def _rel_href(from_path: Path, target: Path) -> str:
    return os.path.relpath(target, start=from_path.parent).replace(os.sep, "/")


def _canonical_url(filename: str) -> str:
    return f"{DESIGN_CANONICAL_BASE}/{filename}"


def load_design(design_root: Path) -> DesignSet:
    files: dict[str, dict] = {}
    members_by_id: dict[str, dict] = {}
    canonical_pairs: dict[str, tuple[str, str]] = {}

    for key, filename in DESIGN_FILES.items():
        path = design_root / filename
        payload = _read_json(path)
        if payload.get("version") != DESIGN_VERSION:
            raise ValueError(f"{path} has unexpected version {payload.get('version')!r}")
        canonical = payload.get("x-tesserine-canonical")
        expected = (_canonical_url(filename), DESIGN_VERSION)
        if not isinstance(canonical, dict):
            raise ValueError(f"{path} lacks x-tesserine-canonical provenance")
        actual = (canonical.get("url"), canonical.get("version"))
        if actual != expected:
            raise ValueError(f"{path} provenance {actual!r} does not match {expected!r}")
        if payload.get("family") != key.replace("_", "-"):
            raise ValueError(f"{path} family does not match {key}")
        files[key] = payload
        canonical_pairs[key] = expected
        for member in payload.get("members", []):
            members_by_id[member["id"]] = member

    return DesignSet(
        root=design_root,
        files=files,
        members_by_id=members_by_id,
        canonical_pairs=canonical_pairs,
    )


def load_corpus(corpus_root: Path) -> Corpus:
    masthead = _read_json(corpus_root / "masthead.json")
    ledger = _read_json(corpus_root / masthead["ledger_location"])
    telemetry = {}
    telemetry_location = ledger.get("telemetry_location")
    if telemetry_location:
        telemetry = _read_json(corpus_root / telemetry_location)

    sections_by_id = {section["section_id"]: section for section in masthead["sections"]}
    editions: list[dict] = []
    for edition_id in ledger["issues_published"]:
        editions.append(
            _read_json(corpus_root / masthead["editions_home"] / f"{edition_id}.json")
        )

    stories_by_id: dict[str, dict] = {}
    panels_by_id: dict[str, dict] = {}
    stories_by_section: dict[str, list[tuple[str, dict]]] = {
        section_id: [] for section_id in sections_by_id
    }
    panels_by_section: dict[str, list[tuple[str, dict]]] = {
        section_id: [] for section_id in sections_by_id
    }

    for edition in editions:
        edition_id = edition["edition_id"]
        for member in edition["members"]:
            section_id = member["section_id"]
            if member["content_type"] == "story":
                stories_by_id[member["story_id"]] = member
                stories_by_section.setdefault(section_id, []).append((edition_id, member))
            elif member["content_type"] == "panel":
                panels_by_id[member["panel_id"]] = member
                panels_by_section.setdefault(section_id, []).append((edition_id, member))

    return Corpus(
        root=corpus_root,
        masthead=masthead,
        ledger=ledger,
        telemetry=telemetry,
        editions=editions,
        sections_by_id=sections_by_id,
        stories_by_id=stories_by_id,
        panels_by_id=panels_by_id,
        stories_by_section=stories_by_section,
        panels_by_section=panels_by_section,
    )


def build_derived_css(design: DesignSet) -> str:
    tokens = design.files["tokens"]["members"]
    type_scale = design.files["type_scale"]["members"]

    lines = [":root {"]
    for member in tokens:
        lines.append(f"  --ts-{member['id'].replace('.', '-')}: {member['value']};")
    for step in type_scale:
        ident = step["id"].replace(".", "-")
        lines.append(f"  --ts-{ident}-size: {step['size']};")
        lines.append(f"  --ts-{ident}-line-height: {step['line_height']};")
    lines.append("}")
    lines.extend(
        [
            "html, body {",
            "  margin: 0;",
            "  min-height: 100%;",
            "}",
            "body {",
            "  background: var(--ts-color-paper);",
            "  color: var(--ts-color-ink);",
            "  font-family: var(--ts-font-text);",
            "  font-size: var(--ts-type-body-size);",
            "  line-height: var(--ts-type-body-line-height);",
            "}",
            "a {",
            "  color: var(--ts-color-reference);",
            "  text-underline-offset: 0.12em;",
            "}",
            ".page {",
            "  padding: var(--ts-space-double) var(--ts-space-line);",
            "}",
            ".page-frame {",
            "  max-width: var(--ts-measure-reading);",
            "  margin-inline: auto;",
            "}",
            ".site-nav {",
            "  display: flex;",
            "  flex-wrap: wrap;",
            "  gap: var(--ts-space-half) var(--ts-space-line);",
            "  margin-bottom: var(--ts-space-line);",
            "}",
            ".site-nav a {",
            "  color: var(--ts-color-reference);",
            "}",
            ".site-nav .feeds {",
            "  margin-left: auto;",
            "}",
            ".ts-section-surface {",
            "  display: block;",
            "}",
            ".ts-section-masthead {",
            "  padding-bottom: var(--ts-space-line);",
            "  border-bottom: var(--ts-stroke-hairline) solid var(--ts-color-rule);",
            "}",
            ".ts-section-masthead h1 {",
            "  margin: 0;",
            "}",
            ".ts-section-lede {",
            "  margin-top: var(--ts-space-double);",
            "  margin-bottom: var(--ts-space-double);",
            "}",
            ".ts-section-entry, .ts-section-evidence {",
            "  padding-block: var(--ts-space-double);",
            "  border-top: var(--ts-stroke-hairline) solid var(--ts-color-rule);",
            "}",
            ".ts-section-entry h2, .ts-section-entry h3, .ts-section-evidence h2 {",
            "  margin-top: 0;",
            "}",
            ".ts-section-evidence table {",
            "  width: 100%;",
            "  border-collapse: collapse;",
            "}",
            ".ts-section-evidence th, .ts-section-evidence td {",
            "  text-align: left;",
            "  vertical-align: top;",
            "  padding: var(--ts-space-quarter) var(--ts-space-half);",
            "  border-top: var(--ts-stroke-hairline) solid var(--ts-color-rule);",
            "}",
            ".ts-section-evidence .machine {",
            "  font-family: var(--ts-font-machine);",
            "}",
            ".ts-section-colophon {",
            "  padding-top: var(--ts-space-line);",
            "  margin-top: var(--ts-space-double);",
            "  border-top: var(--ts-stroke-hairline) solid var(--ts-color-rule);",
            "  color: var(--ts-color-ink-muted);",
            "  font-size: var(--ts-type-caption-size);",
            "  line-height: var(--ts-type-caption-line-height);",
            "}",
            ".ts-type-display {",
            "  font-size: var(--ts-type-display-size);",
            "  line-height: var(--ts-type-display-line-height);",
            "  font-weight: var(--ts-weight-structure);",
            "  margin: 0;",
            "}",
            ".ts-type-title {",
            "  font-size: var(--ts-type-title-size);",
            "  line-height: var(--ts-type-title-line-height);",
            "  font-weight: var(--ts-weight-structure);",
            "  margin: 0 0 var(--ts-space-half) 0;",
            "}",
            ".ts-type-heading {",
            "  font-size: var(--ts-type-heading-size);",
            "  line-height: var(--ts-type-heading-line-height);",
            "  font-weight: var(--ts-weight-structure);",
            "  margin: 0 0 var(--ts-space-quarter) 0;",
            "}",
            ".ts-type-subhead {",
            "  font-size: var(--ts-type-subhead-size);",
            "  line-height: var(--ts-type-subhead-line-height);",
            "  font-weight: var(--ts-weight-text);",
            "  margin: 0;",
            "}",
            ".ts-type-body {",
            "  font-size: var(--ts-type-body-size);",
            "  line-height: var(--ts-type-body-line-height);",
            "  font-weight: var(--ts-weight-text);",
            "}",
            ".ts-type-caption {",
            "  font-size: var(--ts-type-caption-size);",
            "  line-height: var(--ts-type-caption-line-height);",
            "  font-weight: var(--ts-weight-text);",
            "}",
            ".quiet-note {",
            "  color: var(--ts-color-ink-muted);",
            "}",
            ".timeline, .inventory, .feed-list, .claim-list, .thread-list {",
            "  list-style: none;",
            "  margin: 0;",
            "  padding: 0;",
            "}",
            ".timeline > li, .inventory > li, .feed-list > li, .claim-list > li, .thread-list > li {",
            "  margin-top: var(--ts-space-half);",
            "}",
            ".metadata {",
            "  color: var(--ts-color-ink-muted);",
            "  font-size: var(--ts-type-caption-size);",
            "  line-height: var(--ts-type-caption-line-height);",
            "}",
        ]
    )
    return "\n".join(lines) + "\n"


def project(corpus_root: Path | str, design_root: Path | str, output_root: Path | str) -> None:
    corpus_root = Path(corpus_root).resolve()
    design_root = Path(design_root).resolve()
    output_root = Path(output_root).resolve()

    if output_root.exists():
        if any(output_root.iterdir()):
            raise ValueError(f"output root {output_root} must be empty")
    else:
        output_root.mkdir(parents=True, exist_ok=True)

    design = load_design(design_root)
    corpus = load_corpus(corpus_root)

    _copy_corpus_feeds(corpus, output_root)
    _write_text(output_root / "assets" / "derived.css", build_derived_css(design))
    _write_text(output_root / "index.html", render_index_page(corpus, output_root))

    for section in corpus.masthead["sections"]:
        _write_text(
            output_root / "sections" / section["section_id"] / "index.html",
            render_section_page(corpus, section, output_root),
        )

    for edition in corpus.editions:
        _write_text(
            output_root / "editions" / edition["edition_id"] / "index.html",
            render_edition_page(corpus, edition, output_root),
        )

    for story_id in sorted(corpus.stories_by_id):
        _write_text(
            output_root / "stories" / story_id / "index.html",
            render_story_page(corpus, story_id, output_root),
        )

    _write_text(output_root / "statistics" / "index.html", render_statistics_page(corpus, output_root))
    _write_text(output_root / "archive" / "index.html", render_archive_page(corpus, output_root))


def _copy_corpus_feeds(corpus: Corpus, output_root: Path) -> None:
    _copy_file(corpus.root / "masthead.json", output_root / "masthead.json")
    _copy_file(corpus.root / corpus.masthead["ledger_location"], output_root / "ledger.json")
    telemetry_location = corpus.ledger.get("telemetry_location")
    if telemetry_location:
        _copy_file(corpus.root / telemetry_location, output_root / "telemetry.json")
    for edition_id in corpus.ledger["issues_published"]:
        _copy_file(
            corpus.root / corpus.masthead["editions_home"] / f"{edition_id}.json",
            output_root / "editions" / f"{edition_id}.json",
        )


def render_index_page(corpus: Corpus, output_root: Path) -> str:
    body = []
    body.append('<section class="ts-section-masthead">')
    body.append(f'  <h1 class="ts-type-display">{escape(corpus.masthead["name"])}</h1>')
    body.append(
        "  <p class=\"ts-type-subhead quiet-note\">"
        f"{escape(corpus.masthead['paper_id'])} · projected from the corpus root"
        "</p>"
    )
    body.append("</section>")
    body.append('<section class="ts-section-lede">')
    body.append(
        "  <p class=\"ts-type-subhead\">"
        "The published paper is read first by section, then by edition, then by story or panel."
        "</p>"
    )
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Sections</h2>')
    body.append('  <ul class="inventory">')
    for section in corpus.masthead["sections"]:
        section_path = output_root / "sections" / section["section_id"] / "index.html"
        body.append("    <li>")
        body.append(
            f'      <a href="{_rel_href(output_root / "index.html", section_path)}">'
            f"{escape(section['name'])}</a>"
        )
        body.append(f'      <div class="metadata">{escape(section["description"])}</div>')
        body.append("    </li>")
    body.append("  </ul>")
    body.append("</section>")

    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Editions</h2>')
    body.append('  <ul class="inventory">')
    for edition in corpus.editions:
        edition_path = output_root / "editions" / edition["edition_id"] / "index.html"
        body.append("    <li>")
        body.append(
            f'      <a href="{_rel_href(output_root / "index.html", edition_path)}">'
            f"{escape(edition['edition_id'])}: {escape(edition['title'])}</a>"
        )
        body.append("    </li>")
    body.append("  </ul>")
    body.append("</section>")

    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Machine feeds</h2>')
    body.append('  <ul class="feed-list">')
    for feed in [
        "masthead.json",
        "ledger.json",
        "telemetry.json",
        *[f"editions/{edition['edition_id']}.json" for edition in corpus.editions],
    ]:
        feed_path = output_root / feed
        body.append(
            f'    <li><a href="{_rel_href(output_root / "index.html", feed_path)}">'
            f"{escape(feed)}</a></li>"
        )
    body.append("  </ul>")
    body.append("</section>")
    return _page_shell(
        corpus,
        output_root / "index.html",
        output_root,
        "The WeForge Gazette",
        "".join(body),
        design_links=True,
    )


def render_section_page(corpus: Corpus, section: dict, output_root: Path) -> str:
    section_id = section["section_id"]
    page_path = output_root / "sections" / section_id / "index.html"
    entries = corpus.stories_by_section.get(section_id, [])
    panels = corpus.panels_by_section.get(section_id, [])
    body = []
    body.append('<section class="ts-section-masthead">')
    body.append(f'  <h1 class="ts-type-display">{escape(section["name"])}</h1>')
    body.append(f'  <p class="ts-type-subhead quiet-note">{escape(section["description"])}</p>')
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Stories</h2>')
    body.append('  <ul class="inventory">')
    if entries:
        for edition_id, story in entries:
            story_path = output_root / "stories" / story["story_id"] / "index.html"
            body.append("    <li>")
            body.append(
                f'      <a href="{_rel_href(page_path, story_path)}">{escape(story["headline"])}</a>'
            )
            body.append(
                f'      <div class="metadata">{escape(edition_id)} · {escape(story["story_id"])}</div>'
            )
            body.append("    </li>")
    else:
        body.append("    <li class=\"quiet-note\">No stories in this section.</li>")
    body.append("  </ul>")
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Panels</h2>')
    body.append('  <ul class="inventory">')
    if panels:
        for edition_id, panel in panels:
            body.append("    <li>")
            body.append(f'      <div>{escape(panel["title"])}</div>')
            body.append(
                f'      <div class="metadata">{escape(edition_id)} · {escape(panel["panel_id"])}</div>'
            )
            body.append("    </li>")
    else:
        body.append("    <li class=\"quiet-note\">No panels in this section.</li>")
    body.append("  </ul>")
    body.append("</section>")
    return _page_shell(
        corpus,
        page_path,
        output_root,
        f'{section["name"]} · The WeForge Gazette',
        "".join(body),
    )


def render_edition_page(corpus: Corpus, edition: dict, output_root: Path) -> str:
    page_path = output_root / "editions" / edition["edition_id"] / "index.html"
    body = []
    body.append('<section class="ts-section-masthead">')
    body.append(f'  <h1 class="ts-type-display">{escape(edition["title"])}</h1>')
    body.append(
        f'  <p class="ts-type-subhead quiet-note">Edition {escape(edition["edition_id"])} · '
        f'{escape(edition["date"])}'
        "</p>"
    )
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Coverage accounting</h2>')
    body.append("  <dl>")
    for label in ["committed", "published", "omitted", "unresolved", "archive_gaps_reported", "summary"]:
        body.append(f"    <dt class=\"metadata\">{escape(label.replace('_', ' '))}</dt>")
        value = edition["coverage_accounting"][label]
        if isinstance(value, list):
            if value and isinstance(value[0], dict):
                rendered = "<ul class=\"inventory\">"
                for item in value:
                    rendered += (
                        "<li>"
                        f"{escape(item.get('candidate_id', ''))}"
                        f"{' · ' + escape(item.get('reason', '')) if item.get('reason') else ''}"
                        f"{' · ' + escape(item.get('disposition', '')) if item.get('disposition') else ''}"
                        f"{' · ' + escape(item.get('thread_id', '')) if item.get('thread_id') else ''}"
                        "</li>"
                    )
                rendered += "</ul>"
            else:
                rendered = ", ".join(escape(str(item)) for item in value) or "none"
        else:
            rendered = escape(str(value))
        body.append(f'    <dd>{rendered}</dd>')
    body.append("  </dl>")
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Members</h2>')
    for member in edition["members"]:
        body.append('  <article class="ts-section-entry">')
        if member["content_type"] == "story":
            story_path = output_root / "stories" / member["story_id"] / "index.html"
            body.append(
                f'    <h3 class="ts-type-heading"><a href="{_rel_href(page_path, story_path)}">'
                f"{escape(member['headline'])}</a></h3>"
            )
            body.append(
                f'    <p class="metadata">{escape(member["story_id"])} · '
                f'{escape(member["section_id"])} · {escape(member["kind"])}</p>'
            )
            body.append(f'    <p class="ts-type-body">{escape(member["body"])}</p>')
            for claim in member.get("qualified_claims", []):
                body.append("    <section class=\"ts-section-evidence\">")
                body.append(
                    f'      <h4 class="ts-type-caption">Claim {escape(claim["claim_id"])}</h4>'
                )
                body.append(
                    f'      <p class="ts-type-body">{escape(claim["statement"])}</p>'
                )
                body.append(
                    f'      <p class="metadata">{escape(claim["limits"])}</p>'
                )
                body.append("    </section>")
        else:
            body.append(f'    <h3 class="ts-type-heading">{escape(member["title"])}</h3>')
            body.append(
                f'    <p class="metadata">{escape(member["panel_id"])} · '
                f'{escape(member["section_id"])}</p>'
            )
            body.append('<section class="ts-section-evidence">')
            body.append('      <h4 class="ts-type-caption">Telemetry payload</h4>')
            payload = member["telemetry_payload"]
            body.append('      <table class="machine">')
            body.append("        <tr><th>series_ids</th><td>")
            body.append(", ".join(escape(series_id) for series_id in payload["series_ids"]))
            body.append("</td></tr>")
            body.append(
                f'        <tr><th>note</th><td>{escape(payload.get("note", ""))}</td></tr>'
            )
            body.append("      </table>")
            body.append("</section>")
        body.append("  </article>")
    body.append("</section>")
    return _page_shell(
        corpus,
        page_path,
        output_root,
        f'{edition["title"]} · The WeForge Gazette',
        "".join(body),
    )


def render_story_page(corpus: Corpus, story_id: str, output_root: Path) -> str:
    story = corpus.stories_by_id[story_id]
    page_path = output_root / "stories" / story_id / "index.html"
    editions = [
        edition["edition_id"]
        for edition in corpus.editions
        if any(member.get("story_id") == story_id for member in edition["members"])
    ]
    body = []
    body.append('<section class="ts-section-masthead">')
    body.append(f'  <h1 class="ts-type-display">{escape(story["headline"])}</h1>')
    body.append(
        f'  <p class="ts-type-subhead quiet-note">{escape(story["story_id"])} · '
        f'{escape(story["section_id"])} · {escape(story["kind"])}</p>'
    )
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append(f'  <p class="ts-type-body">{escape(story["body"])}</p>')
    body.append("</section>")
    if story.get("qualified_claims"):
        body.append('<section class="ts-section-entry">')
        body.append('  <h2 class="ts-type-title">Qualified claims</h2>')
        for claim in story["qualified_claims"]:
            body.append('<section class="ts-section-evidence">')
            body.append(f'  <h3 class="ts-type-heading">{escape(claim["claim_id"])}</h3>')
            body.append(f'  <p class="ts-type-body">{escape(claim["statement"])}</p>')
            body.append(f'  <p class="metadata">{escape(claim["limits"])}</p>')
            body.append("</section>")
        body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Published in editions</h2>')
    body.append(
        "  <p class=\"metadata\">" + ", ".join(escape(edition_id) for edition_id in editions) + "</p>"
    )
    body.append("</section>")
    return _page_shell(
        corpus,
        page_path,
        output_root,
        f'{story["headline"]} · The WeForge Gazette',
        "".join(body),
    )


def render_statistics_page(corpus: Corpus, output_root: Path) -> str:
    page_path = output_root / "statistics" / "index.html"
    telemetry = corpus.telemetry
    body = []
    body.append('<section class="ts-section-masthead">')
    body.append('<h1 class="ts-type-display">Statistics</h1>')
    body.append(
        f'  <p class="ts-type-subhead quiet-note">{escape(telemetry.get("ledes", [{}])[0].get("lede_id", "telemetry")) if telemetry else "telemetry"}</p>'
    )
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Metrics</h2>')
    body.append('  <ul class="inventory">')
    for metric in telemetry["metrics"]:
        body.append(
            f'    <li><strong>{escape(metric["name"])}</strong> '
            f'({escape(metric["metric_id"])}) · {escape(metric["unit"])} · '
            f'{escape(metric["source"]["label"])}</li>'
        )
    body.append("  </ul>")
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Series</h2>')
    for series in telemetry["series"]:
        body.append('<section class="ts-section-evidence">')
        body.append(f'  <h3 class="ts-type-heading">{escape(series["series_id"])}</h3>')
        body.append(
            f'  <p class="metadata">{escape(series["metric_id"])} · '
            f'{escape(series["history_begins"])}</p>'
        )
        body.append('  <table class="machine">')
        body.append("    <tr><th>observed</th><th>value</th><th>edition</th></tr>")
        for sample in series["samples"]:
            edition_path = output_root / "editions" / sample["edition_id"] / "index.html"
            body.append(
                "    <tr><td>"
                f"{escape(sample['observed'])}</td><td>{escape(str(sample['value']))}</td><td>"
                f'<a href="{_rel_href(page_path, edition_path)}">{escape(sample["edition_id"])}</a>'
                "</td></tr>"
            )
        body.append("  </table>")
        body.append(f'  <p class="metadata">{escape(series["prior_record"])}</p>')
        body.append("</section>")
    body.append("</section>")
    if telemetry.get("ledes"):
        body.append('<section class="ts-section-entry">')
        body.append('  <h2 class="ts-type-title">Trend to lede</h2>')
        body.append('  <ul class="inventory">')
        for lede in telemetry["ledes"]:
            body.append(
                "    <li>"
                f"{escape(lede['lede_id'])} · {escape(lede['series_id'])} · "
                f"{escape(lede['story_id'])} · {escape(lede['edition_id'])}"
                "</li>"
            )
        body.append("  </ul>")
        body.append("</section>")
    return _page_shell(
        corpus,
        page_path,
        output_root,
        "Statistics · The WeForge Gazette",
        "".join(body),
    )


def render_archive_page(corpus: Corpus, output_root: Path) -> str:
    page_path = output_root / "archive" / "index.html"
    body = []
    body.append('<section class="ts-section-masthead">')
    body.append('<h1 class="ts-type-display">Archive</h1>')
    body.append(
        f'  <p class="ts-type-subhead quiet-note">{escape(corpus.ledger["chronicle"])}</p>'
    )
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Published editions</h2>')
    body.append('  <ul class="inventory">')
    for edition in corpus.editions:
        edition_path = output_root / "editions" / edition["edition_id"] / "index.html"
        body.append(
            f'    <li><a href="{_rel_href(page_path, edition_path)}">{escape(edition["edition_id"])}</a>'
            f' · {escape(edition["title"])}</li>'
        )
    body.append("  </ul>")
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Open threads</h2>')
    body.append('  <ul class="thread-list">')
    for thread in corpus.ledger.get("open_threads", []):
        body.append(
            f'    <li><strong>{escape(thread["thread_id"])}</strong> · '
            f'{escape(thread["summary"])} · origin {escape(thread["origin_issue"])}</li>'
        )
    body.append("  </ul>")
    body.append("</section>")
    body.append('<section class="ts-section-entry">')
    body.append('  <h2 class="ts-type-title">Coverage</h2>')
    body.append('  <ul class="inventory">')
    for covered in corpus.ledger.get("covered", []):
        body.append(
            f'    <li>{escape(covered["candidate_id"])} · '
            f'{escape(covered["headline"])} · edition {escape(covered["issue_id"])}</li>'
        )
    body.append("  </ul>")
    body.append("</section>")
    return _page_shell(
        corpus,
        page_path,
        output_root,
        "Archive · The WeForge Gazette",
        "".join(body),
    )


def _page_shell(
    corpus: Corpus,
    page_path: Path,
    output_root: Path,
    title: str,
    body_html: str,
    *,
    design_links: bool = False,
) -> str:
    head_links = [
        f'<link rel="stylesheet" href="{_rel_href(page_path, output_root / "assets" / "derived.css")}">',
    ]
    if design_links:
        head_links.append(
            f'<meta name="projection-version" content="{escape(PROJECTION_VERSION)}">'
        )
    nav_links = [
        ("Home", output_root / "index.html"),
        ("Statistics", output_root / "statistics" / "index.html"),
        ("Archive", output_root / "archive" / "index.html"),
    ]
    nav_html = []
    nav_html.append('<nav class="site-nav" aria-label="Primary">')
    for label, target in nav_links:
        nav_html.append(f'  <a href="{_rel_href(page_path, target)}">{label}</a>')
    nav_html.append('  <span class="feeds">')
    for feed in [
        "masthead.json",
        "ledger.json",
        "telemetry.json",
    ]:
        nav_html.append(
            f'    <a href="{_rel_href(page_path, output_root / feed)}">{feed}</a>'
        )
    nav_html.append("  </span>")
    nav_html.append("</nav>")

    colophon = (
        "<footer class=\"ts-section-colophon\">"
        f"<p class=\"metadata\">Projected from {escape(corpus.masthead['paper_id'])} "
        f"with projection {escape(PROJECTION_VERSION)}; design cited from "
        f"{escape(DESIGN_CANONICAL_BASE)}/{escape('tokens.json')} and companions "
        f"at {escape(DESIGN_VERSION)}.</p>"
        "</footer>"
    )

    return "\n".join(
        [
            "<!doctype html>",
            "<html lang=\"en\">",
            "<head>",
            "  <meta charset=\"utf-8\">",
            f"  <title>{escape(title)}</title>",
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
            *[f"  {link}" for link in head_links],
            "</head>",
            "<body class=\"page\">",
            "  <div class=\"page-frame\">",
            *[f"    {line}" for line in nav_html],
            f"    <main class=\"ts-section-surface\">{body_html}</main>",
            f"    {colophon}",
            "  </div>",
            "</body>",
            "</html>",
        ]
    ) + "\n"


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
