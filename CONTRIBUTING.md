# Contributing to Agent Reliability Arena

Start with a minimal isolated failure case. Describe the expected action or
abstention, the exact fault schedule, the trusted expected final state, and
what regression would falsify it. Add a test that fails with a broken safeguard.

For a model result, include the model version/hash, runtime, generation settings,
fixture hash, all attempted trials (including errors), and reproducible command.
Never submit credentials, customer data, or production tool traces.
Do not treat one small synthetic fixture as an industry-wide ranking.

Before a review:
- Run the unit and real MCP integration tests.
- Regenerate the control evidence and dashboard, or clearly document why the
  evidence belongs to a new fixture version.
- Keep changes narrow; preserve the independent oracle.
- Document limitations and AI-assisted code where applicable.

Proposing an idea or reporting a failure does not require sharing private code.
