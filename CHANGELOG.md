# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- `assets/derived.css` grows a UA-spacing reset over rendered structure and
  token-derived block separation (`space.line` between blocks of running
  matter, `space.half` for grouped caption lines, the surface inset on the
  `section.surface` ground), so rendered spacing closes over `space.*`
  members; the render-closure arm of the shared closure gate holds it.
- README hero rewritten for the ecosystem README pass: gazette positioned as
  the existence proof that methodologies generalize beyond code, with the
  grounding floor, qualified claims, and archive-gaps-as-news discipline
  surfaced up front; the source-of-truth map linked directly.
- README now points at the projection contract, and the new projection surface
  keeps the published-paper seam explicit in-repo.

### Added

- `contracts/design.md` — the design contract in the three-layer shape:
  the declared `design/v1` substrate bound to the shared closure gate, the
  Layer-2 floors (contrast 4.5:1 and structural semantics, with palette
  closure, validity, and determinism bound to their owning gates), and the
  design reckoning — the mandated wholeness judgment with its named gate,
  named grounding principles, and recorded-reckoning locus. New
  `tests/test_design.py` carries the document parse gate and the floor
  assays with seeded negatives under the same single test command.
- `contracts/projection.md`, `projection/` with vendored `design/v1`
  members, the offline projection renderer, and the contract harness for
  determinism, inventory joins, rendered completeness, feed validation,
  origination, and design closure.
- `contracts/telemetry.md`, telemetry schemas, a maintained
  `examples/weforge-gazette/telemetry.json` corpus, the edition-005
  trend-to-lede worked example, and gates for telemetry reachability,
  panel-payload interiors, malformed telemetry fixtures, and contract links.
- `contracts/news-substrate.md`, substrate content schemas, a
  `examples/weforge-gazette/` corpus, and substrate validation gates for the
  machine-readable paper contract.
- `examples/weforge-001/` — a complete worked issue: input brief and every
  protocol's output artifact through the published issue and continuity
  ledger, demonstrating the grounding floor, a qualified claim with visible
  limits, an archive-gap story, no-silent-drop omission accounting, and
  thread carry-forward.
- `tests/test_schemas.py` + CI (`.github/workflows/validate.yml`) — schema
  validity against the declared draft, example conformance against every
  schema, and coherence checks for the worked example's load-bearing
  properties.
- README "Running an issue" quickstart and an artifact-graph table
  (protocol × requires/accepts/produces/trigger).
- `LICENSE` (MIT) and this changelog.
- README pointer to the canonical principles corpus
  (`pentaxis93/principles`) and to commons (#5).

## [0.2.0] — 2026-05-24

### Added

- v0.2 methodology: six protocols (survey, report, edit, write, factcheck,
  publish), eight artifact schemas, and the imperfect-archive reporting
  model (assessed sources, declared uncertainty, archive gaps as news).
