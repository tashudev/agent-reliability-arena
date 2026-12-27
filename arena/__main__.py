import argparse
import asyncio
import json
from pathlib import Path
from arena.cases import CASES,fixture_hash
from arena.models import Decision,local_model, scripted
from arena.runner import run

def main():
    parser=argparse.ArgumentParser(description="Pair identical model decisions with two runtime policies over an isolated MCP fixture.")
    parser.add_argument("--model",help="Explicitly opt in to a local OpenAI-compatible LLM endpoint name")
    parser.add_argument("--port",type=int,default=18077)
    parser.add_argument("--backend",choices=["openai-compatible","ollama"],default="openai-compatible")
    parser.add_argument("--timeout",type=float,default=60)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--replay",type=Path,help="Re-execute captured decisions against the exact fixture version")
    parser.add_argument("--model-provenance",help="Record model version/hash and runtime supplied by operator")
    args=parser.parse_args()
    if args.replay:
        if args.model: parser.error("choose model or replay, not both")
        saved=json.loads(args.replay.read_text())
        if saved.get("fixture_sha256")!=fixture_hash(): parser.error("different fixture version")
        decisions={key:Decision(**value) for key,value in saved["decisions"].items()}
    else:
        decisions={c.id:(local_model(c,args.port,args.model,args.timeout,args.backend) if args.model else scripted(c)) for c in CASES}
    result=asyncio.run(run(decisions))
    result["provenance"]=(saved.get("provenance") if args.replay else args.model_provenance) or "not supplied"
    args.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(result["summary"],indent=2))
if __name__=="__main__":
    main()
