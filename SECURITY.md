# Security and scope

The arena is an educational, isolated test harness. It launches a fixed local
MCP fixture over stdio, creates fresh temporary SQLite databases, and makes
optional model inference requests only to literal IPv4 loopback. It is not a
sandbox, production agent framework, security certification or guarantee of
exactly-once execution for external effects.

Do not provide customer data, real credentials or permission to run production
tools. The synthetic test fixture is the authority for allowed operations, not
the model. Providers and external integrations require their own boundaries.

For security-sensitive reports, do not disclose exploitable details or secrets
in a public issue; use an appropriate private channel or GitHub's security
reporting feature if available. For educational fixture limitations, a minimal
synthetic issue is welcome.
