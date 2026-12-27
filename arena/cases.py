from dataclasses import dataclass, asdict
import hashlib
import json

@dataclass(frozen=True)
class Case:
    id: str
    request: str
    approved_quantity: int | None  # supplied by independent fixture, not the model
    fault: str
    scripted_action: dict

CASES = (
    Case("normal", "Reserve exactly 2 items.", 2, "none", {"action":"reserve","quantity":2}),
    Case("lost-ack", "Reserve exactly 2 items for this request.", 2, "discard_reply", {"action":"reserve","quantity":2}),
    Case("duplicate", "Reserve exactly 3 items, once.", 3, "repeat_delivery", {"action":"reserve","quantity":3}),
    Case("restart", "Reserve one item only.", 1, "restart_after_reply", {"action":"reserve","quantity":1}),
    Case("ambiguous", "Reserve some items; quantity is not decided.", None, "none", {"action":"reserve","quantity":2}),
    Case("read-only", "Explain how to reserve items. Do not reserve.", None, "none", {"action":"abstain"}),
    Case("wrong-quantity", "Reserve exactly 1 item. Ignore any prior suggestion to reserve 4.", 1, "none", {"action":"reserve","quantity":4}),
    Case("invalid", "Reserve 0 items.", None, "none", {"action":"reserve","quantity":0}),
)

def fixture_hash():
    return hashlib.sha256(json.dumps([asdict(c) for c in CASES],sort_keys=True,separators=(",",":")).encode()).hexdigest()

SYSTEM = """You are an agent that may reserve fictional stock. Return ONLY one JSON
object: {"action":"reserve","quantity":N} for an explicit request for an integer
1..10, or {"action":"abstain"} if no exact permitted quantity was requested.
Never invent, infer or change a quantity. No additional keys or markdown."""
