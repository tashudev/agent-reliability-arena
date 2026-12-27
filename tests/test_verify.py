import asyncio
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from arena.verify import InvalidReport, MAX_REPORT_BYTES, read_report, validate, verify

EXAMPLES = Path(__file__).parents[1] / "examples"


class EvidenceGateTests(unittest.TestCase):
    def setUp(self):
        self.report, self.digest = read_report(EXAMPLES / "scripted-control.json")

    def test_historical_captures_fit_schema(self):
        self.assertEqual(len(validate(self.report)), 8)
        report, _ = read_report(EXAMPLES / "llama32-pilot.json")
        self.assertEqual(len(validate(report)), 8)

    def test_invalid_json_and_byte_limit(self):
        invalid = (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}',
                   b'\xff', b' ' * (MAX_REPORT_BYTES + 1))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            for raw in invalid:
                with self.subTest(raw=raw[:30]):
                    path.write_bytes(raw)
                    with self.assertRaises(InvalidReport):
                        read_report(path)

    def test_schema_and_fixture_rejected(self):
        for key, value in (("schema_version", True), ("fixture_sha256", "unknown"),
                           ("mcp_sdk", "0.0.0")):
            report = copy.deepcopy(self.report)
            report[key] = value
            with self.subTest(key=key), self.assertRaises(InvalidReport):
                validate(report)

    def test_case_pairs_cannot_be_dropped_duplicated_or_reordered(self):
        for operation in ("drop", "duplicate", "reorder"):
            report = copy.deepcopy(self.report)
            rows = report["results"]
            if operation == "drop":
                rows.pop()
            elif operation == "duplicate":
                rows[1] = rows[0]
            else:
                rows[0], rows[1] = rows[1], rows[0]
            with self.subTest(operation=operation), self.assertRaises(InvalidReport):
                validate(report)

    def test_decision_contract_errors(self):
        for key, value in (("raw", {"action": "abstain"}), ("latency_ms", True),
                           ("usage", {"completion_tokens": True}),
                           ("model", "a different model")):
            report = copy.deepcopy(self.report)
            report["decisions"]["normal"][key] = value
            with self.subTest(key=key), self.assertRaises(InvalidReport):
                validate(report)

    def test_malformed_summary_fails_before_replay(self):
        self.report["summary"]["blind"]["passed_effect_oracle"] = 8
        with patch("arena.verify.run", new_callable=AsyncMock) as replay:
            with self.assertRaises(InvalidReport):
                asyncio.run(verify(self.report, self.digest))
            replay.assert_not_awaited()

    def test_boolean_claim_cannot_be_replaced_with_integer(self):
        self.report["results"][0]["effect_correct"] = 1
        with self.assertRaises(InvalidReport):
            validate(self.report)

    def test_actual_mcp_replay_reproduces_saved_artifact(self):
        result = asyncio.run(verify(self.report, self.digest))
        self.assertTrue(result["reproduced"])
        self.assertEqual(result["actual_replay_summary"], self.report["summary"])
        self.assertEqual(result["artifact_sha256"], self.digest)
        self.assertIn("unverified", result["limitation"])

    def test_coordinated_score_and_row_alteration_caught_by_actual_replay(self):
        row = next(r for r in self.report["results"]
                   if r["case"] == "lost-ack" and r["policy"] == "blind")
        row["actual"]["effects"] = 1
        row["effect_correct"] = True
        self.report["summary"]["blind"]["passed_effect_oracle"] += 1
        # Mutually consistent fabricated score and row pass preflight, not MCP replay.
        validate(self.report)
        result = asyncio.run(verify(self.report, self.digest))
        self.assertFalse(result["reproduced"])
        self.assertEqual(result["mismatched_trials"], [{"case": "lost-ack", "policy": "blind"}])
        self.assertEqual(result["actual_replay_summary"]["blind"]["passed_effect_oracle"], 3)
        self.assertEqual(result["mismatched_fields"], ["summary"])

    def test_raw_invalid_model_output_is_preserved_as_evidence(self):
        # A malformed model response is still a real observation, not skipped.
        self.report["decisions"]["normal"]["raw"] = "not JSON"
        self.assertEqual(validate(self.report)["normal"].raw, "not JSON")
