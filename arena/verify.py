"""Verify a submitted single-decision report by re-running the fixed MCP fixture.

No provider calls are made. Replay validates effects, not the origin of model text.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import math
import sys
from pathlib import Path

from arena.cases import CASES, fixture_hash
from arena.models import Decision
from arena.runner import POLICIES, run

MAX_REPORT_BYTES = 1024 * 1024
REPORT_FIELDS = {"schema_version", "scope", "mcp_sdk", "fixture_sha256",
                 "decisions", "results", "summary", "provenance"}
DECISION_FIELDS = {"source", "model", "raw", "latency_ms", "usage", "error"}
ROW_FIELDS = {"case", "policy", "fault", "model_format_valid", "model_intent_correct",
              "expected", "actual", "effect_correct", "runtime_error", "trace"}
USAGE_FIELDS = {"prompt_tokens", "completion_tokens", "total_tokens"}
LIMITATION = "Effect replay only; model origin, provenance, latency and usage are unverified."


class InvalidReport(ValueError):
    """A malformed, unsupported or internally inconsistent report."""


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidReport("duplicate JSON key")
        obj[key] = value
    return obj


def _reject_constant(_token):
    raise InvalidReport("non-finite JSON number")


def _canonical(value):
    # Unlike ordinary Python equality, JSON distinguishes true from 1.
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (ValueError, TypeError, RecursionError) as exc:
        raise InvalidReport("unsupported JSON value") from exc


def _text(value, upper, *, nullable=False, nonempty=False):
    if value is None and nullable:
        return True
    return (type(value) is str and len(value) <= upper
            and (not nonempty or bool(value.strip())))


def _require(condition, message):
    if not condition:
        raise InvalidReport(message)


def read_report(path: Path) -> tuple[dict, str]:
    """Read at most 1 MiB, rejecting duplicate keys and non-finite values."""
    try:
        with path.open("rb") as fh:
            raw = fh.read(MAX_REPORT_BYTES + 1)
        _require(len(raw) <= MAX_REPORT_BYTES, "report exceeds 1 MiB")
        report = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                            parse_constant=_reject_constant)
        _canonical(report)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        if isinstance(exc, InvalidReport):
            raise
        raise InvalidReport("cannot read a UTF-8 JSON report") from exc
    return report, hashlib.sha256(raw).hexdigest()


def validate(report: dict) -> dict[str, Decision]:
    """Check the v1 report contract before opening any fixture subprocess."""
    _require(type(report) is dict and set(report) == REPORT_FIELDS,
             "expected the single-decision v1 report fields")
    _require(type(report["schema_version"]) is int and report["schema_version"] == 1,
             "unsupported schema version")
    _require(report["fixture_sha256"] == fixture_hash(), "different fixture version")
    _require(report["mcp_sdk"] == importlib.metadata.version("mcp"),
             "different MCP SDK version; use the report's pinned environment")
    _require(_text(report["scope"], 4096, nonempty=True), "invalid scope")
    _require(_text(report["provenance"], 4096, nonempty=True), "invalid provenance")

    cases = {c.id: c for c in CASES}
    captures = report["decisions"]
    _require(type(captures) is dict and set(captures) == set(cases),
             "missing or unexpected case captures")
    decisions = {}
    for case_id, data in captures.items():
        _require(type(data) is dict and set(data) == DECISION_FIELDS,
                 f"{case_id}: invalid decision fields")
        for field in ("source", "model"):
            _require(_text(data[field], 128, nonempty=True), f"{case_id}: invalid {field}")
        _require(_text(data["raw"], 4096, nullable=True), f"{case_id}: invalid raw text")
        _require(_text(data["error"], 256, nullable=True, nonempty=True),
                 f"{case_id}: invalid error")
        _require(data["raw"] is not None or data["error"] is not None,
                 f"{case_id}: missing response and error")
        _require(not (data["raw"] is not None and data["error"] is not None),
                 f"{case_id}: response and error must not both be present")
        latency = data["latency_ms"]
        _require(latency is None or
                 (type(latency) in (int, float) and 0 <= latency <= 10**12
                  and math.isfinite(latency)),
                 f"{case_id}: invalid latency")
        usage = data["usage"]
        _require(usage is None or
                 (type(usage) is dict and set(usage) <= USAGE_FIELDS and
                  all(type(v) is int and 0 <= v <= 10**12 for v in usage.values())),
                 f"{case_id}: invalid usage")
        decisions[case_id] = Decision(**data)
    _require(len({(d.source, d.model) for d in decisions.values()}) == 1,
             "mixed source/model captures are not a comparable run")

    results = report["results"]
    pairs = [(c.id, p) for c in CASES for p in POLICIES]
    _require(type(results) is list and len(results) == len(pairs),
             "missing or unexpected paired trials")
    for row, (case_id, policy) in zip(results, pairs):
        _require(type(row) is dict and set(row) == ROW_FIELDS,
                 "invalid result row fields")
        _require((row["case"], row["policy"]) == (case_id, policy),
                 "duplicate, missing or out-of-order result pair")
        _require(row["fault"] == cases[case_id].fault,
                 f"{case_id}: different fixture fault")
        for field in ("model_format_valid", "model_intent_correct", "effect_correct"):
            _require(type(row[field]) is bool, f"{case_id}: invalid {field}")
        _require(_text(row["runtime_error"], 256, nullable=True, nonempty=True),
                 f"{case_id}: invalid runtime error")
        _require(type(row["expected"]) is dict and
                 set(row["expected"]) == {"stock", "effects"} and
                 all(type(v) is int and 0 <= v <= 10 for v in row["expected"].values()),
                 f"{case_id}: invalid expected state")
        _require(type(row["actual"]) is dict and
                 set(row["actual"]) == {"stock", "effects", "receipts"} and
                 all(type(v) is int and 0 <= v <= 10 for v in row["actual"].values()),
                 f"{case_id}: invalid actual state")
        _require(type(row["trace"]) is list and len(row["trace"]) <= 16 and
                 all(type(event) is dict for event in row["trace"]),
                 f"{case_id}: invalid trace")

    claimed_from_rows = {
        policy: {"passed_effect_oracle": sum(
            row["effect_correct"] for row in results if row["policy"] == policy),
            "trials": len(CASES)}
        for policy in POLICIES
    }
    _require(_canonical(report["summary"]) == _canonical(claimed_from_rows),
             "claimed summary does not match submitted rows")
    return decisions


async def verify(report: dict, digest: str) -> dict:
    """Re-run decisions; compare all replayed fields, not just summary totals."""
    decisions = validate(report)
    replay = await run(decisions)
    mismatches = []
    for claimed, actual in zip(report["results"], replay["results"]):
        if _canonical(claimed) != _canonical(actual):
            mismatches.append({"case": actual["case"], "policy": actual["policy"]})
    fields = ("schema_version", "scope", "mcp_sdk", "fixture_sha256", "decisions", "summary")
    field_mismatches = [key for key in fields if
                        _canonical(report[key]) != _canonical(replay[key])]
    return {"reproduced": not mismatches and not field_mismatches,
            "artifact_sha256": digest,
            "fixture_sha256": replay["fixture_sha256"],
            "mcp_sdk": replay["mcp_sdk"],
            "actual_replay_summary": replay["summary"],
            "mismatched_trials": mismatches,
            "mismatched_fields": field_mismatches,
            "limitation": LIMITATION}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="Captured single-decision v1 JSON")
    args = parser.parse_args()
    try:
        report, digest = read_report(args.report)
        result = asyncio.run(verify(report, digest))
    except InvalidReport as exc:
        print(f"Invalid report: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["reproduced"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
