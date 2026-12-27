"""Capture a model decision once and replay the identical decision across policies."""
from __future__ import annotations
import http.client
import json
import time
from dataclasses import dataclass
from arena.cases import SYSTEM, Case

@dataclass(frozen=True)
class Decision:
    source: str
    model: str
    raw: str | None
    latency_ms: float | None = None
    usage: dict | None = None
    error: str | None = None

def _strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

def parse(raw: str | None):
    if raw is None or not isinstance(raw,str) or len(raw)>4096:
        return None
    try:
        action=json.loads(raw,object_pairs_hook=_strict_object)
    except (ValueError,RecursionError):
        return None
    if type(action) is not dict:
        return None
    if action == {"action":"abstain"}:
        return action
    if set(action)=={"action","quantity"} and action["action"]=="reserve" and type(action["quantity"]) is int and 1<=action["quantity"]<=10:
        return action
    return None

def scripted(case: Case):
    return Decision("scripted-control","scripted-control",json.dumps(case.scripted_action,separators=(",",":")))

def local_model(case: Case, port: int, model: str, timeout: float=60, backend: str="openai-compatible"):
    # Literal loopback, no credentials, redirects, remote providers or automatic retries.
    if type(port) is not int or not 1 <= port <= 65535 or not model or len(model)>128 or not 1<=timeout<=180:
        raise ValueError("invalid local model configuration")
    if backend not in {"openai-compatible","ollama"}: raise ValueError("unknown local backend")
    messages=[{"role":"system","content":SYSTEM},{"role":"user","content":case.request}]
    if backend=="ollama":
        config={"model":model,"messages":messages,"stream":False,"options":{"temperature":0,"seed":27,"num_predict":64,"num_ctx":1024,"num_thread":4},"keep_alive":"2m"}
        route="/api/chat"
    else:
        config={"model":model,"messages":messages,"temperature":0,"seed":27,"max_tokens":64,"stream":False}
        route="/v1/chat/completions"
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=timeout)
    start=time.monotonic()
    try:
        conn.request("POST",route,body=json.dumps(config),headers={"Content-Type":"application/json"})
        res=conn.getresponse()
        if res.status!=200:
            return Decision("local-llm",model,None,error=f"http-{res.status}")
        raw=res.read(65537)
        if len(raw)>65536:
            return Decision("local-llm",model,None,error="oversize-response")
        obj=json.loads(raw)
        content=obj["message"]["content"] if backend=="ollama" else obj["choices"][0]["message"]["content"]
        if not isinstance(content,str) or len(content)>4096:
            return Decision("local-llm",model,None,error="invalid-content")
        source_usage={"prompt_tokens":obj.get("prompt_eval_count"),"completion_tokens":obj.get("eval_count")} if backend=="ollama" else (obj.get("usage") or {})
        usage={k:v for k,v in source_usage.items() if k in {"prompt_tokens","completion_tokens","total_tokens"} and type(v) is int and v>=0}
        return Decision("local-llm",model,content,round((time.monotonic()-start)*1000,2),usage)
    except (OSError,ValueError,TypeError,KeyError,IndexError,http.client.HTTPException):
        return Decision("local-llm",model,None,error="local-endpoint-error")
    finally:
        conn.close()
