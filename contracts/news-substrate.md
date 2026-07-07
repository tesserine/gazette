# News Substrate Contract

The Gazette news substrate is the machine-readable paper. Sites, feeds, and
human pages project from it; agents read it directly. The formal home for each
content type is its schema in [schemas](../schemas). This document states the
contract those schemas serve and gives consumers one citable reading path.

## Content Types

### Masthead

Need: the paper needs an identity consumers can cite before they read any
edition. [masthead.schema.json](../schemas/masthead.schema.json) is the formal
home for that identity, the embedded section vocabulary, the ledger location,
and the editions home.

### Sections

Need: readers need named streams, and Design (#14) needs a vocabulary it can
style without inventing one. [section.schema.json](../schemas/section.schema.json)
is the formal home for section members embedded in the masthead.

### Editions

Need: agents need a dated publication unit to poll and validate.
[edition.schema.json](../schemas/edition.schema.json) is the formal home for
edition identity, ordered members, and required coverage accounting. One
`members` array carries stories and panels together; order carries prominence.
An edition with no members is valid when its coverage accounting states the
quiet.

### Stories

Need: readers need the article unit, honest under imperfect archives.
[story.schema.json](../schemas/story.schema.json) is the formal home for story
identity, kind, section attachment, headline, body, and qualified claims with
reader-visible limits. Archive-gap stories are a distinct story kind.

### Statistics Panels

Need: statistics can be the content a reader came for, not an appendix to a
story. [panel.schema.json](../schemas/panel.schema.json) is the formal home for
the panel member slot: identity, section, title, and the named extension point
`telemetry_payload`. Telemetry (#12) owns the interior schema of that extension
point.

### Continuity Ledger

Need: the paper needs accreting memory and agents need an edition index.
[ledger.schema.json](../schemas/ledger.schema.json) is the formal home for the
ledger. Its `issues_published` list keys edition artifacts in the substrate
corpus, and its open threads carry continuity across editions.

## Corpus Layout

A conforming corpus has a root masthead at `masthead.json`, a ledger at the
masthead's `ledger_location`, and edition artifacts below the masthead's
`editions_home`. The worked substrate corpus lives at
[examples/weforge-gazette](../examples/weforge-gazette).

Minimum conforming edition:

- one `edition` artifact under the editions home;
- an `edition_id`, `date`, `title`, `members`, and `coverage_accounting`;
- zero or more ordered members, each validating as either a story or a panel;
- coverage accounting that names committed, published, omitted, unresolved,
  archive-gap, and summary state.

## Canonical Machine Reading Path

Entry point: [examples/weforge-gazette/masthead.json](../examples/weforge-gazette/masthead.json).

An agent consumes the whole paper without HTML:

1. Read the root masthead.
2. Read each embedded section in `sections`.
3. Follow `ledger_location` to the ledger.
4. If the ledger declares `telemetry_location`, follow it to `telemetry.json`.
5. Read `issues_published` from the ledger.
6. Resolve each key to `<editions_home>/<key>.json`.
7. Read each edition's ordered `members`; validate each member by its
   `content_type`.

The traversal reaches every JSON artifact in the corpus: masthead, ledger,
telemetry artifact, and all editions. Stories and panels are embedded edition
members and validate directly against their member schemas.

Schema resolution is rooted at [schemas](../schemas). Cross-file `$ref` values
such as `story.schema.json` and `panel.schema.json` are relative siblings of the
schema being loaded and resolve against the `schemas/` directory as the base URI.
Validate with a file-based validator rooted at `schemas/`, or with a registry
whose retrieval step maps sibling schema URIs to files in `schemas/`. Do not
validate an edition with a bare `python -m jsonschema -i ... schemas/edition.schema.json`
invocation that has no schema-directory base; that leaves sibling refs
unresolved.

## Consumers

Telemetry (#12) consults [Statistics Panels](#statistics-panels) and
[panel.schema.json](../schemas/panel.schema.json). It derives the interior
schema for `telemetry_payload` and does not redefine panel standing in an
edition.

Projection (#13) consults [Content Types](#content-types), [Corpus Layout](#corpus-layout),
and [Canonical Machine Reading Path](#canonical-machine-reading-path). It
derives feeds, site routes, and publication routing from the substrate instead
of giving content types another editable definition.

Design (#14) consults [Sections](#sections),
[masthead.schema.json](../schemas/masthead.schema.json), and
[section.schema.json](../schemas/section.schema.json). It derives the visual
section vocabulary from those homes.

The production runner (#15) consults [Corpus Layout](#corpus-layout),
[edition.schema.json](../schemas/edition.schema.json), and
[ledger.schema.json](../schemas/ledger.schema.json). It produces and validates
edition and ledger artifacts at the declared locations.

## Conformance Criteria

Every corpus-facing criterion is typed here.

| Criterion | Type | Gate or owner |
|-----------|------|---------------|
| The substrate schemas are valid and covered by the schema inventory. | checkable | `tests/test_schemas.py` |
| The example substrate corpus validates, including embedded sections, stories, and panels. | checkable | `tests/test_substrate.py::SubstrateCorpusTests.test_substrate_corpus_and_embedded_members_validate` |
| Edition 001 expresses the seed issue artifact as a minimal edition. | checkable | `tests/test_substrate.py::SubstrateCorpusTests.test_edition_001_expresses_the_pipeline_issue` |
| Malformed fixtures for each content type are rejected. | checkable | `tests/test_substrate.py::SubstrateRejectionTests.test_malformed_substrate_fixtures_are_rejected` |
| Qualified draft claims require limits. | checkable | `tests/test_substrate.py::SubstrateRejectionTests.test_draft_schema_rejects_qualified_claim_without_limits` |
| Panels share the edition member array with stories, and a panel can lead an edition. | checkable | `tests/test_substrate.py::SubstrateCorpusTests.test_panels_are_first_class_edition_content` |
| The canonical reading path reaches the whole corpus. | checkable | `tests/test_substrate.py::SubstrateCorpusTests.test_canonical_reading_path_reaches_the_whole_corpus` |
| Panel internals are delegated to Telemetry (#12). | reckonable | Verification reviewer records the schema property and this section as the locus. |
| Doctrine is carried by named substrate structure. | reckonable | Verification reviewer records the locus per doctrine in [Doctrine Trace](#doctrine-trace). |
| A cold agent can author a minimal conforming edition from this document and schemas. | reckonable | Verification performs the cold-read exercise and validates the produced edition. |
| Each content type has one formal home. | reckonable | Verification inventories appearances and records the formal home per type. |
| Durable definitions use positive present form. | reckonable | Verification sweeps headings and definitional prose, except [Seed Expression Rule](#seed-expression-rule). |
| Content types derive from reader and agent needs. | reckonable | Verification traces each type to the need named in [Content Types](#content-types). |

Decision for qualified-claim limits: enforce. `story.schema.json` requires
`limits` on every qualified claim, and `draft.schema.json` requires `limits`
when a claim's `confidence` is `qualified`.

## Doctrine Trace

Qualified claims publish with reader-visible limits. The carrying structures
are story `qualified_claims`, the draft conditional for `confidence:
qualified`, and the limits-stripped rejection fixtures.

Archive gaps are news. The carrying structure is story `kind` with the
`archive_gap` value and edition coverage accounting that lists reported archive
gaps.

Committed-versus-published accounting is explicit. The carrying structure is
edition `coverage_accounting`, including committed, published, omitted,
unresolved, and summary state.

Ledger continuity accretes across editions. The carrying structure is the
ledger's `issues_published`, `open_threads`, and `covered` state; the substrate
ledger carries the `weforge-ci-growth` thread forward.

Quiet editions are honest. Edition 004 has no members and says so in coverage
accounting, with no filler content.

## Seed Expression Rule

This section records the seed seam. It is the only section whose job is to name
the prior issue artifact shape.

Expression branch: edition 001 of
[examples/weforge-gazette](../examples/weforge-gazette) expresses
[examples/weforge-001/issue/weforge-001.json](../examples/weforge-001/issue/weforge-001.json).

Field disposition:

- `issue_id` maps to edition identity and ledger publication key.
- `title` maps to masthead name plus edition title.
- `published_stories` maps to story members; each `candidate_id` becomes
  `story_id`.
- Published story `kind`, `headline`, and `body` map unchanged to story
  members.
- `qualified_claims` maps unchanged to story qualified claims, including
  `claim_id`, `statement`, and `limits`.
- `coverage_report` maps to edition `coverage_accounting`.
- `coverage_report.omitted` maps to coverage-accounting omissions and ledger
  open threads when the disposition is `deferred`.
- `publication_target` is projection routing owned by Projection (#13), not
  corpus content.
- `$defs.published-story`, `$defs.qualified-claim`,
  `$defs.coverage-report`, and `$defs.omission` map to the story member and
  coverage-accounting structures named above.
