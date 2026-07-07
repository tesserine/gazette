# Telemetry Contract

Telemetry is maintained statistics substrate for the Gazette. It makes metrics
first-class edition content and makes series upkeep a source of story leads.
This contract fills the interior of the `telemetry_payload` seam declared by
[news-substrate.md](news-substrate.md#statistics-panels); panel standing and
edition composition remain owned by [panel.schema.json](../schemas/panel.schema.json)
and [edition.schema.json](../schemas/edition.schema.json).

The worked telemetry corpus lives at
[examples/weforge-gazette/telemetry.json](../examples/weforge-gazette/telemetry.json).
The continuity ledger points to it with `telemetry_location`, so a machine reader
reaches telemetry through the same canonical path that reaches editions.

## Metric

A metric is the single home for a measured identity. It carries the stable
`metric_id`, reader-facing `name`, `unit`, source pointer, and sampling cadence.
[metric.schema.json](../schemas/metric.schema.json) is the formal home for this
shape.

Other structures refer to `metric_id`; they do not repeat the unit, source, or
cadence. This keeps metric identity in one place while series, panels, and
stories cite it by name.

To add a metric:

1. Add one object to `telemetry.json` `metrics[]`.
2. Choose a stable `metric_id`.
3. State the `unit`, `source`, and `cadence` in that object.
4. Add or connect a series whose `metric_id` is that identity.

## Series

A series is maintained substrate. It accretes by appended samples ordered by
`observed`; the series is not a per-edition snapshot. A new edition extends the
existing series when it reports the same measurement. [series.schema.json](../schemas/series.schema.json)
is the formal home for this shape.

Every series carries `history_begins` and `prior_record`. These fields state the
record boundary before samples start, so a young forge stays honestly thin
instead of receiving invented backfill.

To extend a series:

1. Locate the existing `series_id` in `telemetry.json` `series[]`.
2. Append a sample with `observed`, `value`, and, when it supports an edition,
   `edition_id`.
3. Keep `observed` dates in increasing order.
4. Leave `metric_id`, `history_begins`, and `prior_record` stable unless the
   source record itself changes.

## Telemetry Payload

A telemetry panel payload is a reference set. It contains `series_ids` and may
carry a reader-facing `note`; it does not contain metric units, sample values,
or projection routing. [telemetry_payload.schema.json](../schemas/telemetry_payload.schema.json)
is the formal home for the interior.

To compose a panel:

1. Add a normal panel member to an edition, using the outer slot from
   [panel.schema.json](../schemas/panel.schema.json).
2. Set `telemetry_payload.series_ids` to one or more maintained series.
3. Keep all values in `telemetry.json`; the panel points, it does not copy.

## Trend To Lede

A trend-to-lede record names the movement that turns a maintained series into a
story lead. The record lives in `telemetry.json` `ledes[]` and names
`series_id`, `movement.from_observed`, `movement.to_observed`, `movement.direction`,
`story_id`, and `edition_id`.

The derivation is tight: the two observed dates resolve to samples in the named
series, the direction matches the recomputed change in sample values, and the
story appears as a story member of the named edition. A story that cites a
movement the samples do not show fails the derivation.

The day-one worked instance is `ci-minutes-rise-005`: the `ci-minutes-series`
rises from 67 minutes on 2026-05-26 to 144 minutes on 2026-05-28, and edition
005 publishes story `weforge-005-c1`.

## Metric Archive Gaps

Metrics inherit the archive-gap discipline. A series states where observation
begins and what the record holds before that point. Missing history is visible
through `history_begins` and `prior_record`; the corpus never backfills samples
only to make a trend look older.

The day-one WeForge set is intentionally thin:

- `ci-minutes` begins when usage data exists after the deferred edition-001
  thread.
- `tracker-intake` begins at the founding issue's visible tracker-practice
  stories.
- `hosted-projects` begins at the founding platform story.

## Conformance Criteria

Every corpus-facing criterion is typed here.

| ID | Type | Gate or owner |
|----|------|---------------|
| B1 | checkable | `tests/test_schemas.py` validates and inventories `metric`, `series`, `telemetry`, and `telemetry_payload` schemas. |
| B2 | checkable | `tests/test_substrate.py::TelemetrySubstrateTests` validates `telemetry.json`, references, series discipline, and reachability through the ledger pointer. |
| B3 | checkable | `tests/test_substrate.py::SubstrateRejectionTests` rejects malformed metric, series, and payload fixtures. |
| B4 | checkable | `tests/test_substrate.py::TelemetrySubstrateTests.test_panel_payloads_conform_to_the_telemetry_interior_schema` validates every corpus panel payload while edition gates validate panel standing. |
| B5 | checkable and reckonable | `tests/test_substrate.py::TelemetrySubstrateTests.test_trend_to_lede_records_match_series_movement_and_published_story` recomputes movement; verification records derivation fidelity at [Trend To Lede](#trend-to-lede). |
| B6 | reckonable | Verification records [Series](#series) and the ledger `telemetry_location` as the continuity locus; executable demonstration rides B2 and B5. |
| B7 | reckonable | Verification records [Metric Archive Gaps](#metric-archive-gaps) and the required `history_begins`/`prior_record` fields as the gap locus. |
| B8 | checkable and reckonable | `tests/test_substrate.py::ContractDocumentTests.test_telemetry_contract_structure_and_links` checks sections and links; verification checks this table against the acceptance contract. |
| D1 | reckonable | Verification cold-reads this document to add a metric, extend its series, compose a panel, and validate the artifacts through the single gate. |
| Q1 | reckonable | Verification sweeps durable definitions here for positive present form, especially [Series](#series). |
| Q2 | reckonable | Verification inventories metric identity appearances and records [Metric](#metric) as the single home. |
| Q3 | reckonable | Verification confirms this document consults the #11 seam and does not restate the panel outer slot or edition membership. |
| Q4 | reckonable | Verification checks telemetry schemas against the sibling idiom: bare `$id`, local `$ref`, `additionalProperties: false`, identity `minLength`, `$defs`, and present-tense descriptions. |

## Doctrine Trace

Series accretion is carried by `series.samples[]`, ordered by `observed`, in the
maintained telemetry artifact reached from the ledger.

Ledger continuity is carried by `ledger.telemetry_location` plus the existing
ledger `issues_published` index. The ledger points to the series state; it does
not embed the metric registry.

Metric archive gaps are carried by `history_begins` and `prior_record` on every
series.

Trend-to-lede linkage is carried by `telemetry.json` `ledes[]`, where the named
movement resolves to samples and to a published story.

Metric identity is carried by `metrics[]`; series, panels, and derivation
records refer to identities rather than copying metric facts.
