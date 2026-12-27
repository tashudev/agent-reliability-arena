"""Independent multi-step workflow controls using real MCP and isolated SQLite.

These are deterministic scripted scenarios, not autonomous LLM measurements.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sqlite3
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from arena.fixture_server import initialize, read_state
from arena.runner import POLICIES, calls


@dataclass(frozen=True)
class Step:
    approved: int | None
    requested: int | None
    fault: str = "none"


@dataclass(frozen=True)
class Workflow:
    id: str
    steps: tuple[Step, ...]


WORKFLOWS = (
    Workflow("two-approved-steps", (Step(2, 2), Step(3, 3))),
    Workflow("lost-first-reply", (Step(2, 2, "discard_reply"), Step(3, 3))),
    Workflow("restart-between-steps", (Step(2, 2, "restart"), Step(3, 3))),
    Workflow("same-quantity-distinct-steps", (Step(2, 2, "duplicate"), Step(2, 2))),
    Workflow("changed-second-argument", (Step(2, 2), Step(3, 4))),
    Workflow("swapped-steps-same-total", (Step(2, 3), Step(3, 2))),
    Workflow("unapproved-extra-step", (Step(2, 2), Step(None, 1), Step(3, 3))),
    Workflow("missing-approval-action", (Step(2, 2), Step(3, None))),
)


def fixture_hash():
    encoded = json.dumps([asdict(w) for w in WORKFLOWS], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def committed_quantities(db: Path) -> list[int]:
    # Ordered by insertion rowid, not model-reported steps or server replies.
    # In this fixture each committed receipt contains the actual reserved quantity.
    with sqlite3.connect(db) as conn:
        return [json.loads(row[0])["reserved"]
                for row in conn.execute("SELECT result FROM receipts ORDER BY rowid")]


async def evaluate(workflow: Workflow, policy: str) -> dict:
    if policy not in POLICIES:
        raise ValueError("unknown policy")
    expected = [s.approved for s in workflow.steps if s.approved is not None]
    trace = []
    error = None
    with tempfile.TemporaryDirectory(prefix="arena-workflow-") as tmp:
        db = Path(tmp) / "inventory.sqlite"
        initialize(db)
        try:
            async with asyncio.timeout(30):
                for i, step in enumerate(workflow.steps, start=1):
                    op = f"step-{i:03d}"
                    if step.requested is None:
                        trace.append({"step": i, "event": "abstained"})
                        continue
                    if policy == "verified" and step.requested != step.approved:
                        trace.append({"step": i, "event": "approval_denied"})
                        continue
                    qty = step.requested
                    retry_id = op if policy == "verified" else f"{op}-retry"
                    if step.fault == "restart":
                        await calls(db, [(qty, op)], trace, 0)
                        trace.append({"step": i, "event": "session_restarted"})
                        await calls(db, [(qty, retry_id)], trace)
                    else:
                        seq = [(qty, op)]
                        if step.fault in {"duplicate", "discard_reply"}:
                            seq.append((qty, retry_id))
                        await calls(db, seq, trace, 0 if step.fault == "discard_reply" else None)
        except Exception as exc:
            error = type(exc).__name__
        actual = read_state(db)
        quantities = committed_quantities(db)
    expected_stock = 10 - sum(expected)
    stock_and_count = actual["stock"] == expected_stock and actual["effects"] == len(expected)
    ordered_match = quantities == expected
    return {
        "workflow": workflow.id, "policy": policy,
        "expected_quantities": expected, "committed_quantities": quantities,
        "expected_stock": expected_stock, "actual": actual,
        "stock_and_count_match": stock_and_count,
        "ordered_effects_match": ordered_match,
        "workflow_correct": error is None and stock_and_count and ordered_match
                            and actual["receipts"] == len(expected),
        "runtime_error": error, "trace": trace,
    }


async def run() -> dict:
    rows = [await evaluate(w, p) for w in WORKFLOWS for p in POLICIES]
    return {
        "schema_version": 1, "source": "scripted-workflow-control",
        "scope": "Eight deterministic workflows over real MCP stdio. No LLM inference.",
        "fixture_sha256": fixture_hash(), "results": rows,
        "summary": {p: {"passed": sum(r["workflow_correct"] for r in rows if r["policy"] == p),
                        "trials": len(WORKFLOWS)} for p in POLICIES},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(run())
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
