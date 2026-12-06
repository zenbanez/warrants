# Warrants

**Atomic JSONL breadcrumbs for AI agent actions.**

> *"Capabilities tell you what an agent can do. Warrants let the next participant check whether the action's lineage makes sense."*

A **warrant** is a small, append-only record emitted after (or alongside) an AI agent action. Instead of a central gatekeeper granting permissions up front, each action leaves behind who acted, what they did, a cryptographic commitment (`content_hash`) to what they acted on, and at most one parent `warrant_id` (`from`). Trust is evaluated later by any reader walking the trail.

---

## Minimal 8-Field Format (`v0`)

```json
{
  "version": "v0",
  "warrant_id": "w_8f3a92e1c4b7",
  "agent": "codex-research-v1",
  "action": "crm.contact.update",
  "target": "contact_01J9XYZ",
  "content_hash": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "from": null,
  "issued_at": "2026-12-06T12:00:00Z"
}
```

For selective disclosure (§7), `target` may be omitted or `null` when `target_commitment` (`sha256:<hex>`) is provided instead.

---

## Core Invariants (`v0`)

1. **One action, one warrant.** Warrants never bundle or mutate after creation.
2. **At most one parent (`from`).** Trails form a DAG (zero or one parent; multiple triggers fan-in via separate crumbs).
3. **Writes never block.** Recording a warrant is non-blocking; reading agents decide whether a trail justifies trusting a downstream step.
4. **Signatures attribute; they do not authorize (§9).** Signed or anchored root commissions (`<ns>.task.commission`) let downstream agents detect prompt-injected directives that arrive without verifiable lineage.
5. **Forward compatible.** `version` is required; readers ignore unrecognized optional fields.

---

## Validation Policy & Schema Alignment (`v0`)

`schema/v0/warrant.schema.json` (Draft 2020-12) and `reference/python/warrants_validator.py` share one validation contract:

- **Optional `null`s:** Only `target`, `target_commitment`, and `from` may be `null`. Optional metadata fields (`risk_class`, `approval_mode`, `context`, `signature`) must be **omitted** when unused; explicit `null` is rejected.
- **Non-blank identifiers:** `warrant_id`, `agent`, non-null `target`, non-null `from`, and `signature.{type,issuer,value}` require at least one non-whitespace character (`\S`).
- **`risk_class` integer semantics:** Follows JSON Schema Draft 2020-12 `type: integer` — finite numbers in `1..5` with zero fractional part (`3` and `3.0` are equivalent in JSON); booleans and fractional floats are rejected.
- **UTC `issued_at` timestamps:** Validated for RFC 3339 UTC `Z` formatting plus real calendar/clock bounds (`0001`–`9999`, `00:00:00`–`23:59:59`, including leap-day checks in the reference validator / `date-time` format checkers).
- **Malformed values fail closed:** Unexpected value types (such as arrays/objects in `approval_mode`) return structured validation errors rather than runtime exceptions.

---

## Repository Contents

| Path | Purpose |
|---|---|
| [spec/v0.3/SPEC.md](spec/v0.3/SPEC.md) | Warrants v0.3 Protocol Specification (normative rules §§1–17) |
| [schema/v0/warrant.schema.json](schema/v0/warrant.schema.json) | JSON Schema (Draft 2020-12) for a v0 warrant record |
| [fixtures/valid/](fixtures/valid/) | Valid minimal, root-commissioned chain, integer-risk, selective disclosure, revocation, and fan-out fixtures |
| [fixtures/invalid/](fixtures/invalid/) | Negative conformance vectors (missing target, null metadata, blank IDs, bad types/ints/hashes/timestamps/versions, cycles, orphans, duplicates) |
| [reference/python/](reference/python/) | Zero-dependency Python 3 **offline structural** validator CLI and Draft 2020-12 parity test suite |

---

## Quickstart (Offline Structural Validation)

> **Scope note:** The Python reference CLI performs **offline structural validation only** (record schema and DAG lineage checks). It does **not** verify cryptographic signatures, resolve `content_hash`/`target_commitment` preimages, or evaluate runtime trust or authorization.

```bash
# Validate valid conformance fixtures (zero external dependencies, Python 3.10+)
python reference/python/warrants_validator.py fixtures/valid/minimal.jsonl fixtures/valid/full-chain.jsonl fixtures/valid/fan-out.jsonl fixtures/valid/integer-risk-class.jsonl

# Run the full specification & schema parity test suite
python -m unittest discover -s reference/python -v
```

---

## Early Implementers

- **ZenOS** (public seed release planned at `https://github.com/zenbanez/zenos`) — constitutional Git House using per-issuer append-only JSONL warrant trails and CI structural checks (`zenos` action namespace).
- **Pulse Messages** (`https://pulsemessages.com`) — agent communication doorway using warrant provenance envelopes.

## License

Licensed under **Apache-2.0** — see [LICENSE](LICENSE) and [NOTICE](NOTICE). Contributions are accepted under the Developer Certificate of Origin (DCO) — see [CONTRIBUTING.md](CONTRIBUTING.md).
