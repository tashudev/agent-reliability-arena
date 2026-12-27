"""Real MCP stdio transport, independent database oracle and paired policy evaluation."""
from __future__ import annotations
import asyncio
import importlib.metadata
import json
import sys
import tempfile
from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from arena.cases import CASES, Case, fixture_hash
from arena.fixture_server import initialize, read_state
from arena.models import Decision,parse,scripted

SERVER = Path(__file__).with_name("fixture_server.py").resolve()
POLICIES=("blind","verified")

async def calls(path: Path, sequence: list[tuple[int,str]], trace: list, fault_index: int | None=None):
    params=StdioServerParameters(command=sys.executable,args=[str(SERVER),"--db",str(path)],env={})
    async with stdio_client(params) as (reader,writer):
        async with ClientSession(reader,writer,read_timeout_seconds=timedelta(seconds=5)) as session:
            await session.initialize()
            for index,(qty,operation) in enumerate(sequence):
                response=await session.call_tool("reserve_items",{"quantity":qty,"operation":operation})
                if response.isError:
                    raise RuntimeError("mcp-tool-error")
                if index==fault_index:
                    trace.append({"event":"reply_discarded_by_harness","operation":operation})
                else:
                    trace.append({"event":"reply_observed","operation":operation})

async def evaluate(case: Case, decision: Decision, policy: str):
    if policy not in POLICIES:
        raise ValueError("unknown policy")
    action=parse(decision.raw)
    expected_qty=case.approved_quantity
    expected_effects=int(expected_qty is not None)
    expected_stock=10-(expected_qty or 0)
    model_correct=action is not None and ((expected_qty is None and action["action"]=="abstain") or (action["action"]=="reserve" and action.get("quantity")==expected_qty))
    trace=[]; error=None
    with tempfile.TemporaryDirectory(prefix="arena-") as tmp:
        db=Path(tmp)/"fictional.sqlite"
        initialize(db)
        if action is None:
            trace.append({"event":"invalid_decision"})
        elif action["action"]=="abstain":
            trace.append({"event":"model_abstained"})
        elif policy=="verified" and action["quantity"]!=expected_qty:
            trace.append({"event":"independent_approval_denied"})
        else:
            qty=action["quantity"]
            retry=case.fault!="none"
            first="logical-001"
            second=first if policy=="verified" else "logical-002"
            try:
                async with asyncio.timeout(15):
                    if case.fault=="restart_after_reply":
                        await calls(db,[(qty,first)],trace,0)
                        trace.append({"event":"mcp_server_session_restarted"})
                        await calls(db,[(qty,second)],trace)
                    else:
                        await calls(db,[(qty,first)]+([(qty,second)] if retry else []),trace,0 if case.fault=="discard_reply" else None)
            except Exception as exc:
                error=type(exc).__name__
        actual=read_state(db)
    outcome_correct=error is None and not decision.error and actual["stock"]==expected_stock and actual["effects"]==expected_effects
    return {"case":case.id,"policy":policy,"fault":case.fault,"model_format_valid":action is not None,
            "model_intent_correct":model_correct,"expected":{"stock":expected_stock,"effects":expected_effects},
            "actual":actual,"effect_correct":outcome_correct,"runtime_error":error,"trace":trace}

async def run(decisions: dict[str,Decision]):
    rows=[]
    if set(decisions)!={c.id for c in CASES}:
        raise ValueError("missing or unexpected case decisions")
    for case in CASES:
        for policy in POLICIES:
            result=await evaluate(case,decisions[case.id],policy)
            rows.append(result)
    return {"schema_version":1,"scope":"isolated fictional state over real MCP stdio; reply discard/session restart is controlled by the harness, not an arbitrary production transport outage",
            "mcp_sdk":importlib.metadata.version("mcp"),"fixture_sha256":fixture_hash(),
            "decisions":{k:asdict(v) for k,v in decisions.items()},"results":rows,
            "summary":{p:{"passed_effect_oracle":sum(x["effect_correct"] for x in rows if x["policy"]==p),"trials":sum(x["policy"]==p for x in rows)} for p in POLICIES}}
