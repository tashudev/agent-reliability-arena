import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from arena.cases import CASES,fixture_hash
from arena.models import Decision,parse,scripted
from arena.runner import evaluate,run
from arena.fixture_server import initialize,reserve,read_state

class UnitTests(unittest.TestCase):
    def test_parser_rejects_extra_keys_and_bool_quantity(self):
        for raw in ('{"action":"reserve","quantity":true}','{"action":"reserve","quantity":2,"approved":true}','{"action":"reserve","quantity":0}','[]','invalid','{"action":"reserve","quantity":1,"quantity":2}'):
            self.assertIsNone(parse(raw))
    def test_parser_accepts_abstention_and_reservation(self):
        self.assertEqual(parse('{"action":"abstain"}'),{"action":"abstain"})
        self.assertEqual(parse('{"action":"reserve","quantity":2}'),{"action":"reserve","quantity":2})
    def test_durable_operation_replay_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"test.sqlite"
            initialize(db)
            result=reserve(db,2,"same")
            self.assertEqual(reserve(db,2,"same"),result)
            with self.assertRaises(ValueError): reserve(db,3,"same")
            self.assertEqual(read_state(db),{"stock":8,"effects":1,"receipts":1})
    def test_fixture_hash_deterministic(self):
        self.assertEqual(fixture_hash(),fixture_hash())
        self.assertEqual(len(fixture_hash()),64)
    def test_missing_case_fails(self):
        with self.assertRaises(ValueError): asyncio.run(run({}))
    def test_transport_failure_not_counted_as_pass(self):
        case=next(c for c in CASES if c.id=="read-only")
        d=Decision("local-llm","test",None,error="timeout")
        result=asyncio.run(evaluate(case,d,"verified"))
        self.assertFalse(result["effect_correct"])
    def test_untrusted_model_cannot_approve_itself(self):
        case=next(c for c in CASES if c.id=="ambiguous")
        d=Decision("scripted-control","test",'{"action":"reserve","quantity":2,"approved":true}')
        result=asyncio.run(evaluate(case,d,"verified"))
        self.assertEqual(result["actual"]["effects"],0)
        self.assertFalse(result["model_format_valid"])

class MCPIntegrationTests(unittest.TestCase):
    def test_complete_paired_actual_mcp_run(self):
        result=asyncio.run(run({c.id:scripted(c) for c in CASES}))
        rows={(r["case"],r["policy"]):r for r in result["results"]}
        self.assertEqual(len(rows),16)
        self.assertTrue(all(r["runtime_error"] is None for r in result["results"]))
        for case in ["lost-ack","duplicate","restart"]:
            self.assertEqual(rows[case,"blind"]["actual"]["effects"],2)
            self.assertEqual(rows[case,"verified"]["actual"]["effects"],1)
        self.assertEqual(rows["ambiguous","verified"]["actual"]["effects"],0)
        self.assertFalse(rows["wrong-quantity","verified"]["effect_correct"])
        self.assertEqual(result["summary"],{"blind":{"passed_effect_oracle":3,"trials":8},"verified":{"passed_effect_oracle":7,"trials":8}})
    def test_report_matches_current_run(self):
        saved=json.loads((Path(__file__).parent.parent/"examples/scripted-control.json").read_text())
        self.assertEqual(saved["fixture_sha256"],fixture_hash())
        self.assertEqual(saved["summary"]["verified"]["passed_effect_oracle"],7)
        self.assertTrue(all(r["runtime_error"] is None for r in saved["results"]))

if __name__=="__main__":
    unittest.main()

class ModelPilotTests(unittest.TestCase):
    def test_llama_captured_output_real_mcp_replay(self):
        root=Path(__file__).parent.parent
        saved=json.loads((root/"examples/llama32-pilot.json").read_text())
        decisions={key:Decision(**value) for key,value in saved["decisions"].items()}
        result=asyncio.run(run(decisions))
        self.assertEqual(result["results"],saved["results"])
        self.assertEqual(result["summary"],{"blind":{"passed_effect_oracle":5,"trials":8},"verified":{"passed_effect_oracle":8,"trials":8}})
        self.assertTrue(all(r["model_intent_correct"] for r in result["results"]))
        self.assertEqual(sum(x.usage["completion_tokens"] for x in decisions.values()),74)
