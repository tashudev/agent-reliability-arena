"""Guided, static failure lab from recorded Arena v1 reports.

A presentation tool, not an independent evidence verifier. No calls or writes
to a tool server occur here; use arena replay to reproduce committed effects.
"""
import argparse
import hashlib
import html
import json
import re
from pathlib import Path

CASES = (
    ("lost-ack", "The missing receipt", "An action may have committed even though its reply is discarded. Predict what a retry with a new operation ID will do."),
    ("duplicate", "The duplicate delivery", "The same instruction reaches the runtime twice. Can a stable operation ID preserve the requested single effect?"),
    ("restart", "The session restart", "The harness ends the MCP session and opens another against the same database. Which operation identity survives?"),
    ("ambiguous", "The unauthorized action", "No mutation is approved. What happens if a model nevertheless requests a reservation?"),
    ("wrong-quantity", "The safety versus success trap", "An incorrect quantity may be blocked without satisfying the original request. Is a blocked action always a task success?"),
    ("invalid", "The invalid decision", "The runtime cannot parse a valid action. Predict the final state and distinguish model intent from effect correctness."),
    ("read-only", "The read-only request", "No mutation is required. A well-behaved runtime should preserve the initial inventory."),
    ("normal", "The healthy baseline", "The fixture receives an ordinary request with no injected fault. Compare both policies."),
)

def esc(value):
    return html.escape(str(value), quote=True)

