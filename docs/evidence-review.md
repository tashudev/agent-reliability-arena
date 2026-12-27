# Review a contributed evidence artifact

A dashboard is a view of supplied JSON, not a proof that a reported score is correct. Before describing a new single-decision result as reproduced, verify the submitted report against the same pinned fixture and SDK.

```sh
python -m pip install -r requirements.txt
python -m arena.verify examples/llama32-pilot.json
python -m arena.verify examples/scripted-control.json
```

You should see `"reproduced": true` and the actual replay summaries of 5/8 blind and 8/8 verified for the captured Llama pilot, and 3/8 blind and 7/8 verified for the scripted control. A reproduced report can have failing cases.

## What the reviewer checks

1. A bounded UTF-8 JSON input (up to 1 MiB), without duplicate keys/non-finite numbers.
2. Exact schema, fixture hash and installed MCP SDK; all eight case captures and all sixteen ordered case/policy trials, no duplicate or dropped trials. Each decision retains its original raw text/error.
3. The claimed summary agrees with submitted rows; a score cannot be edited independently.
4. Execute both policies over the trusted local fixture and inspect isolated SQLite effects, without loading any model. The actual replay is compared against every submitted row and the claimed summary. A coordinated edit of the claimed row and summary still fails if it disagrees with replay.
5. Output the input file's SHA-256, actual replay summary, and mismatching case/policy identifiers or top-level fields. No submitted provider text is printed.

Exit codes: **0** reproduced exactly (JSON formatting ignored), **1** a replay mismatch, **2** invalid input or unsupported/mismatched environment. A transport/environment failure may prevent exact reproduction; investigate before interpreting a mismatch as malicious.

This command verifies only the v1 **single-decision** report from `python -m arena`, not workflow reports or model-provider authenticity. Source/model labels, latency, usage, provenance and billing remain submitter-supplied metadata. It cannot prove that the raw decision text came from the named model. Use the separate capture record and generation protocol for provenance review. Batch versus independent-request results are not directly comparable model scores.

Only run the trusted reference fixture. Do not submit secrets, private traces, real payment operations or customer records.

## Regression reproduction

The legacy report renderer consumes supplied row data and summary counts. A historical reproduction edited the scripted control's blind pass count to 8 and duplicated one result row; the renderer still generated HTML. The new gate rejects such inconsistencies before invoking MCP. Tests also alter a valid lost-reply outcome and its summary together; the gate re-executes the actual fault and independently returns 3/8 blind outcomes, not the claimed 4/8.

Use `python -m arena.verify` as the explicit review gate before rendering any submitted file; the renderer itself is still a presentation tool for supplied evidence.
