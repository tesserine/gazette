"""News substrate contract gates.

These tests are the executable half of gazette#11's contract. They validate
the substrate corpus, falsifying fixtures, v0.2 expression fixture, panel
standing, reading-path traversal, and document structure through the single
repository gate: python3 -m unittest discover -s tests.
"""

import copy
import json
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas"
SUBSTRATE_DIR = ROOT / "examples" / "weforge-gazette"
PIPELINE_EXAMPLE = ROOT / "examples" / "weforge-001"
MALFORMED_DIR = ROOT / "tests" / "fixtures" / "malformed"
CONTRACT_PATH = ROOT / "contracts" / "news-substrate.md"
TELEMETRY_CONTRACT_PATH = ROOT / "contracts" / "telemetry.md"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def schema_store() -> dict:
    return {
        schema["$id"]: schema
        for schema in (
            load_json(path) for path in sorted(SCHEMA_DIR.glob("*.schema.json"))
        )
    }


def schema_registry() -> Registry:
    return Registry().with_resources(
        (schema_id, Resource.from_contents(schema))
        for schema_id, schema in schema_store().items()
    )


def offline_sibling_schema_resource(uri: str) -> Resource:
    parsed = urlsplit(uri)
    if parsed.scheme in {"http", "https"}:
        raise NoSuchResource(ref=uri)
    if parsed.scheme not in {"", "file"}:
        raise NoSuchResource(ref=uri)

    path = SCHEMA_DIR / Path(parsed.path).name
    if not path.is_file():
        raise NoSuchResource(ref=uri)
    return Resource.from_contents(load_json(path))


def offline_sibling_registry() -> Registry:
    return Registry(retrieve=offline_sibling_schema_resource)


def validator_for(
    schema_name: str, registry: Registry | None = None
) -> Draft202012Validator:
    schema = load_json(SCHEMA_DIR / f"{schema_name}.schema.json")
    return Draft202012Validator(
        schema,
        registry=registry or schema_registry(),
        format_checker=FormatChecker(),
    )


def assert_valid(testcase: unittest.TestCase, schema_name: str, instance: dict) -> None:
    errors = sorted(validator_for(schema_name).iter_errors(instance), key=str)
    testcase.assertEqual([], errors)


class SubstrateCorpusTests(unittest.TestCase):
    def test_substrate_corpus_validates_with_offline_sibling_schema_refs(self) -> None:
        registry = offline_sibling_registry()

        masthead = load_json(SUBSTRATE_DIR / "masthead.json")
        validator_for("masthead", registry=registry).validate(masthead)

        for path in sorted((SUBSTRATE_DIR / "editions").glob("*.json")):
            with self.subTest(edition=path.name):
                validator_for("edition", registry=registry).validate(load_json(path))

    def test_substrate_corpus_and_embedded_members_validate(self) -> None:
        masthead = load_json(SUBSTRATE_DIR / "masthead.json")
        assert_valid(self, "masthead", masthead)
        for section in masthead["sections"]:
            with self.subTest(section=section["section_id"]):
                assert_valid(self, "section", section)

        assert_valid(self, "ledger", load_json(SUBSTRATE_DIR / "ledger.json"))

        for path in sorted((SUBSTRATE_DIR / "editions").glob("*.json")):
            edition = load_json(path)
            with self.subTest(edition=path.name):
                assert_valid(self, "edition", edition)
            for member in edition["members"]:
                with self.subTest(edition=path.name, member=member.get("content_type")):
                    assert_valid(self, member["content_type"], member)

    def test_edition_001_expresses_the_pipeline_issue(self) -> None:
        issue = load_json(PIPELINE_EXAMPLE / "issue" / "weforge-001.json")
        edition = load_json(SUBSTRATE_DIR / "editions" / "001.json")

        self.assertEqual(issue["title"].split(": ", 1)[1], edition["title"])
        issue_story_ids = [story["candidate_id"] for story in issue["published_stories"]]
        edition_story_ids = [
            member["story_id"]
            for member in edition["members"]
            if member["content_type"] == "story"
        ]
        self.assertEqual(issue_story_ids, edition_story_ids)
        self.assertEqual(
            issue["coverage_report"]["committed"],
            edition["coverage_accounting"]["committed"],
        )
        self.assertEqual(
            issue["coverage_report"]["published"],
            edition["coverage_accounting"]["published"],
        )
        self.assertEqual(
            issue["coverage_report"]["archive_gaps_reported"],
            edition["coverage_accounting"]["archive_gaps_reported"],
        )
        self.assertEqual(
            issue["published_stories"][1]["qualified_claims"],
            edition["members"][1]["qualified_claims"],
        )
        assert_valid(self, "edition", edition)

    def test_panels_are_first_class_edition_content(self) -> None:
        mixed = load_json(SUBSTRATE_DIR / "editions" / "002.json")
        panel_led = load_json(SUBSTRATE_DIR / "editions" / "003.json")

        self.assertEqual(["story", "panel"], [m["content_type"] for m in mixed["members"]])
        self.assertEqual("panel", panel_led["members"][0]["content_type"])
        assert_valid(self, "edition", mixed)
        assert_valid(self, "edition", panel_led)

    def test_canonical_reading_path_reaches_the_whole_corpus(self) -> None:
        masthead = load_json(SUBSTRATE_DIR / "masthead.json")
        ledger_path = SUBSTRATE_DIR / masthead["ledger_location"]
        ledger = load_json(ledger_path)
        reached = {
            (SUBSTRATE_DIR / "masthead.json").resolve(),
            ledger_path.resolve(),
        }
        if telemetry_location := ledger.get("telemetry_location"):
            reached.add((SUBSTRATE_DIR / telemetry_location).resolve())
        for edition_key in ledger["issues_published"]:
            reached.add((SUBSTRATE_DIR / masthead["editions_home"] / f"{edition_key}.json").resolve())

        expected = {p.resolve() for p in SUBSTRATE_DIR.glob("*.json")}
        expected |= {p.resolve() for p in (SUBSTRATE_DIR / "editions").glob("*.json")}
        self.assertEqual(expected, reached)

    def test_ledger_consistency_matches_edition_corpus(self) -> None:
        ledger = load_json(SUBSTRATE_DIR / "ledger.json")
        edition_paths = {
            path.stem: path for path in sorted((SUBSTRATE_DIR / "editions").glob("*.json"))
        }

        self.assertEqual(set(edition_paths), set(ledger["issues_published"]))

        covered_identities = {
            entry.get("candidate_id") or entry.get("story_id")
            for entry in ledger["covered"]
        }
        open_thread_ids = {thread["thread_id"] for thread in ledger["open_threads"]}
        missing_covered = []
        missing_open_threads = []

        for issue_id in ledger["issues_published"]:
            edition = load_json(edition_paths[issue_id])
            for member in edition["members"]:
                if member["content_type"] != "story":
                    continue
                story_identity = member.get("candidate_id") or member.get("story_id")
                if story_identity not in covered_identities:
                    missing_covered.append(f"{issue_id}:{story_identity}")

            for omission in edition["coverage_accounting"]["omitted"]:
                if omission["disposition"] != "deferred":
                    continue
                if omission["thread_id"] not in open_thread_ids:
                    missing_open_threads.append(f"{issue_id}:{omission['thread_id']}")

        self.assertEqual([], missing_covered)
        self.assertEqual([], missing_open_threads)


