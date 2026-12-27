# Contributing to Agent Reliability Arena

We welcome constructive technical review, reproducible bug reports and model evidence. Arena is a public experimental preview; no software reuse license has been selected. Do not assume commercial reuse or redistribution rights. Discuss proposed code contributions with the maintainer first.

## The first ten minutes

1. Open the [evidence workbench](https://tashudev.github.io/agent-reliability-arena/) and inspect `lost-ack`.
2. Run the [README quickstart](README.md#start-here-reproduce-a-failure) in a fresh Python 3.11 or 3.12 environment. The scripted fixture needs neither GPU nor API key.
3. Compare the verified and blind policies. If an expected effect or failure differs, submit a reproducible report, including the exact command, fixture hash and observed result.

## Three concrete areas for independent validation

These are proposed contributions, not claimed defects or finished features.

| Project area | What to try | Definition of done |
| --- | --- | --- |
| Concurrency | Two independent clients race the same logical reservation identity in an isolated database. | A deterministic test verifies one committed effect; it observes both client outcomes. Include a conflicting-payload negative case. |
| Workflow oracle | Add a fixture that fails if a step is skipped or incorrectly reordered even when aggregate state matches. | Expected ordered state is independent of the model; blind and protected policies are scored against it. |
| Model evidence | Capture a model with the same fixture, pinned identity and documented prompt protocol. | Include exact final response(s), errors, generation settings, model/provider version if exposed, reproducible replay, and reported cost/usage if available. Never invent missing values. |

Start with a minimal isolated failure case. Describe the expected action or abstention, the fault schedule, expected final state, and what regression would falsify it. Add a test that fails when the relevant safeguard is broken.

For model results, distinguish a single batch prompt from independent requests. Do not put scores from unrelated benchmarks into Arena's own table. Never submit credentials, customer data, production tool traces or hidden reasoning.

## Before review

- Run `python -m unittest discover -s tests -v`.
- Regenerate only the evidence that belongs to the changed fixture. Note differences in protocol, model provenance or fixture version.
- Keep changes narrow; preserve the independent oracle. Explain known failures and limitations.
- Document AI-assisted implementation where applicable. Be ready to explain the change.

Use [Issues](https://github.com/tashudev/agent-reliability-arena/issues) for reproducible bugs or proposals, and [Discussions](https://github.com/tashudev/agent-reliability-arena/discussions) for research questions and feedback.
