# Projection Contract

Projection is the pure function from a Gazette news substrate corpus to the
published paper. The machine-readable paper remains the product; HTML is the
documentary courtesy surface over the same corpus. This contract is the single
home for publication routing and for the checks that hold projection
deterministic, canonical, and closed over the Tesserine design system.

Projection consults [news-substrate.md](news-substrate.md#consumers) for content
types, corpus layout, and the canonical machine reading path. It consults
[telemetry.md](telemetry.md) for the maintained statistics substrate rendered by
the statistics dashboard. It consumes the Tesserine design system by immutable
vendored citation in [tokens.json](../projection/design/v1/tokens.json),
[type-scale.json](../projection/design/v1/type-scale.json), and
[section-grammar.json](../projection/design/v1/section-grammar.json).

## Surface Inventory

Every surface names the types it renders. The `Renders` column is the
machine-joinable inventory used by the projection gate. Conditional surfaces
state their condition in the route and feed cells.

| Surface | Route | Renders | Feed |
|---------|-------|---------|------|
| Front page | `/index.html` | masthead, section, ledger, edition | `masthead.json` |
| Section page | `/sections/<section_id>/index.html` | masthead, section, story, panel | `masthead.json` |
| Edition page | `/editions/<edition_id>/index.html` | masthead, edition, story, panel | `editions/<key>.json`, where `<key>` is the ledger `issues_published` key that loaded the edition |
| Story page | `/stories/<story_id>/index.html` | masthead, story | `editions/<key>.json`, where `<key>` is the ledger `issues_published` key that loaded the containing edition |
| Statistics dashboard | `/statistics/index.html` when telemetry is present | masthead, panel, metric, series, telemetry, telemetry_payload | ledger `telemetry_location` when present |
| Archive | `/archive/index.html` | masthead, ledger, edition, story | masthead `ledger_location` |
| Machine feeds | `masthead.json`, masthead `ledger_location`, ledger `telemetry_location` when present, `editions/<key>.json` | masthead, section, edition, story, panel, ledger, metric, series, telemetry, telemetry_payload | configured machine paths |

Routes derive from corpus identity. The output root is the deployment target;
the corpus never carries HTML routes.

## Determinism

Projection is a pure function of exactly three inputs: the corpus root, the
cited `design/v1` member files, and the projection package version. A conformant
projection reads no clock, environment, network, cache, locale, or previous
output. It writes an empty output root with sorted iteration, UTF-8 text, and
LF newlines.

The determinism gate runs two independent projections over the fixture corpus
and compares the whole output tree by relative path set and byte content. No
file is excluded and no normalization occurs.

## Origination

Projection originates no content facts. Record content is any scalar value
carried by the corpus: masthead identity, section vocabulary, edition fields,
story text, qualified-claim limits, panel payloads, ledger state, telemetry
metrics, series samples, and lede derivations. Projection chrome is the finite
navigation and label vocabulary declared by the projector's `CHROME` constant,
plus declared projection values: version, design citation, and feed locations.

HTML text nodes are atomic. Each text node is exactly one corpus scalar, one
chrome member, or one declared projection value. Templates carry labels only;
they do not summarize, backfill, truncate, or reword corpus content.

## Machine Feeds

The machine layer is the corpus republished byte-identical at the same relative
paths: `masthead.json`, the masthead's ledger path, the ledger's telemetry path
when present, and every edition under the masthead's editions home. The machine
entry is `masthead.json` at the published root.

An agent consumes the whole projected paper without HTML by following the same
path declared in
[news-substrate.md](news-substrate.md#canonical-machine-reading-path): read the
published root `masthead.json`, follow `ledger_location`, follow
`telemetry_location` when present, and resolve each `issues_published` key under
`editions_home`.

## Design Consumption

The projection consumes Tesserine `design/v1` by immutable citation:

| Member file | Immutable URL | Version |
|-------------|---------------|---------|
| `tokens.json` | `https://raw.githubusercontent.com/tesserine/commons/bd9a7e4/design/v1/tokens.json` | `1.0.0` |
| `type-scale.json` | `https://raw.githubusercontent.com/tesserine/commons/bd9a7e4/design/v1/type-scale.json` | `1.0.0` |
| `section-grammar.json` | `https://raw.githubusercontent.com/tesserine/commons/bd9a7e4/design/v1/section-grammar.json` | `1.0.0` |

Every emitted design value resolves to those members. HTML uses `ts-*` classes
whose suffixes invert mechanically to member identifiers, and
`assets/derived.css` derives custom properties from the vendored members.
Hex colors, raw sizes, font stacks, and off-grammar section classes outside that
derivation fail the closure gate.

## Publication Routing

Publication routing is projection-owned. The [Surface Inventory](#surface-inventory)
route column is the single home for mapping corpus identities to published
locations. The `publication_target` seed field named in
[news-substrate.md](news-substrate.md#seed-expression-rule) is deployment
configuration for projection; it is not corpus content and it is not copied into
schema files.

## Conformance Criteria

Every projection-facing criterion is typed here.

| ID | Type | Gate or owner |
|----|------|---------------|
| B1 | checkable and reckonable | `tests/test_projection.py::ProjectionContractDocumentTests` checks this document's sections, links, conformance rows, and routing locus; verification attests the row coverage. |
| B2 | checkable | `tests/test_projection.py::ProjectionDeterminismTests` projects twice and compares the whole tree byte-for-byte. |
| B3 | checkable | `tests/test_projection.py::ProjectionInventoryTests` joins this inventory against the imported paper content type lists. |
| B4 | checkable | `tests/test_projection.py::ProjectionRenderedCompletenessTests` joins corpus artifacts to rendered pages, and the statistics dashboard renders for every corpus that declares telemetry. |
| B5 | checkable | `tests/test_projection.py::ProjectionFeedTests` validates feeds, coverage, and the published canonical path. |
| B6 | checkable and reckonable | `tests/test_projection.py::ProjectionOriginationTests` checks atomic text membership and seeded fabrications; verification attests the chrome boundary. |
| B7 | checkable | `tests/test_projection.py::ProjectionDesignClosureTests` resolves design references and runs seeded off-substrate negatives. |
| D1 | reckonable | Verification cold-reads this document to derive one section page, one story page, and one feed without reading implementation. |
| D2 | reckonable | Verification starts at `masthead.json` in projected output and reads the paper without HTML; B5 carries traversal completeness. |
| Q1 | reckonable | Verification records the projector inputs as corpus, design members, and version, with refusal of non-empty roots as the residue checkpoint. |
| Q2 | reckonable | Verification inventories template and chrome strings against [Origination](#origination). |
| Q3 | reckonable | Verification confirms #11, #12, schemas, manifest, protocols, examples, and requirements remain untouched, and records the design citation pair. |
| Q4 | reckonable | Verification sweeps durable definitions here for positive present form. |

## Doctrine Trace

Feed canonicity carries Honest Signal: the feeds carry the whole paper and the
HTML surface documents that same machine artifact.

Determinism carries Single Home mechanically: the output is a derivation from
the corpus, the cited design members, and the projection version, with no state
home inside projection.

Origination carries Grounding at the seam: every rendered fact traces to the
corpus, and every design value traces to `design/v1`.

Positive Form governs the durable definitions in this document: determinism
holds, the inventory is complete, feeds validate and cover, rendered facts trace,
the statistics dashboard renders for every corpus that declares telemetry, and
design values close over the cited member set.