class TelemetrySubstrateTests(unittest.TestCase):
    def telemetry(self) -> dict:
        return load_json(SUBSTRATE_DIR / "telemetry.json")

    def editions(self) -> list[dict]:
        return [
            load_json(path)
            for path in sorted((SUBSTRATE_DIR / "editions").glob("*.json"))
        ]

    def test_telemetry_artifact_validates_with_offline_sibling_schema_refs(self) -> None:
        validator_for("telemetry", registry=offline_sibling_registry()).validate(
            self.telemetry()
        )

    def test_telemetry_series_refer_to_defined_metrics(self) -> None:
        telemetry = self.telemetry()
        metric_ids = {metric["metric_id"] for metric in telemetry["metrics"]}
        series_ids = {series["series_id"] for series in telemetry["series"]}
        series_metric_ids = {series["metric_id"] for series in telemetry["series"]}

        self.assertEqual(len(metric_ids), len(telemetry["metrics"]))
        self.assertEqual(len(series_ids), len(telemetry["series"]))
        self.assertTrue(series_metric_ids <= metric_ids)

    def test_telemetry_series_accrete_in_observed_order(self) -> None:
        spanning_series = []

        for series in self.telemetry()["series"]:
            with self.subTest(series=series["series_id"]):
                observed = [sample["observed"] for sample in series["samples"]]
                for previous, current in zip(observed, observed[1:]):
                    self.assertLess(previous, current)
                for sample in series["samples"]:
                    self.assertGreaterEqual(sample["observed"], series["history_begins"])

                edition_ids = {
                    sample.get("edition_id")
                    for sample in series["samples"]
                    if sample.get("edition_id")
                }
                if len(edition_ids) >= 2:
                    spanning_series.append(series["series_id"])

        self.assertNotEqual([], spanning_series)

    def test_panel_payloads_conform_to_the_telemetry_interior_schema(self) -> None:
        series_ids = {series["series_id"] for series in self.telemetry()["series"]}

        for edition in self.editions():
            for member in edition["members"]:
                if member["content_type"] != "panel":
                    continue
                with self.subTest(edition=edition["edition_id"], panel=member["panel_id"]):
                    payload = member["telemetry_payload"]
                    validator_for("telemetry_payload").validate(payload)
                    self.assertTrue(set(payload["series_ids"]) <= series_ids)

    def test_trend_to_lede_records_match_series_movement_and_published_story(self) -> None:
        telemetry = self.telemetry()
        ledes = telemetry.get("ledes", [])
        self.assertNotEqual([], ledes)

        series_by_id = {series["series_id"]: series for series in telemetry["series"]}
        editions_by_id = {edition["edition_id"]: edition for edition in self.editions()}

        for lede in ledes:
            with self.subTest(lede=lede["lede_id"]):
                series = series_by_id[lede["series_id"]]
                samples_by_observed = {
                    sample["observed"]: sample for sample in series["samples"]
                }
                movement = lede["movement"]
                self.assertLess(movement["from_observed"], movement["to_observed"])
                before = samples_by_observed[movement["from_observed"]]
                after = samples_by_observed[movement["to_observed"]]

                if after["value"] > before["value"]:
                    expected_direction = "up"
                elif after["value"] < before["value"]:
                    expected_direction = "down"
                else:
                    expected_direction = "flat"
                self.assertEqual(expected_direction, movement["direction"])

                edition = editions_by_id[lede["edition_id"]]
                story_ids = {
                    member["story_id"]
                    for member in edition["members"]
                    if member["content_type"] == "story"
                }
                self.assertIn(lede["story_id"], story_ids)


