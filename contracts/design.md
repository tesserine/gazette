# Design Contract

The design contract governs the projected paper's design quality in the
three-layer shape: a declared substrate whose closure is guaranteed, floors
that hold as declared thresholds, and a mandated reckon-gate — the design
reckoning — where wholeness is judged. The checkable layers are what this
contract guarantees; the reckoning is what it mandates. The machine-readable
paper remains the product; these criteria govern the documentary courtesy
surface [projection.md](projection.md) projects over it.

## Discipline

This contract instantiates the **design-as-substrate discipline**, whose
authority is
[`concepts/design-as-substrate.md`](https://github.com/tesserine/commons/blob/5980053/concepts/design-as-substrate.md).
The discipline's statement — the checkable/reckonable partition, the
substrate move, the three-layer shape — lives at that home and is consulted
there; this document carries the local instance: gazette's own declared
substrate, its own floors, and its own reckon-gate with its own named
grounding principles. The citation carries authority in one direction: the
discipline governs this contract's shape, and every implementation choice
here — the assay vehicle, the floor set, the gate's procedure — is
gazette's own, carried by gazette's own work units and evidence.

## Declared Substrate

Every gazette surface consumes the Tesserine design system `design/v1` as a
closed, single-homed substrate, at the immutable citation
`https://raw.githubusercontent.com/tesserine/commons/bd9a7e4/design/v1/` at
semver `1.0.0`. The set closes over the families
[`design/README.md` §What the set closes over](https://github.com/tesserine/commons/blob/bd9a7e4/design/README.md#what-the-set-closes-over)
enumerates: color, space, stroke, measure, weight, face, text size and
leading, and section structure. The vendored member files and their per-file
citations live at [projection.md §Design Consumption](projection.md#design-consumption).

Closure is the criterion (`DS1`): **every design value a projected surface
uses in the closed families is a declared member of the cited set.** Its
assay is the shared closure gate,
`tests/test_projection.py::ProjectionDesignClosureTests` — the citation pair
asserted on the vendored members, reference-to-member resolution,
inline-style and raw-literal rejection, and render closure: the rendered
structural tag set is covered by an explicit UA-spacing reset and every
spacing declaration is the explicit zero or a `space.*` member reference —
with seeded off-substrate negatives. One checker holds closure for the
projection contract's face and for this layer; strengthening grows that
checker.

## Floors

Each floor is a declared threshold: a positive fact of projected output an
assay decides, holding regardless of judgment.

- **Contrast (`DF1`).** Every text/background pairing a projected surface
  uses meets a contrast ratio of at least 4.5:1 — the
  [WCAG 2.2 SC 1.4.3](https://www.w3.org/TR/WCAG22/#contrast-minimum)
  minimum for normal text, adopted as this paper's floor. The assay,
  `tests/test_design.py::DesignContrastFloorTests`, enumerates the pairings
  the projected pages actually use and examines the ink-on-paper and
  muted-ink-on-paper pairs by construction; an enumeration that goes empty
  fails.
- **Structural semantics (`DF2`).** Every projected page carries the
  structural minimums of a readable record: the root element declares the
  document language; exactly one banner header, one main, and one
  contentinfo footer stand in the record's order — the grammar's masthead,
  content, colophon mirrored as landmarks; exactly one `h1` carries the
  identity line and heading levels descend without skips; the page carries
  a non-empty title. The assay is
  `tests/test_design.py::DesignSemanticsFloorTests`.
- **Palette closure (`DF3`).** Every color a projected surface uses is a
  declared `color.*` member — the color family of Layer 1's closure, held
  by the same `tests/test_projection.py::ProjectionDesignClosureTests`
  gate: bound here, owned once.
- **Feed and schema validity (`DF4`).** The published paper validates and
  covers its corpus at the owning gates:
  `tests/test_schemas.py::SchemaTests` and
  `tests/test_substrate.py::SubstrateCorpusTests` hold the substrate
  ([news-substrate.md](news-substrate.md)), and
  `tests/test_projection.py::ProjectionFeedTests` holds the published face
  ([projection.md](projection.md)). The paper's section vocabulary is
  defined at its homes —
  [`masthead.schema.json`](../schemas/masthead.schema.json),
  [`section.schema.json`](../schemas/section.schema.json),
  [news-substrate.md §Sections](news-substrate.md#sections) — and consulted
  there. Named floor members, decided at their homes.
- **Determinism (`DF5`).** Projection is a pure function from corpus to
  byte-identical site, decided at its owning gate,
  `tests/test_projection.py::ProjectionDeterminismTests`
  ([projection.md §Determinism](projection.md#determinism)).

## The Design Reckoning

The design reckoning is the mandated wholeness judgment (`DR1`) — the layer
that holds what no assay decides.

**The gate.** The design reckoning stands in the `verify` stage of any
work-unit whose change alters a projected surface, the projector, or the
consumed design members, and in a production run
([#15](https://github.com/tesserine/gazette/issues/15)) after projection and
before publication. This document defines the gate; the production cadence
is #15's. Whether the gate ran is a fact: the recorded reckoning at the
named locus is the evidence it stood. The judgment's object is every
projected page of the standing run's corpus, read as a reader receives it —
for a work-unit, the fixture corpus the harness projects
([examples/weforge-gazette](../examples/weforge-gazette)); for a production
run, the corpus being published. The judgment is over projected surfaces;
the palette in the abstract carries no page a reader receives, so the pages
themselves are the object.

**The grounding principles.** The reckoning reasons from:

- **The governing fact** —
  [`design/v1/SYSTEM.md` §The Governing Fact](https://github.com/tesserine/commons/blob/bd9a7e4/design/v1/SYSTEM.md#the-governing-fact):
  "every Tesserine surface is a typeset record: the quiet, documentary
  projection of a machine-readable artifact that remains the product" — and
  its four entailments, which govern how each surface reads.
- **Coherence in its answerable form** — every part reads as an expression
  of the governing fact
  ([the discipline home, §Whole-Properties Derive Top-Down](https://github.com/tesserine/commons/blob/5980053/concepts/design-as-substrate.md#whole-properties-derive-top-down))
  — which governs how the surfaces read together.
- **The selection rule** —
  [`SYSTEM.md` §Selecting from the System](https://github.com/tesserine/commons/blob/bd9a7e4/design/v1/SYSTEM.md#when-more-than-one-member-could-serve):
  each selection is the quietest member that still preserves the record's
  distinction — which governs every member choice a surface makes.

**The recorded reckoning.** The judgment's content — what was weighed: which
projected surfaces, over which corpus; against which of the named
principles; with what finding — enters the standing run's completion
evidence as one attested result (`completion-evidence.results[]`); for a
work-unit, the unit's thread of record is the locus. Graded relay may place
a premium agent at the gate; the gate remains judgment.

**Wholeness — coherence, identity, done-well — is discharged by the design
reckoning.** Layers 1 and 2 are what this contract guarantees; the design
reckoning is what it mandates. A green run of every checkable gate is
exactly the guarantee holding — closure and the floors — and the paper's
design quality is judged at the reckoning alone.

## Obligations of a New Surface

An agent adding or changing a gazette surface derives its design obligations
from this document:

1. **Consume the declared substrate.** Every design value the surface uses
   in the closed families is a member of the set declared in
   [Declared Substrate](#declared-substrate), consumed in the citation form
   [`design/README.md` §How a consumer cites the system](https://github.com/tesserine/commons/blob/bd9a7e4/design/README.md#how-a-consumer-cites-the-system)
   states: the immutable URL form plus the full semver.
2. **Select members through the system's guidance.**
   [`design/v1/SYSTEM.md` §Selecting from the System](https://github.com/tesserine/commons/blob/bd9a7e4/design/v1/SYSTEM.md#selecting-from-the-system)
   answers each selection decision — section form, type step and weight,
   color, space, measure, and face; the guidance lives there and the surface
   follows it by citation.
3. **Meet the floors.** Closure (`DS1`, `DF3`), the contrast floor (`DF1`),
   and the structural semantics floor (`DF2`) bind the surface the moment it
   renders; validity and determinism (`DF4`, `DF5`) hold at their owning
   gates.
4. **Stand at the design reckoning.** Work that alters a projected surface
   is judged at [the design reckoning](#the-design-reckoning) before it
   lands.

## Conformance Criteria

Every criterion this contract imposes is typed `checkable` or `reckonable`.
A checkable row names the assay that decides it under the single gate
(`python3 -m unittest discover -s tests`) and carries `—` in both mandate
cells: an assay decides it, and judgment is spent nowhere an assay decides.
A reckonable row binds the three-part mandate: the named gate, the named
grounding principles, and the locus where the reckoning is recorded. A
criterion with parts of both kinds appears as one row per part. The criteria
are defined in [Declared Substrate](#declared-substrate), [Floors](#floors),
and [The Design Reckoning](#the-design-reckoning).

| ID | Layer | Kind | Deciding assay or gate | Grounding principles | Reckoning locus |
|----|-------|------|------------------------|----------------------|-----------------|
| DS1 | 1 | checkable | `tests/test_projection.py::ProjectionDesignClosureTests` | — | — |
| DF1 | 2 | checkable | `tests/test_design.py::DesignContrastFloorTests` | — | — |
| DF2 | 2 | checkable | `tests/test_design.py::DesignSemanticsFloorTests` | — | — |
| DF3 | 2 | checkable | `tests/test_projection.py::ProjectionDesignClosureTests` | — | — |
| DF4 | 2 | checkable | `tests/test_schemas.py::SchemaTests`, `tests/test_substrate.py::SubstrateCorpusTests`, `tests/test_projection.py::ProjectionFeedTests` | — | — |
| DF5 | 2 | checkable | `tests/test_projection.py::ProjectionDeterminismTests` | — | — |
| DR1 | 3 | reckonable | [the design reckoning](#the-design-reckoning) | the governing fact and its four entailments; coherence as every part expressing the fact; the quietest-member selection rule | the standing run's completion evidence (`completion-evidence.results[]`); for a work-unit, its thread of record |

## Doctrine Trace

The three-layer shape carries Honest Signal: each signal is exactly as
strong as its kind — check-green where an assay decides, a recorded
reckoning where judgment does — and the wholeness statement above keeps the
two legible.

Single Home holds at every seam: the discipline is consulted at its commons
home; closure has one checker across the projection contract's face and
Layer 1; determinism, validity, and the section vocabulary are decided at
their owning homes and bound here by citation.

Contract-First: the substrate declaration is the seam between the design
system and gazette's surfaces — declared once at the immutable citation,
built to, and verified against.

Verifiable Completion: the typed table makes the partition and the mandate
parseable facts under the document gate
(`tests/test_design.py::DesignContractDocumentTests`), and the mandate makes
the reckoning's occurrence a fact while its content stays judged.

Positive Form governs the durable definitions here: every value used is a
member of the declared set; every pairing meets the declared floor; every
page carries the structural minimums; the reckoning is recorded at its named
locus.

Grounding and Transmission close the trace: the reckoning reasons from the
stated governing fact, so coherence has an answerable form, and a reckoner
at the gate or the author of a new surface is equipped by this document plus
the homes it cites.