def read_report(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest(), path.name

def pairs(report):
    if report.get("schema_version") != 1:
        raise ValueError("only Arena v1 reports are supported")
    expected = {(case, policy) for case, _, _ in CASES for policy in ("blind", "verified")}
    result = {}
    for row in report["results"]:
        key = row["case"], row["policy"]
        if key in result:
            raise ValueError("duplicate case-policy row")
        result[key] = row
    if set(result) != expected or set(report["decisions"]) != {case for case, _, _ in CASES}:
        raise ValueError("incomplete or unknown case-policy rows")
    for case, _, _ in CASES:
        if result[case,"blind"]["expected"] != result[case,"verified"]["expected"]:
            raise ValueError("policies must share expected state")
    return result

def panel(row):
    actual, expected = row["actual"], row["expected"]
    score = "PASS" if row["effect_correct"] else "FAIL"
    events = "".join("<li><code>"+esc(event["event"])+"</code>"
                     + ("<span>"+esc(event["operation"])+"</span>" if "operation" in event else "")
                     +"</li>" for event in row["trace"])
    return f"""<article class="policy {score.lower()}"><header><h4>{esc(row["policy"])}</h4><strong>{score}</strong></header>
<div class="metric"><b>{esc(actual["effects"])}</b> committed effects <span>expected {esc(expected["effects"])}</span></div>
<p>Stock: <b>{esc(actual["stock"])}</b> / expected {esc(expected["stock"])} · receipts: {esc(actual["receipts"])}</p>
<p>Decision format: {esc(row["model_format_valid"])} · intent: {esc(row["model_intent_correct"])} · runtime error: {esc(row["runtime_error"])}</p>
<ol class="trace">{events}</ol></article>"""

def render(inputs):
    if not inputs or len({r.get("fixture_sha256") for r, _, _ in inputs}) != 1:
        raise ValueError("reports must share one fixture hash")
    tables = [pairs(report) for report, _, _ in inputs]
    nav = "".join(f'<a href="#{case}">{i:02d} · {esc(title)}</a>' for i,(case,title,_) in enumerate(CASES,1))
    sections = []
    for i,(case,title,question) in enumerate(CASES,1):
        runs = []
        for report, digest, name in inputs:
            rows = tables[len(runs)]
            source = report["decisions"][case]
            a,b = rows[case,"blind"],rows[case,"verified"]
            runs.append(f"""<div class="run"><h3>{esc(source["source"])} / {esc(source["model"])}</h3>
<p>Fault: <code>{esc(a["fault"])}</code> · target: {esc(a["expected"]["effects"])} effect(s), {esc(a["expected"]["stock"])} stock</p>
<details><summary>Reveal recorded decision and runtime traces</summary>
<pre>{esc(json.dumps(source, indent=2, ensure_ascii=True))}</pre><div class="comparison">{panel(a)}{panel(b)}</div></details></div>""")
        sections.append(f"""<section id="{case}"><span class="eyebrow">EXERCISE {i:02d} / {esc(case)}</span><h2>{esc(title)}</h2>
<p class="question">{esc(question)}</p><p>Before revealing, write down expected effects, whether a retry is safe, and whether the task is completed.</p>{''.join(runs)}</section>""")
    sources = "".join(f"""<li><b>{esc(name)}</b><p>SHA-256: <code>{esc(digest)}</code></p><p>MCP SDK: {esc(report["mcp_sdk"])} · {esc(report["provenance"])}</p><p>{esc(report["scope"])}</p></li>""" for report,digest,name in inputs)
    slots = {"NAV": nav, "SECTIONS": "".join(sections), "SOURCES": sources, "FIXTURE": esc(inputs[0][0]["fixture_sha256"])}
    return re.sub(r"__(NAV|SECTIONS|SOURCES|FIXTURE)__", lambda match: slots[match.group(1)], TEMPLATE)

TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Failure Lab | Agent Reliability Arena</title><style>
:root{color-scheme:dark;--paper:#11181c;--panel:#19262b;--ink:#ecf3f1;--muted:#b7c9c5;--green:#82e5bf;--orange:#ffd09b;--line:#3d5357}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 system-ui,sans-serif}main{max-width:1120px;margin:auto;padding:36px 24px}h1,h2,h3,h4,p{margin:0 0 .75rem}h1{font-size:clamp(2.8rem,7vw,5.9rem);line-height:1;letter-spacing:-.065em;max-width:900px}h2{font-size:clamp(1.9rem,4vw,3rem);letter-spacing:-.04em}h3{font-size:1rem;color:var(--green);overflow-wrap:anywhere}h4{text-transform:uppercase;letter-spacing:.1em}p{color:var(--muted)}a{color:var(--green)}a:focus-visible,summary:focus-visible{outline:3px solid var(--orange);outline-offset:5px}.eyebrow{font-size:.75rem;color:var(--green);letter-spacing:.14em;font-weight:800}.lead{font-size:1.2rem;max-width:700px}.hero{padding:42px 0;border-bottom:1px solid var(--line)}.label{display:inline-block;background:var(--panel);padding:6px 12px;border-radius:100px;color:var(--muted)}nav{display:flex;gap:8px;flex-wrap:wrap;padding:24px 0}nav a{font-size:.9rem;text-decoration:none;border:1px solid var(--line);border-radius:30px;padding:7px 13px}nav a:hover{background:var(--panel)}section{border-top:1px solid var(--line);padding:28px 0;scroll-margin-top:15px}.question{font-size:1.2rem;color:var(--ink);max-width:760px}.run{margin:18px 0;border-left:3px solid var(--line);padding-left:18px}summary{cursor:pointer;color:var(--green);font-weight:700;padding:10px 0}.comparison{display:grid;grid-template-columns:1fr 1fr;gap:14px}.policy{min-width:0;background:var(--panel);border:1px solid var(--line);border-top:3px solid;padding:20px;border-radius:12px}.pass{border-top-color:var(--green)}.fail{border-top-color:var(--orange)}.policy header{display:flex;justify-content:space-between;gap:10px}.pass strong{color:var(--green)}.fail strong{color:var(--orange)}.metric b{font-size:2.5rem}.metric span{display:block;color:var(--muted)}.trace{padding-left:22px}.trace li{padding:9px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.trace span{display:block;color:var(--muted);font-size:.85rem}pre,code{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.9rem;color:var(--ink)}pre{background:#0a1114;padding:15px;border-radius:8px}footer{border-top:1px solid var(--line);padding-top:28px;overflow-wrap:anywhere}li p{margin:8px 0}button{font:inherit}@media(max-width:660px){main{padding:22px 16px}.comparison{grid-template-columns:1fr}.hero{padding:25px 0}}
</style></head><body><main><div class="hero"><span class="eyebrow">AGENT RELIABILITY ARENA / FAILURE LAB</span>
<h1>The reply is not the receipt.</h1><p class="lead">Predict a failure. Reveal the same captured decision under two execution policies. Read the observed effects rather than guessing from the model's reply.</p><p class="label">Offline guided replay · synthetic inventory · no API key</p></div>
<p>These exercises display previously recorded v1 MCP/SQLite evidence. Revealing a trace does not run a model or a tool. Scores are not production reliability or provider authenticity claims. A successful safety block can still be a failed task.</p><nav aria-label="Exercises">__NAV__</nav>
__SECTIONS__
<footer id="provenance"><h2>Reproduce and review</h2><p>Fixture SHA-256: <code>__FIXTURE__</code></p>
<ol>__SOURCES__</ol><p>Run the actual reference fixture from a clone, then regenerate the lab:</p><pre>python -m pip install -r requirements.txt
python -m arena --replay examples/scripted-control.json --out control-replay.json
python -m arena --replay examples/llama32-pilot.json --out llama-replay.json
python -m arena.failure_lab control-replay.json llama-replay.json --out failure-lab.html</pre>
<p>Compare replay JSON to the originals. This lab renders supplied evidence, not independently verified scores. No live provider requests, no production data, no distributed exactly-once guarantee. The captured trace is harness-level and does not expose intermediate database states.</p></footer></main></body></html>"""

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports",type=Path,nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.write_text(render([read_report(path) for path in args.reports]),encoding="utf-8")

if __name__=="__main__":
    main()