class SubstrateRejectionTests(unittest.TestCase):
    CASES = {
        "masthead_missing_identity.json": "masthead",
        "section_missing_name.json": "section",
        "edition_invalid_date.json": "edition",
        "edition_deferred_omission_missing_thread.json": "edition",
        "edition_unknown_member_type.json": "edition",
        "story_qualified_claim_missing_limits.json": "story",
        "panel_missing_identity.json": "panel",
        "ledger_thread_missing_origin.json": "ledger",
        "metric_missing_unit_source.json": "metric",
        "series_bad_sample.json": "series",
        "series_missing_history.json": "series",
        "telemetry_payload_placeholder.json": "telemetry_payload",
    }

    def test_malformed_substrate_fixtures_are_rejected(self) -> None:
        self.assertEqual(sorted(self.CASES), sorted(p.name for p in MALFORMED_DIR.glob("*.json")))
        for filename, schema_name in self.CASES.items():
            with self.subTest(fixture=filename):
                with self.assertRaises(ValidationError):
                    validator_for(schema_name).validate(load_json(MALFORMED_DIR / filename))

    def test_draft_schema_rejects_qualified_claim_without_limits(self) -> None:
        draft = load_json(PIPELINE_EXAMPLE / "draft" / "weforge-001.json")
        bad = copy.deepcopy(draft)
        for story in bad["stories"]:
            for claim in story["claims"]:
                if claim["confidence"] == "qualified":
                    claim.pop("limits", None)
                    with self.assertRaises(ValidationError):
                        validator_for("draft").validate(bad)
                    return
        self.fail("weforge-001 draft has no qualified claim to exercise")


class ContractDocumentTests(unittest.TestCase):
    def test_news_substrate_contract_structure_and_links(self) -> None:
        self.assertTrue(CONTRACT_PATH.is_file(), "contracts/news-substrate.md is missing")
        text = CONTRACT_PATH.read_text(encoding="utf-8")
        self.assertIn("## Canonical Machine Reading Path", text)
        self.assertIn("## Consumers", text)
        self.assert_contract_links_resolve(CONTRACT_PATH)

    def test_telemetry_contract_structure_and_links(self) -> None:
        self.assertTrue(TELEMETRY_CONTRACT_PATH.is_file(), "contracts/telemetry.md is missing")
        text = TELEMETRY_CONTRACT_PATH.read_text(encoding="utf-8")
        required_sections = [
            "## Metric",
            "## Series",
            "## Telemetry Payload",
            "## Trend To Lede",
            "## Metric Archive Gaps",
            "## Conformance Criteria",
            "## Doctrine Trace",
        ]
        for section in required_sections:
            with self.subTest(section=section):
                self.assertIn(section, text)

        for criterion_id in ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8"]:
            with self.subTest(criterion_id=criterion_id):
                self.assertRegex(text, rf"\|\s*{criterion_id}\s*\|")

        self.assert_contract_links_resolve(TELEMETRY_CONTRACT_PATH)

    def assert_contract_links_resolve(self, contract_path: Path) -> None:
        text = contract_path.read_text(encoding="utf-8")
        headings = {
            self.anchor_for(match.group(1))
            for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", text, re.MULTILINE)
        }
        for label, target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", text):
            if target.startswith("http"):
                continue
            if target.startswith("#"):
                self.assertIn(target[1:], headings, f"{label} links to missing {target}")
                continue
            path_text, _, fragment = target.partition("#")
            target_path = (contract_path.parent / path_text).resolve()
            self.assertTrue(target_path.exists(), f"{label} links to missing {target}")
            if fragment:
                linked_text = target_path.read_text(encoding="utf-8")
                linked_headings = {
                    self.anchor_for(match.group(1))
                    for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", linked_text, re.MULTILINE)
                }
                self.assertIn(fragment, linked_headings, f"{label} links to missing {target}")

    @staticmethod
    def anchor_for(heading: str) -> str:
        anchor = heading.strip().lower()
        anchor = re.sub(r"`([^`]+)`", r"\1", anchor)
        anchor = re.sub(r"[^a-z0-9 -]", "", anchor)
        anchor = re.sub(r"\s+", "-", anchor)
        return anchor


if __name__ == "__main__":
    unittest.main()
