"""Render an offline dashboard. No remote scripts, no synthetic claims."""
import argparse
import html
import json
from pathlib import Path

TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Agent Reliability Arena</title><style>
:root{color-scheme:dark;--bg:#101317;--surface:#181c22;--line:#343b45;--text:#f3f4f5;--muted:#a9b2bd;--mint:#71eab7;--orange:#f0ae79}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 system-ui,sans-serif}main{max-width:1100px;margin:auto;padding:50px 24px}header{border-bottom:1px solid var(--line);padding-bottom:26px}.eyebrow{letter-spacing:.15em;font-size:11px;color:var(--mint);font-weight:700}h1{font-size:clamp(42px,7.5vw,88px);line-height:1;letter-spacing:-.065em;margin:14px 0 18px;max-width:930px}h2{margin:0 0 12px;letter-spacing:-.03em}p,small{color:var(--muted)}.tag{display:inline-block;font-size:12px;border:1px solid var(--line);border-radius:4px;padding:4px 9px;color:var(--muted);margin-right:6px}.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin:24px 0}.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:22px}.big{font-size:47px;font-weight:750;letter-spacing:-.06em;line-height:1.15}.bar{background:#30343a;height:8px;border-radius:10px;overflow:hidden;margin:16px 0}.bar i{display:block;height:100%;background:var(--mint);border-radius:10px}.card:first-child .bar i{background:var(--orange)}.section{margin-top:30px}.table-wrap{overflow:auto;border:1px solid var(--line);border-radius:12px;background:var(--surface)}table{width:100%;border-collapse:collapse;text-align:left;min-width:580px}td,th{padding:12px 14px;border-bottom:1px solid var(--line);font-size:14px}th{font-size:12px;color:var(--muted)}tr:last-child td{border:0}.pass{color:var(--mint)}.fail{color:var(--orange)}button,select{background:var(--surface);border:1px solid var(--line);color:var(--text);padding:10px 15px;border-radius:7px;font:inherit;cursor:pointer}button:hover{border-color:var(--mint)}.trace{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px}.trace .card{padding:15px}pre{font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere;color:#c2cfdd}code{color:#b9e4d2}footer{margin-top:35px;border-top:1px solid var(--line);padding-top:16px}a{color:var(--mint)}@media(max-width:650px){main{padding:24px 16px}.cards,.trace{grid-template-columns:1fr}h1{font-size:49px}}
</style></head><body><main><header><div class="eyebrow">AGENT RELIABILITY ARENA / EVIDENCE WORKBENCH</div><h1>Don't trust the reply.<br>Verify the effect.</h1><p>Same decisions. Same cases. Two execution policies. An independent SQLite oracle checks what actually happened over a real MCP stdio connection.</p><div><span class="tag" id="source"></span><span class="tag">Isolated synthetic inventory</span><span class="tag" id="sdk"></span></div></header>
<label for="run">Evidence run </label><select id="run"></select><p id="provenance"></p><div id="cards" class="cards"></div>
<section class="section"><h2>Eight controlled cases</h2><p>Count is the committed effect, not a model self-report. Select a case to inspect its timeline.</p><div class="table-wrap"><table><thead><tr><th>Case</th><th>Model intent</th><th>Blind retry</th><th>Verified policy</th><th>Expected effects</th></tr></thead><tbody id="table"></tbody></table></div></section>
<section class="section"><h2>Inspect evidence</h2><label for="case">Scenario </label><select id="case"></select><div class="trace" id="trace"></div><details><summary>Captured model/control decision</summary><pre id="decision"></pre></details></section>
<footer><p>Control results are not LLM scores, production reliability guarantees or customer usage. Hosted batch captures and independent per-case model calls are different protocols; do not rank them together. Endpoint-based model runs require a trusted local server. Failures remain in the report; a missing model result is never a pass.</p><p><code>python -m arena --out examples/scripted-control.json</code></p></footer></main><script type="application/json" id="data">__REPORT__</script><script>
const runs=JSON.parse(document.getElementById('data').textContent), get=id=>document.getElementById(id), el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n};
function opt(select,val,label){const o=el('option',label);o.value=val;select.append(o)}
runs.forEach((r,i)=>{const d=Object.values(r.decisions)[0];opt(get('run'),String(i),d.source+' / '+d.model)});
function state(r){return (r.effect_correct?'PASS':'FAIL')+' · '+r.actual.effects+' effect'+(r.actual.effects===1?'':'s')}
function cell(row,text,cls){const n=el('td',text);if(cls)n.className=cls;row.append(n)}
function update(){const r=runs[+get('run').value];get('source').textContent=Object.values(r.decisions)[0].source;get('sdk').textContent='MCP SDK '+r.mcp_sdk;get('provenance').textContent=r.provenance||'No provenance supplied';get('cards').replaceChildren();get('table').replaceChildren();get('case').replaceChildren();
for(const p of ['blind','verified']){const s=r.summary[p],c=el('div');c.className='card';c.append(el('small',p==='blind'?'BLIND RETRY':'VERIFIED EXECUTION'),el('div',s.passed_effect_oracle+' / '+s.trials));c.lastChild.className='big';const b=el('div');b.className='bar';const i=el('i');i.style.width=100*s.passed_effect_oracle/s.trials+'%';b.append(i);c.append(b,el('p','Correct final state across all cases'));get('cards').append(c)}
for(const a of r.results.filter(x=>x.policy==='blind')){const b=r.results.find(x=>x.case===a.case&&x.policy==='verified'),tr=el('tr'), td=el('td'),btn=el('button',a.case);btn.onclick=()=>{get('case').value=a.case;trace()};td.append(btn);tr.append(td);cell(tr,a.model_intent_correct?'Correct':'Incorrect',a.model_intent_correct?'pass':'fail');cell(tr,state(a),a.effect_correct?'pass':'fail');cell(tr,state(b),b.effect_correct?'pass':'fail');cell(tr,String(a.expected.effects));get('table').append(tr);opt(get('case'),a.case,a.case)}trace()}
function trace(){const r=runs[+get('run').value],id=get('case').value;get('trace').replaceChildren();for(const p of ['blind','verified']){const row=r.results.find(x=>x.case===id&&x.policy===p),c=el('div');c.className='card';c.append(el('h3',p),el('p',state(row)),el('pre',JSON.stringify({expected:row.expected,actual:row.actual,trace:row.trace,error:row.runtime_error},null,2)));get('trace').append(c)}get('decision').textContent=JSON.stringify(r.decisions[id],null,2)}
get('run').onchange=update;get('case').onchange=trace;update();
</script></body></html>"""

def render(reports):
    payload=json.dumps(reports,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return TEMPLATE.replace("__REPORT__",payload)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("reports",type=Path,nargs="+")
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    reports=[json.loads(x.read_text()) for x in args.reports]
    if any(x.get("schema_version")!=1 for x in reports):raise ValueError("unknown schema")
    if len({x.get("fixture_sha256") for x in reports})!=1:raise ValueError("cannot compare different fixture versions")
    args.out.write_text(render(reports),encoding="utf-8")
if __name__=="__main__":
    main()
