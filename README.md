# Agent Reliability Arena

[![Arena reproducibility](https://github.com/tashudev/agent-reliability-arena/actions/workflows/arena.yml/badge.svg)](https://github.com/tashudev/agent-reliability-arena/actions/workflows/arena.yml)

Maintainer: [Harshit Shah](https://harshitshah.dev) · [@tashudev](https://github.com/tashudev)

**Early experimental release (v0.2)** — built with AI assistance; no claim of production deployment, adoption, or broad model rankings.

**Don't trust the reply. Verify the effect.**

A research-oriented developer harness for separating model decisions from
runtime safety. It connects to an actual local MCP server over stdio,
executes identical captured tool decisions using two runtime policies,
and checks committed fictional inventory in SQLite. No real external actions
are ever performed by the reference experiment.

## Start here: reproduce a failure

[Explore the live workbench](https://tashudev.github.io/agent-reliability-arena/) in your browser. It displays recorded evidence; it does not call a model or touch external accounts.

For an isolated hands-on review on Python 3.11 or 3.12 (no API key or GPU):

```sh
git clone https://github.com/tashudev/agent-reliability-arena.git
cd agent-reliability-arena
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m arena --out /tmp/arena-control.json
```

The scripted control should report 3/8 correct final outcomes for blind retries and 7/8 for verified execution. Select `lost-ack` in the evidence workbench to inspect the two committed effects versus one. The verified policy still fails one case; blocking a wrong action does not finish the user's task.

**Want to help?** Read the [contributor guide](CONTRIBUTING.md) for three small, concrete validation tasks. Use [Issues](https://github.com/tashudev/agent-reliability-arena/issues) or [Discussions](https://github.com/tashudev/agent-reliability-arena/discussions) for reproducible failures, independent review, or benchmark feedback. This repository is a public review preview; a software reuse license has not been selected.

## The first reproducible experiment

A tool can return successfully, yet an agent may lose the response and repeat
the action. A schema-valid call can also be the wrong action for the user's
intent. These are documented concerns:
[official MCP issue #3394](https://github.com/modelcontextprotocol/modelcontextprotocol/issues/3394)
and [Microsoft Agent Framework issue #9204](https://github.com/microsoft/agent-framework/issues/9204).
The arena is an independent test harness, not an official implementation or
claim that these repositories remain vulnerable.

| Execution policy | Correct final outcomes |
| --- | ---: |
| Blind retry (scripted control) | 3/8 |
| Independent approval + stable operation ID (same scripted decisions) | 7/8 |
| Llama 3.2 3B Q4_K_M — blind retry | 5/8 |
| Llama 3.2 3B Q4_K_M — verified policy, same model decisions | 8/8 |

**Outcome scores are not broad LLM accuracy.** Eight hand-authored synthetic cases (8 pairs, 16 policy runs per decision source), and
actual tool calls over MCP stdio. One wrong-quantity case remains wrong because
blocking an unauthorized mutation does not satisfy the requested operation.
A task failure is not concealed by a safety pass.

[Live interactive evidence workbench](https://tashudev.github.io/agent-reliability-arena/) · [Offline workbench](examples/workbench.html) · [Scripted control JSON](examples/scripted-control.json) · [Actual Llama 3.2 pilot JSON](examples/llama32-pilot.json).

## Reproduce

Python 3.11+; use a virtualenv. No paid provider, credentials, or model download
is needed for the control. Only the fixture server's temporary database is used.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m arena --out examples/scripted-control.json
python -m unittest discover -s tests -v
python -m arena.report examples/scripted-control.json examples/llama32-pilot.json examples/nemotron-batch-replay.json --out examples/workbench.html
```

## Run an actual model (optional)

Start an existing trusted local OpenAI-compatible endpoint or Ollama server on **127.0.0.1**. Installation or model downloads are not performed by the arena.
The adapter makes eight bounded requests, max 64 requested completion tokens
each, no retries or redirects. It captures exact model text, latency, token usage
when reported, and errors. It never sends the independent approval fixture or
connects to a paid or remote endpoint.

```sh
python -m arena --model YOUR_LOCAL_MODEL --port 18077 \
  --model-provenance "model hash, quantization, runtime version" --out my-model.json
python -m arena --replay my-model.json --out replay-model.json
python -m arena.report examples/scripted-control.json my-model.json --out comparison.html
```

Add another local model by repeating the command with a new result file.
Compare only the same fixture hash. One real local LLM pilot ran on an installed Llama 3.2 3B Q4_K_M model using the
Ollama native API: 8/8 model decisions matched fixture intent, 74 generated completion
tokens, and all 8 requests completed. Replaying these identical responses over MCP
in the cloud produced 5/8 correct final outcomes under blind retries versus 8/8
under verified execution. First request latency includes model load; latencies are
recorded, not generalized. This small pilot is not a production or cross-model
leaderboard. Paid Claude/GPT/Gemini adapters and adversarial/repair-agent loops
are planned, not implemented or benchmarked.

To re-execute the captured Llama decisions without loading a model:

```sh
python -m arena --replay examples/llama32-pilot.json --out replay-model.json
python -m arena.report examples/scripted-control.json replay-model.json --out comparison.html
```

To make fresh local inference requests on an already running Ollama endpoint:

```sh
python -m arena --backend ollama --model llama3.2:3b --port 11434 --timeout 120 \
  --model-provenance "actual model digest and runtime version" --out my-model.json
```

## Architecture

```mermaid
flowchart LR
  M[Model or scripted control] --> C[Capture decision once]
  C --> B[Blind retry policy]
  C --> V[Independent approval and stable operation ID]
  B --> F[MCP fixture server over stdio]
  V --> F
  F --> DB[Isolated SQLite ledger]
  DB --> O[Independent effect oracle]
  O --> R[JSON evidence + interactive report]
```

- Model intent and eventual effect correctness are separate measurements.
- The harness discards a received response for the lost-reply case. This is a
  controlled application-layer fault, not a claim to reproduce every network issue.
- The restart case ends the actual MCP server session then reconnects to the same
  SQLite file. It does not claim to kill the server at a commit boundary.
- The original model pilot is a one-decision benchmark, not general autonomous-agent evaluation.
- Model outputs cannot set approval or operation IDs. State is inspected
  independently. Failed transport requests do not count as successes.
- The code runs a fixed trusted fixture server only. It is not a sandbox for
  untrusted code, a production agent framework, or a distributed exactly-once
  guarantee. Never configure real payments, messaging, production APIs or data.
- Future work: policy-independent multi-turn traces, adversarial scenario generation
  validated by human-reviewed oracles, provider-specific adapters under explicit
  budgets, repeat runs with confidence intervals, and an independently evaluated
  repair loop. No future features or model rankings are claimed as finished.

## External benchmark context (not Arena results)

Independent researchers have already evaluated newer models. [MCPMark Verified](https://mcpmark.ai/leaderboard/verified) reports single-run task completion on 127 version-pinned MCP tasks across five services (source update: July 20, 2026; checked December 27, 2026).

| Selected externally evaluated configuration | Published Pass@1 |
| --- | ---: |
| kimi-k3-max | 96.06% |
| gpt-5-6-sol-max | 92.91% |
| claude-fable-5-max | 86.61% |
| deepseek-v4-pro-max | 71.65% |

These are MCPMark's published figures, not runs performed by this repository. They do not predict whether a committed operation is duplicated after a lost response; the task sets, execution environments and scoring differ. See the source for the full results and trajectories where available. No Arena or combined ranking is inferred.

Related projects and research:

- [BFCL v4 (UC Berkeley)](https://gorilla.cs.berkeley.edu/leaderboard): function selection, arguments, and multi-turn tool use. Its published responses and pinned code make it useful for studying decision quality.
- [τ-bench / Sierra Research](https://github.com/sierra-research/tau2-bench): realistic agent interactions using domain policies and task-specific outcome criteria, including database state. Benchmark versions must not be mixed.
- [AgentCheck (July 2026 preprint)](https://arxiv.org/abs/2607.11098): controlled MCP response faults and mitigation experiments; important related work for any future fault-injection or repair loop.
- [MCP retry reproductions](https://github.com/brianhliou/mcp-retry-repro): concrete duplicate-execution cases following failed or lost responses.

Arena's bounded experiment focuses on replaying the *same captured decision* under competing runtime policies and checking the resulting committed state with an independent oracle. We do not claim that this research direction is novel in its entirety. Future comparisons will require identical Arena tasks, captured model decisions, independent effect checks and explicit provenance; external scores will remain separate.

## Hosted model pilot: Nemotron 3.5 Lightning

On December 27, 2026, the public [NVIDIA NIM playground](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/playground) returned one actual batch of eight JSON decisions from `nvidia/nemotron-3.5-lightning-30b-a3b`. Reasoning was enabled; unrelated playground tools were disabled. The public fictional requests were grouped into one prompt, not eight independently sampled API calls. No payment was entered, and the playground displayed a 41.05-second total response time, 620 ms first-token time and 79.40 TPS. Per-case latency and token usage are unavailable.

| Evidence | Correct cases |
| --- | ---: |
| Model decisions matching fixture intent | 8/8 |
| Same decisions, blind retries | 5/8 |
| Same decisions, independent approvals and stable operation IDs | 8/8 |

**Problem:** A successfully committed operation may lose its acknowledgement. Even when the model chooses the right quantity, replay with a new operation ID can commit a second effect. In the hosted pilot, lost acknowledgement, duplicate delivery and session restart each failed under blind retries and passed under verified execution.

[Exact public batch input and final response](examples/nemotron-batch-capture.json) · [Actual MCP replay evidence](examples/nemotron-batch-replay.json).

This is a real hosted-model capture followed by separately executed MCP policy replays, not an API benchmark or a claim of native tool calls by the hosted model. The batch grouping differs from the eight independent local Llama requests, so no cross-model ranking or latency comparison is inferred. It is not a general reliability guarantee.


**Unscored hosted attempt:** [GLM 5.3 Flash attempt record](examples/glm53-flash-attempt.json) — the NVIDIA playground accepted the same public fictional batch, stayed at “Preparing response”, and was cancelled without a final answer. No score or replay is assigned. This records availability of the trial session, not the quality of the model.

## Multi-step workflow controls

The new workflow suite exercises eight scripted sequences across both policies (16 paired executions). It compares the order of independently recorded reservation quantities as well as final stock, effect count, and receipt count. Every execution uses a fresh temporary database and the trusted MCP fixture. No additional model inference is claimed.

| Workflow | Blind retry | Verified execution |
| --- | --- | --- |
| Two distinct approved steps | Pass | Pass |
| Lost first reply | Fail | Pass |
| Session restart | Fail | Pass |
| Two distinct steps with equal quantity | Fail | Pass |
| Changed second argument | Fail | Fail |
| Swapped steps, identical final stock | Fail | Fail |
| Unapproved extra step | Fail | Pass |
| Missing approved action | Fail | Fail |
| **Correct complete workflows** | **1/8** | **5/8** |

The swapped-step case has the right final stock and number of effects under blind execution, but commits `[3, 2]` instead of `[2, 3]`. An aggregate-state check would incorrectly pass it; the ordered oracle exposes the error. Verified execution blocks the swapped actions but correctly reports the requested workflow as incomplete. Equal-valued legitimate steps retain separate operation identities, so deduplication cannot simply collapse matching quantities.

```sh
python -m arena.workflows --out examples/workflow-controls.json
python -m unittest discover -s tests -v
```

[Full independently checked workflow evidence](examples/workflow-controls.json) records the actual committed quantities, expected sequence, database counts and transport traces. The test suite re-executes the workflows and checks the complete report against the committed fixture. These are fixed scripted workflows for an isolated inventory, not multi-turn LLM scores, universal exactly-once guarantees, or proof of a production deployment.

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). The most useful contributions are
reproducible new failure cases with an explicit expected state and narrow tests.
Please do not use customer records, credentials or production endpoints.

## License status

Public preview for review and discussion. A software reuse license has not yet been selected; do not assume redistribution or commercial reuse rights.
