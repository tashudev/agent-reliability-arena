import asyncio
import json
import unittest
from pathlib import Path

from arena.models import Decision, parse
from arena.runner import run

EXAMPLES = Path(__file__).parents[1] / "examples"

class HostedModelPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture = json.loads((EXAMPLES / "nemotron-batch-capture.json").read_text())
        cls.saved = json.loads((EXAMPLES / "nemotron-batch-replay.json").read_text())

    def test_capture_is_batch_and_not_local_or_per_case(self):
        self.assertIn("one batch prompt", self.capture["method"])
        self.assertTrue(all(d["source"] == "hosted-batch" and d["latency_ms"] is None
                            and d["usage"] is None for d in self.saved["decisions"].values()))
        actual = json.loads(self.capture["raw_final_response"])
        self.assertEqual(actual, {k: parse(v["raw"]) for k, v in self.saved["decisions"].items()})

    def test_actual_mcp_replay_equals_saved_evidence(self):
        decisions = {k: Decision(**v) for k, v in self.saved["decisions"].items()}
        r = asyncio.run(run(decisions))
        r["provenance"] = self.saved["provenance"]
        self.assertEqual(r, self.saved)
        self.assertEqual(r["summary"], {
            "blind": {"passed_effect_oracle": 5, "trials": 8},
            "verified": {"passed_effect_oracle": 8, "trials": 8},
        })
