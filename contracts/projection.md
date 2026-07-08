# Projection Contract

Projection is a pure, re-runnable function from the Gazette news corpus to the
published paper. It consumes the News Substrate corpus from
[`news-substrate.md`](news-substrate.md#consumers), the telemetry corpus from
[`telemetry.md`](telemetry.md#conformance-criteria), and the vendored
`design/v1` members at `projection/design/v1/` with immutable provenance
`bd9a7e4` + `1.0.0`. It writes a complete site and the canonical machine
feeds.

## Surface Inventory

| Surface | Route | Renders | Feed |
| --- | --- | --- | --- |
| Front index | `index.html` | `masthead`, `section`, `edition` | no |
| Section page | `sections/<section_id>/index.html` | `section`, `story`, `panel` | no |
| Edition page | `editions/<edition_id>/index.html` | `edition`, `story`, `panel` | `editions/<edition_id>.json` |
| Story page | `stories/<story_id>/index.html` | `story` | no |
| Statistics dashboard | `statistics/index.html` | `telemetry`, `metric`, `series`, `telemetry_payload`, `panel` | `telemetry.json` |
| Archive | `archive/index.html` | `ledger`, `edition`, `story` | `ledger.json` |
| Machine root | `masthead.json` | `masthead` | yes |
| Continuity feed | `ledger.json` | `ledger` | yes |
| Telemetry feed | `telemetry.json` | `telemetry`, `metric`, `series`, `telemetry_payload` | yes |

Feeds are byte-identical republishing of the corpus JSON at the same relative
paths under the output root. The machine-reading entry is `masthead.json` at
the published root.

## Determinism

`project(corpus_root, design_root, output_root)` reads the corpus, the cited
design members, and the projection version constant, then writes the output.
It reads no wall clock, environment, network, or prior-run state. It also
refuses a non-empty output root so stale residue cannot affect a rerun.

Two fresh-root projections of the same fixture corpus are expected to produce
byte-identical trees: the same paths, the same bytes, and no excluded files.

## Origination

Rendered content originates in the corpus. The only non-corpus text the site
emits is chrome: navigation labels, section labels, and the colophon formula
that identifies the projection and its citation pair. Templates and chrome do
not invent headlines, summaries, statistics, or claims.

## Machine Feeds

The machine feeds are canonical. They carry the paper in machine-readable form
and are discoverable without rendering HTML. The feed layer uses the substrate
schema homes already published by the corpus, so the machine entry is the root
`masthead.json` and the rest of the corpus follows that route.

## Design Consumption

The design system is consumed by citation, not by restatement. The vendored
members live at `projection/design/v1/` and each file carries the
`x-tesserine-canonical` block for the immutable pair
`https://raw.githubusercontent.com/tesserine/commons/bd9a7e4/design/v1/...`
and `1.0.0`. Page classes and CSS custom properties resolve mechanically to
`tokens.json`, `type-scale.json`, and `section-grammar.json` members.

## Publication Routing

Publication routing is projection-owned. Corpus identity determines the output
route, and the corpus itself carries no routing decision.

- `index.html` is the front page for the paper.
- `sections/<section_id>/index.html` is one section page per masthead section.
- `editions/<edition_id>/index.html` is one edition page per published issue.
- `stories/<story_id>/index.html` is one story page per story member.
- `statistics/index.html` is the statistics dashboard.
- `archive/index.html` is the archive page.
- `masthead.json`, `ledger.json`, `telemetry.json`, and `editions/<edition_id>.json`
  are the machine feeds.

## Conformance Criteria

| ID | Kind | Home | Result shape |
| --- | --- | --- | --- |
| B1 | executable + attested | This document | Structure, links, and routing seam are present; reviewer records the routing locus. |
| B2 | executable | Harness | Two fresh-root projections are byte-identical. |
| B3 | executable | Harness | The surface inventory joins against the imported content-type lists. |
| B4 | executable | Harness | Every corpus artifact renders on its declared surface. |
| B5 | executable | Harness | Feeds validate, carry the paper, and preserve the canonical path. |
| B6 | executable + attested | Harness | Origination gate plus seeded fabrication negative; reviewer walks the chrome boundary. |
| B7 | executable | Harness | Design closure resolves rendered values to cited `design/v1` members. |
| D1 | attested | This document | A cold reader can derive the build obligations from the contract and cited homes. |
| D2 | attested | This document / output | A consumer can discover and read the feeds without rendering HTML. |
| Q1 | attested | Harness | The projection takes only corpus, design citation, and version as input. |
| Q2 | attested | Harness | Templates and chrome carry no facts. |
| Q3 | attested | This repository | The three seams are consulted, not copied. |
| Q4 | attested | This document | Durable definitions are stated in positive present form. |

## Doctrine Trace

The contract is grounded in the already-shipped substrate contracts and the
design system home. Gazette #11 and #12 remain fixed authority; this contract
consumes them at the cited loci and adds no alternative floor.

