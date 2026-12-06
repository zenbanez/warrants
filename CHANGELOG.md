# Changelog

All notable revisions to the Warrants protocol specification and reference tooling.

## v0.3.0 (Public Draft — December 2026)

- Extracted standalone specification repository (`zenbanez/warrants`) under Apache-2.0.
- Added machine-readable JSON Schema (`schema/v0/warrant.schema.json`, Draft 2020-12) and GitHub Actions conformance workflow (`.github/workflows/ci.yml`).
- Added positive and negative conformance fixtures (`fixtures/valid/`, `fixtures/invalid/`).
- Added zero-dependency Python 3 offline structural validator CLI and conformance suite (`reference/python/`) with Draft 2020-12 parity checks covering optional-null policy, non-blank identifiers, JSON Schema integer semantics, structured handling of malformed `approval_mode` values, and calendar/clock UTC `issued_at` validation.
- Clarified SPEC.md §14 (`zenos` action namespace, launch-safe early-implementer wording) and explicitly scoped CLI output to offline structural validation (not trust, authorization, or signature verification).
- Normative v0.3 additions preserved:
  - §6.1 *Intent as the Root Crumb* (`<namespace>.task.commission` anchor convention).
  - §8.1 *Freshness and the Revocation Discovery Problem* (staleness scales inversely with action irreversibility).
  - §9 prompt-injection lineage rationale (unanchored directives are detectable structural orphans).

## v0.2 (Draft)

- Added §11 *Auditability Properties* mapping the breadcrumb schema to third-party audit workflows.

## v0.1 (Initial Concept)

- Defined minimal 8-field JSON schema, append-only DAG structure, selective disclosure via `target_commitment`, and revocation as counter-crumbs.
