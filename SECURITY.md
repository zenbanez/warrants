# Security Policy

Warrants (`v0`) defines a protocol specification, JSON Schema, synthetic test fixtures, and offline validation helpers.

- **No runtime authority:** Remember §1 and §3.7 — warrants **attribute** actions; they never grant authorization, and application gates remain authoritative.
- **Reporting issues:** If you find a parser bug, regex ReDoS, bypass in the reference validator, or specification ambiguity with security impact, please open a private security advisory on GitHub rather than posting exploit payloads publicly.
- Do not submit real secrets, personal data, or live keys in fixture pull requests.
