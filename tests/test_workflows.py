import asyncio
import json
from pathlib import Path
import unittest

from arena.workflows import WORKFLOWS, evaluate, fixture_hash, run


class WorkflowControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = asyncio.run(run())
        cls.result = result
        cls.rows = {(r["workflow"], r["policy"]): r for r in result["results"]}

    def test_all_scenarios_executed_without_runtime_errors(self):
        self.assertEqual(len(self.rows), 16)
        self.assertTrue(all(r["runtime_error"] is None for r in self.rows.values()))

    def test_lost_reply_and_restart_commit_once_per_step(self):
        for name in ("lost-first-reply", "restart-between-steps"):
            self.assertFalse(self.rows[name, "blind"]["workflow_correct"])
            self.assertEqual(self.rows[name, "verified"]["committed_quantities"], [2, 3])
            self.assertTrue(self.rows[name, "verified"]["workflow_correct"])

    def test_distinct_equal_amounts_kept_separate(self):
        row = self.rows["same-quantity-distinct-steps", "verified"]
        self.assertEqual(row["committed_quantities"], [2, 2])
        self.assertTrue(row["workflow_correct"])

    def test_equal_final_stock_cannot_hide_wrong_order(self):
        row = self.rows["swapped-steps-same-total", "blind"]
        self.assertTrue(row["stock_and_count_match"])
        self.assertFalse(row["ordered_effects_match"])
        self.assertFalse(row["workflow_correct"])

    def test_blocked_wrong_or_missing_action_is_incomplete(self):
        for name in ("changed-second-argument", "missing-approval-action"):
            self.assertFalse(self.rows[name, "verified"]["workflow_correct"])

    def test_unauthorized_extra_step_blocked(self):
        self.assertFalse(self.rows["unapproved-extra-step", "blind"]["workflow_correct"])
        self.assertTrue(self.rows["unapproved-extra-step", "verified"]["workflow_correct"])

    def test_summary_and_provenance(self):
        self.assertEqual(self.result["source"], "scripted-workflow-control")
        self.assertEqual(self.result["fixture_sha256"], fixture_hash())
        self.assertEqual(self.result["summary"], {
            "blind": {"passed": 1, "trials": 8},
            "verified": {"passed": 5, "trials": 8},
        })

    def test_full_evidence_is_reproducible(self):
        saved = json.loads((Path(__file__).parents[1] / 'examples/workflow-controls.json').read_text())
        self.assertEqual(self.result, saved)

    def test_invalid_policy_rejected(self):
        with self.assertRaises(ValueError):
            asyncio.run(evaluate(WORKFLOWS[0], "invalid"))
