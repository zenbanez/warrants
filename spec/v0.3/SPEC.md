# Warrants — Protocol Specification v0

**Version:** 0.3 (Public Draft)
**Last Updated:** December 2026
**Author:** Zen Banez (drafted with Claude)
**License:** Apache-2.0
**Status:** Public draft specification — open for community review, JSON Schema validation, and early implementation ahead of `v1.0`.

**v0.3 revision note:** Three substantive additions originating from adversarial-scenario analysis of the breadcrumb model: §6.1 (new) establishes the *intent-as-root-crumb* convention, giving trail coherence evaluation a verifiable anchor without any schema change. §8.1 (new) names the *revocation discovery problem* and the *freshness scales with action irreversibility* reading convention, upgrading what was previously a nonce footnote (open question 6) into the protocol's most consequential open deployment question. §9 (amended) adds the injection-lineage rationale for signatures: the strongest argument for signing crumbs is not attribution for its own sake but that *instructions arriving without verifiable lineage become the detectable anomaly*. The schema itself remains unchanged from v0.2; all technical additions are conventions and rationale, exercisable by v0 readers and writers today.

**v0.2 revision note:** Added §11 (Auditability Properties) reflecting the discovery that the breadcrumb model produces audit-friendly properties almost incidentally. The schema itself is unchanged; the new section makes explicit what was always structurally true.

---

## 1. What Warrants Are (and Are Not)

A **warrant** is a small, atomic record left behind after an AI agent takes an action. It captures *who acted, what they did, what they committed to, and what came before* — and then it gets out of the way.

Warrants are deliberately:

- **Fast.** No central authority to consult, no policy engine to invoke, no blocking verification handshake.
- **Atomic.** One action → one warrant. No nesting. No accumulating state inside a single record.
- **Non-blocking.** Writing a warrant never gates the action it describes. The action happens; the warrant is the trail.
- **Not a source of truth.** The system of record lives elsewhere — in the application's database, the conversation history, the CRM, the audit log. Warrants are context, not canonical state.

Warrants are explicitly **not**:

- Auth tokens. They don't grant permission to act; they document that action occurred.
- Cryptographic proofs of authorization. The signature attributes the warrant to its issuer; it does not authorize anything.
- A replacement for application-layer authorization. A system still decides whether to permit an action; the warrant only records that the decision was made.
- A central registry. There is no canonical warrant database. Warrants live wherever their issuers choose to store them, retrievable by reading agents through whatever transport applies.

The phrase that captures it: **crumbs left along the way**. A warrant is a breadcrumb. The path itself — the meaning, the trust, the judgment about whether the trail makes sense — is reconstructed by whoever reads it.

---

## 2. Why This Shape

The dominant mental model for agent permission protocols is the **gatekeeper model**: a verifier checks credentials, evaluates scopes, and grants or denies access. OAuth, JWT, and Verifiable Credentials all live in this world. They're powerful, well-studied, and the wrong tool for AI agent action trails.

The gatekeeper model assumes:
1. There's a central authority that knows the rules
2. The act of checking is the moment of trust
3. Authorization is binary (granted or denied)
4. Trust is enforced from above

The Warrants model assumes:
1. Trust is **emergent**, computed from cumulative observation
2. The act of leaving a record is the contribution; the trust evaluation happens later, somewhere else
3. Trust is **graded** and contextual, not binary
4. Trust is constructed from below, by intelligent agents reasoning over trails

This second model is closer to how humans actually trust each other. We don't trust people because their certificates checked out. We trust them because their behavior has been consistent across observers, over time, in ways that cohere with our expectations of competent and good-faith actors. A warrant is the protocol-layer expression of "I was here; this is what I did; here's what came before." The intelligence that turns those breadcrumbs into trust is the responsibility of the reading agent, not the protocol.

This puts Warrants in conceptual lineage with Web of Trust, decentralized reputation systems, and graph-based trust models like TrustGNN — applied specifically to AI agent action provenance.

---

## 3. Design Principles

These are the v0 invariants. Implementations that violate any of these may be Warrant-shaped but are not Warrants.

1. **One action, one warrant.** Warrants do not bundle. Each is atomic.
2. **At most one parent.** A warrant has zero or one `from` references. Trails form a directed acyclic graph (DAG), not a tree or a mesh.
3. **Writes never block.** A warrant write must not be on the critical path of the action it documents.
4. **The warrant is not the action's source of truth.** Application data is canonical; the warrant is the trail.
5. **The reading agent does the trust work.** The protocol layer does not compute or enforce trust scores.
6. **Selective disclosure is supported.** Sensitive fields may be replaced by cryptographic commitments without breaking the protocol.
7. **Signatures attribute, not authorize.** A signed warrant proves who left the crumb. It does not prove the action was authorized.
8. **Forward compatibility is required.** Every warrant carries a version field. Readers ignore fields they don't recognize.

---

## 4. The v0 Schema

A warrant is a JSON object. The wire format is **snake_case**; language bindings may adapt as needed.

### 4.1 Minimal Required Schema

```json
{
  "version": "v0",
  "warrant_id": "w_8f3a92e1c4b7",
  "agent": "tenant-langchain-v2",
  "action": "pulse.message.send",
  "target": "conv_abc123",
  "content_hash": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "from": "w_prior_warrant_id",
  "issued_at": "2026-05-20T11:58:42Z"
}
```

Eight fields. That's the floor.

### 4.2 Full v0 Schema with Optional Fields

```json
{
  "version": "v0",
  "warrant_id": "w_8f3a92e1c4b7",
  "agent": "tenant-langchain-v2",
  "action": "pulse.message.send",
  "target": "conv_abc123",
  "target_commitment": null,
  "content_hash": "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "from": "w_prior_warrant_id",
  "issued_at": "2026-05-20T11:58:42Z",
  "risk_class": 3,
  "approval_mode": "auto",
  "context": {
    "tenant_id": "tenant_xyz789",
    "session_id": "sess_abc",
    "channel": "pulse-widget"
  },
  "signature": {
    "type": "ed25519",
    "issuer": "did:pulse:tenant_xyz789",
    "value": "z3JdQ..."
  }
}
```

Fields beyond the minimum are **enrichment**. They help reading agents reason better but no warrant *requires* them to be present.

---

## 5. Field Reference

### `version` (required)
String. The schema version this warrant conforms to. `"v0"` for this specification. Readers must check this field first and ignore unknown fields if the major version matches.

### `warrant_id` (required)
String. A unique identifier for this warrant. Format is implementation-defined but should be globally unique within the issuer's namespace. Recommended: short prefix + random suffix (e.g., `w_` + 12-char base62).

### `agent` (required)
String. The identifier of the AI agent that took the action. In v0 this is a free-form string — the convention is `<source>-<purpose>-<version>` (e.g., `tenant-langchain-v2`, `claude-project-support-v1`). In v1 this field may accept DIDs for cryptographically verifiable identity. v0 readers must treat the string as identity-by-convention, not by proof.

### `action` (required)
String. The action that was taken. **Namespaced** using dot-separated reverse-domain or vendor-prefix style:

- `pulse.message.send` — sending a message via Pulse
- `pulse.message.transition` — transitioning a conversation status
- `email.outbound.send` — generic email send
- `crm.contact.update` — generic CRM update
- `<vendor>.<service>.<verb>` — vendor-prefixed namespace

Implementers claim a namespace by being first to publish action definitions under their prefix. There is no central registry in v0; the open-source community will likely converge on common patterns over time. Reading agents should treat unknown actions as opaque but log them.

### `target` (optional if `target_commitment` is present; required otherwise)
String. What the action operated on — a conversation ID, an email address, a record ID, a URL, etc. Free-form, but conventionally identifier-like.

### `target_commitment` (optional if `target` is present; required otherwise)
String. A cryptographic commitment to the target, when the plaintext target is sensitive. Format: `sha256:<hex>` of a canonical encoding of the target plus a salt known to the issuer. Allows a reading agent that already knows a candidate target to verify the match without learning unknown targets. See §7 for selective disclosure patterns.

### `content_hash` (required)
String. The hash of the content this warrant commits to. Format: `sha256:<hex>` (lowercase hex). The content itself is not in the warrant — it lives wherever the application stores it. The hash binds the warrant to specific content, preventing bait-and-switch where a warrant authorized for one payload is reused for another.

### `from` (optional)
String. The `warrant_id` of the prior warrant this action was prompted by. **Zero or one**. Multiple parents are forbidden by §3 principle 2. If an action was triggered by external input (not by a prior warrant), this field is absent or null.

### `issued_at` (required)
String. ISO 8601 timestamp (UTC, with `Z` suffix) of when the warrant was created. Should be as close to the action's commit time as the implementation permits.

### `risk_class` (optional)
Integer 1-5. Advisory classification of the action's risk profile, where 1 is highest risk and 5 is lowest. This is **advisory metadata** — it informs the reading agent's trust evaluation but does not gate anything. The classification scheme should be documented by the issuer; convergence on shared schemes is a community concern.

### `approval_mode` (optional)
String enum. Labels how the action was approved at decision time. v0 values:
- `auto` — automatically permitted by issuer's internal policy
- `human` — explicitly approved by a human operator
- `pre_authorized` — covered by a standing authorization rule
- `unknown` — issuer didn't track approval mode

Reading agents may weight warrants differently based on this label.

### `context` (optional)
Object. Free-form contextual fields. Common subfields:
- `tenant_id` — the tenant whose data was operated on (Pulse-specific but generally useful)
- `session_id` — session-level context
- `channel` — origin channel (pulse-widget, slack, email, etc.)
- Implementer-specific fields are permitted; readers ignore unknown keys

### `signature` (optional in v0; recommended for cross-issuer trails)
Object. Cryptographic attribution. v0 supports Ed25519 by default:
- `type`: signature suite name (`ed25519` for v0)
- `issuer`: identifier of the signing key holder (free-form string or DID)
- `value`: the signature itself, encoded as multibase or hex

The signature is computed over a canonical JSON serialization of all warrant fields except `signature` itself. The exact canonicalization rules are deferred to a companion document (`warrants-canonicalization.md`).

A warrant without a signature is still a valid warrant — it just carries weaker attribution claims. Reading agents may weight signed warrants higher than unsigned ones.

---

## 6. The Trail Structure

Warrants form a DAG via their `from` references. Each warrant points to at most one parent. Multiple warrants may share the same parent (fan-out). No warrant points to a descendant of itself (no cycles).

Example trail (three warrants from a chain):

```
W1 (from: null)                 ← visitor message arrives, classifier emits W1
   │
   ├──→ W2 (from: W1)            ← agent reads W1, decides to respond, emits W2
   │
   └──→ W3 (from: W1)            ← human operator also reviewed W1, emits W3
```

W2 and W3 both reference W1. They do not reference each other. Each captures one decision point. Reading agents can walk backwards from any warrant to its root, and forwards from any warrant to all known children.

The DAG property keeps trail-walking tractable: linear in the depth of the chain, no exponential blowup. It also keeps the reading model simple: each warrant means "I did this in response to that," and that's the only causal claim it makes.

If a chain has *multiple* causal triggers (e.g., agent reviewed three prior warrants before deciding), the agent emits three warrants of its own — one per causal link — rather than a single warrant with multiple parents. Causation is modeled by fan-in, not by multi-parent records.

### 6.1 Intent as the Root Crumb (convention)

Section 8 asks reading agents to judge whether a trail "tells a sensible story." A story is only sensible *relative to a purpose*, and v0.2 gave that purpose no home: nothing in the schema records what the trail was commissioned to accomplish.

Rather than adding an `intent` field — which would push semantic state into individual records, against the atomicity principle — v0.3 establishes a **trail convention**:

> The first warrant of a commissioned trail (`from: null`) SHOULD record the act of commissioning itself, using an action of the form `<namespace>.task.commission`, with `content_hash` committing to an intent document stored at the application layer.

Example root crumb:

```json
{
  "version": "v0",
  "warrant_id": "w_root_4c1d9a",
  "agent": "user-zen-direct",
  "action": "pulse.task.commission",
  "target": "task_research_trust_models",
  "content_hash": "sha256:<hash of the intent document>",
  "from": null,
  "issued_at": "2026-07-03T09:00:00Z",
  "approval_mode": "human"
}
```

Properties this buys, at zero schema cost:

- **A verifiable coherence anchor.** Every downstream warrant in the trail walks back to a root whose content hash binds it to the original commission. "Does this action serve the intent?" becomes a question with a checkable referent, not a vibe.
- **Drift becomes measurable.** Semantic drift — gradual scope expansion, sudden pivot, injected redirection — is now *distance from the root crumb*, evaluable by any reading agent, including the acting agent reading its own trail mid-task.
- **The commissioning principal is in the trail.** The root crumb's `agent` and `approval_mode` record who set the work in motion and how — the delegation origin that gatekeeper systems capture in credentials and then discard.
- **Injection asymmetry.** An instruction injected into processed data cannot retroactively insert itself as the trail's root. Its directives are, structurally, orphans (see §9).

The intent document itself lives at the application layer, like all content. A recommended minimal shape (statement of purpose, in-scope domain, out-of-scope actions, commissioning principal) will ship as guidance with `@warrants/trail-reader`, not as protocol.

This is a SHOULD, not a MUST. Trails without root commissions remain valid warrants; reading agents may simply weight anchored trails higher — consistent with how unsigned warrants are treated in §9.

---

## 7. Selective Disclosure

A warrant's target field may contain sensitive information — a recipient's email, a private document ID, a customer name. Warrants support selective disclosure through the `target_commitment` field:

```json
{
  "target": null,
  "target_commitment": "sha256:9f8a7b6c5d4e3f2..."
}
```

The commitment is computed as `sha256(target_plaintext || salt)` where `salt` is known to the issuer. A reading agent that already knows a candidate target can compute the same commitment and verify the match — without the warrant revealing unknown targets to anyone who happens to read it.

This pattern can be extended to other sensitive fields in future versions (`content_commitment`, `agent_commitment`) but v0 only specifies it for `target` because that's the most common privacy-sensitive case.

Implementers should document their commitment scheme (salt generation, encoding) so that integrating systems can verify commitments correctly.

---

## 8. Reading the Trail

Warrants are written by issuers and read by *anyone* — other agents, audit systems, the issuer themselves at a later time, third-party verifiers. The reading side is where intelligence happens.

A reading agent evaluating trust over a warrant trail might consider:

- **Consistency.** Does this agent's behavior cohere over time? Do the warrants tell a sensible story?
- **Network.** Do other agents independently endorse similar actions? Are there warrants from other observers that corroborate?
- **Anomaly.** Does this warrant deviate from the pattern in ways that suggest compromise or error?
- **Temporal coherence.** Does the timing make sense? Are warrants arriving at expected rates?
- **Approval mode weighting.** Are auto-approved warrants for high-risk actions, when human review would be expected?
- **Signature provenance.** If signed, does the signature chain to an identity the reader has reason to trust?
- **Revocation.** Are there subsequent warrants that withdraw or contradict prior ones? (See §10.)

The v0 specification deliberately does **not** prescribe a trust algorithm. Different reading contexts demand different evaluations. A long-running audit system reasons differently from a real-time access-control proxy from an academic study of agent behavior. The protocol provides the substrate; reasoning is the application's responsibility.

The companion package `@warrants/trail-reader` (planned for v0.5 release alongside the protocol) will ship a reference trust evaluation implementation — explicitly *one* approach, not *the* approach — to give implementers a starting point.

### 8.1 Freshness and the Revocation Discovery Problem

Section 10 defines revocation as a counter-crumb. It is silent on **discovery**: how does a reading agent learn that a revocation exists *before* acting on a trail? A revocation crumb that no reader has seen protects no one. This is the breadcrumb model's version of the oldest problem in credential systems — revocation is the one piece of information that cannot be self-contained in the artifact, because it postdates the artifact by definition.

The precedent is instructive. PKI solved certificate self-containment and then spent two decades wrestling with revocation discovery (CRLs, then OCSP, then OCSP stapling), and its scar tissue is the **soft-fail problem**: when the revocation oracle is unreachable, verifiers historically failed open, because failing closed broke everything whenever the responder hiccupped — and attackers learned to simply block the check.

v0.3 does not specify a discovery mechanism (that remains open question 6, now properly scoped). It does establish the reading convention that any mechanism must serve:

> **Freshness requirements scale with action irreversibility.**
>
> A reading agent's tolerance for stale revocation knowledge should be inversely proportional to the reversibility of the action it is about to take on the basis of the trail. Reading a file on a stale answer: proceed, reconcile later. Sending, publishing, deleting, transacting: staleness tolerance approaches zero, and *oracle unreachable* means *wait* — not because the protocol blocks (it never does), but because acting blind at a cliff edge is incoherent behavior for any agent doing honest trust evaluation.

This preserves both invariants that matter. **Writes never block** (§3.3) — the convention governs the reader's posture, not the write path. **The reading agent does the trust work** (§3.5) — irreversibility assessment is precisely the kind of judgment the protocol delegates to readers, and `risk_class` (§5) gives issuers a way to advise it.

**The freshness oracle pattern.** Deployments needing low-latency revocation discovery will likely converge on a narrow service answering one question: *"are there revocation crumbs superseding any warrant in this trail?"* This is deliberately the smallest possible centralization — a freshness index, not a registry. It holds no canonical warrants, computes no trust, grants no permission. It answers a single boolean-shaped question about crumbs it has observed, and everything it knows is reconstructible from the trails themselves. An implementer's freshness oracle going down degrades revocation latency; it does not break the protocol, corrupt any trail, or become a source of truth. Federation of freshness oracles across issuers is the natural companion to cross-issuer trail navigation (open question 3) and should be designed alongside it.

---

## 9. Signatures and Identity in v0

v0 takes a deliberately conservative stance on identity:

- The `agent` field is a free-form string. Identity is by convention, not by cryptographic proof.
- The `signature.issuer` field, when present, is also a free-form string (or a DID for implementers ready to use DIDs).
- Signatures are optional in v0. A warrant without a signature is still valid; it just carries weaker attribution claims.

This conservative stance exists because **identity is the hardest problem in any trust system**, and forcing a particular identity model in v0 would either tie Warrants to a specific identity infrastructure (DIDs, PKI, OAuth providers) or paralyze adoption. v0 lets implementers use the identity they already have. v1 will likely introduce optional DID alignment for implementers who want it.

The signature suite for v0 is Ed25519. Other suites may be added in v1 via a `signature.type` field that already supports the extension.

The conservative identity stance above should not be mistaken for signatures being unimportant. The strongest argument for signing crumbs emerged from adversarial analysis rather than from attribution requirements:

**Prompt injection cannot forge lineage.** The characteristic attack against an agentic system is an instruction smuggled into data the agent processes — an email, a document, a web page — redirecting the agent's behavior mid-task. In a warrant-bearing system, such an instruction has a structural signature: *it arrives from nowhere*. It has no root commission behind it (§6.1), no parent crumb, no signed trail terminating in a principal the reader recognizes. The injected directive is an orphan, and orphanhood is detectable by any agent that checks its trail before acting.

Unsigned crumbs weaken this defense: a sophisticated injection could instruct a compromised agent to fabricate a plausible-looking trail for its new direction. Signed crumbs close that path — the fabricated trail cannot carry the commissioning principal's signature, and the discontinuity is visible to any reader, including the acting agent itself and any auditor walking the trail afterward (§11).

This reframes the practical guidance of this section: signatures remain optional in v0, but implementers deploying agents that process untrusted external content — which is to say, nearly all of them — should treat trail signing as their primary structural defense against injection-induced drift, and reading agents should treat *unsigned discontinuities in otherwise-signed trails* as first-order anomalies (§8).

---

## 10. Revocation

Revocation in the gatekeeper model means deleting or disabling a credential so it can no longer be used. In the breadcrumb model, you cannot un-leave a breadcrumb. Revocation becomes a different kind of crumb.

A revocation warrant in v0 is a regular warrant with:
- `action`: `warrants.revoke` (or implementer-namespaced equivalent)
- `target`: the `warrant_id` of the warrant being revoked
- `content_hash`: hash of a revocation reason document (or `sha256:` of empty string if none)
- Standard `agent`, `issued_at`, optional `signature`

Reading agents see both the original warrant and its revocation. The trust evaluation factors in the revocation according to the reader's own rules — perhaps weighting recent revocations highly, or treating them as cancellations, or as flags requiring further investigation. The protocol doesn't prescribe.

A few useful properties:
- Revocations themselves can be revoked (a counter-revocation), forming their own chains
- Multiple parties can revoke the same warrant (each emitting their own revocation crumb)
- Revocations from the original issuer carry more weight than revocations from third parties (by convention; reading agents implement this distinction)
- Revocations are not retroactive — actions already taken on the basis of a warrant remain in the historical record

This is closer to how reputation systems handle bad-faith actors than to how PKI handles certificate revocation, which fits the philosophical model.

For how reading agents *discover* revocations in time to act on them — the freshness problem — see §8.1.

---

## 11. Auditability Properties

The breadcrumb model produces a set of properties that make warrants structurally suitable for third-party audit. These properties were not the original design goal — they emerged from the philosophical commitments in §2 — but they are now an explicit strength of the protocol and should be preserved across future versions.

| Property | What it enables for auditors |
|---|---|
| Atomic records (§3.1) | Each warrant is a discrete evidence unit, queryable as journal entries |
| Signed attribution (§9) | Tamper-evidence; auditor verifies what was committed when |
| ISO 8601 timestamps (`issued_at`) | Temporal ordering for sequence reconstruction |
| DAG via single-parent `from` (§6) | Causation is explicit; auditor walks backward from concerning actions to triggers |
| Root commission crumbs (§6.1) | Auditor verifies actions against the originally commissioned intent |
| `content_hash` (§5) | Integrity verifiable without auditor accessing original content |
| Selective disclosure (§7) | Privacy-preserving audit; verifies properties without learning sensitive plaintext |
| Revocation as crumbs (§10) | Counter-claims and changes-of-mind visible in the trail, not silently erased |
| `risk_class` field (§5) | Auditor filters for high-risk actions and reviews approval patterns |
| `approval_mode` field (§5) | Auditor flags "high-risk + auto-approved" combinations for investigation |

The auditor's workflow is mechanical: verify signatures, walk trails for completeness, check policy compliance on high-risk warrants, detect anomalies, issue findings. Findings can themselves be warrants attesting to the audit — preserving the recursive consistency of the model.

This positions Warrants as a candidate evidence layer for AI audit frameworks that today have no standardized evidence format. Higher-level policy frameworks (NIST AI RMF, ISO 42001, the EU AI Act) define what should be audited; Warrants provides a format for the audit *evidence*. The protocols compose rather than compete.

Implementations are encouraged to publish guidance on how auditors should walk their specific trails — what custom action namespaces mean, how risk classes are computed, what approval modes look like in their context — without altering the protocol itself.

---

## 12. Companion Packages

The Warrants ecosystem is intended to ship as small, focused packages, each doing one thing well.

### `@warrants/agent-response` (already prototyped in Pulse BYOA)
Helper library for AI agents that need to produce warrant-shaped response envelopes when posting actions through Pulse-like gateways. Exports:
- `AgentResponseEnvelope` TypeScript type
- `computeContentHash(content: string) → string` — SHA-256 helper
- `validateEnvelope(envelope: unknown) → Result<...>` — schema validation
- JSON Schema for runtime validation in other languages

### `@warrants/trail-reader` (planned for v0.5)
Reference implementation of trust evaluation over a warrant trail. Exports:
- `Trail` data structure for representing a DAG of warrants
- `walkTrail(rootWarrantId) → Iterator<Warrant>` — graph traversal
- `evaluateTrust(trail, policy) → TrustScore` — pluggable trust algorithm with sensible default
- `detectAnomalies(trail) → Anomaly[]` — pattern-deviation detection

The default trust algorithm is documented and explicitly *one* approach. Implementers can plug their own algorithms for their context.

### `@warrants/canonicalization` (deferred)
Implements the canonical JSON serialization rules needed to produce signature payloads. Required for cross-implementer signature verification; can be deferred until cross-implementer trails are common.

### `@warrants/did-bindings` (deferred, possibly v1)
Optional DID resolution and verification helpers for implementers using decentralized identity.

---

## 13. v0 → v1 Roadmap

Forward-compatibility decisions made now that cost nothing today and matter later:

1. **`version` field is required.** v1 readers can recognize and adapt to v0 records.
2. **Unknown fields are ignored, not rejected.** New optional fields can be added in minor revisions without breaking readers.
3. **Action strings are namespaced.** New action types can emerge without colliding with prior usage.
4. **Signature suite is identified by `signature.type`.** New suites (Ed25519 → BLS, post-quantum, etc.) can be added without schema changes.
5. **Selective disclosure is established in v0 for one field (`target`).** Pattern extends naturally to other fields in v1.
6. **The DAG structure is invariant.** Multi-parent warrants will never be added; if more complex causation is needed, it will be modeled at the trail-reader layer.

Likely v1 additions (subject to community input):
- DID alignment for `agent` and `signature.issuer` fields
- Multi-suite signature support (BLS for aggregation, post-quantum hedges)
- W3C Verifiable Credential profile mapping (for implementers who want VC interop)
- Additional commitment fields for selective disclosure of content, context, and parent references
- Standardized action taxonomy for common operations across implementers
- A freshness query protocol, if field experience during v0.x converges on a common shape (see §8.1 and open question 6)

Likely v1 *non*-additions:
- Centralized warrant registry (against the philosophy)
- Mandatory cryptographic verification (against the read-time trust model)
- Multi-parent warrants (against principle 2)
- Embedded action results (warrants stay pre-action; results live elsewhere)

---

## 14. Early Implementers & Ecosystem

Warrants was incubated in two practical agentic systems and released as an open Apache-2.0 protocol so any framework, doorway, or runtime can adopt the same breadcrumb format independently:

- **ZenOS** (public seed release planned at `https://github.com/zenbanez/zenos`) — a constitutional Git House where AI agents append per-issuer JSONL warrant segments anchored to commissioned intents (`zenos` action namespace), verified structurally in CI before review or merge.
- **Pulse Messages** (`https://pulsemessages.com`) — an external-agent communication doorway using warrant-shaped action provenance and schema validation across agent handoffs.

Neither implementer owns the protocol; vendor implementations are free to define their own action namespaces and reading heuristics while interoperating on the v0 wire schema.

---

## 15. Open Questions for Community Input (v0 → v1)

These are deliberately left unresolved in this draft. Community discussion will inform v1.

1. **Action taxonomy.** Should there be a published list of standard action types (`message.send`, `email.send`, `data.read`, `data.write`, etc.)? Or should each implementer name actions in their own namespace and let conventions emerge? The OpenTelemetry approach (published conventions) vs. the JSON-LD approach (URI-resolvable definitions) are both viable.

2. **Storage and transport.** v0 specifies the warrant format but not how warrants are stored or transmitted between systems. Should there be a recommended REST endpoint pattern? A discovery mechanism? A pub/sub model for streaming trails?

3. **Cross-issuer trail navigation.** When a trail crosses between systems (Agent A in System X triggers Agent B in System Y), how does System Y's reading agent fetch the predecessor warrants from System X? Resolver protocols? Federated registries? Or strictly out-of-band? Cross-issuer trail navigation and cross-issuer freshness discovery (§8.1) are the same problem wearing two hats; candidate resolver designs should answer both.

4. **Quantitative trust scoring conventions.** Should there be a recommended range for trust scores (0.0–1.0, 1–5, qualitative labels)? Or strictly application-defined?

5. **Privacy beyond `target_commitment`.** Should v1 introduce zero-knowledge proofs for trail navigation without revealing intermediate warrants? Useful for compliance contexts; complex to implement.

6. **Revocation discovery and freshness.** §8.1 establishes the reading convention (freshness scales with irreversibility) and sketches the freshness-oracle pattern, but v0 deliberately does not standardize the mechanism. Should v1 specify a freshness query protocol (request/response shape, staleness declarations in responses, fail-posture guidance)? How do freshness oracles federate across issuers? And does the original nonce question survive — is `issued_at` + `warrant_id` uniqueness sufficient replay resistance once freshness infrastructure exists, or does a replayed-but-genuine warrant remain a distinct threat? This is now considered the protocol's most consequential open deployment question.

### Declined in v0.3 (recorded so the reasoning isn't relitigated)

1. **No `intent` field in the schema.** Considered and rejected in favor of §6.1's root-crumb convention. Semantic state inside records violates atomicity; anchoring intent in the trail keeps the DAG clean and the intent verifiable.
2. **No freshness mechanism in the protocol.** The reading convention is specified (§8.1); the mechanism is deployment architecture. Standardizing it in v0 would repeat OCSP's mistake of hardening a design before observing failure modes in the field.
3. **No mandatory signatures.** The injection-lineage argument (§9) makes signing *strongly advisable* for agents touching untrusted content, but mandating it would violate the v0 adoption philosophy and exclude implementers whose identity infrastructure isn't ready. The reading-side weighting rule carries the load instead.

---

## 16. Notes on Governance and License

**License (intended):** Apache 2.0 for the specification, schemas, and reference implementations.

**Trademarks:** "Warrants" as a protocol name is intended for community ownership. Vendor-specific implementations should be named with vendor prefixes ("Pulse Warrants," "ExampleCorp Warrants" if needed for disambiguation in marketing), with the bare "Warrants" referring to the protocol itself.

**Governance:** v0 is a single-author draft (Zen Banez + Claude). v0.5 and onward should move to an open governance model — likely a lightweight RFC process with a small editorial committee drawn from early implementers. The exact governance structure can be decided at v0.5 release; over-formalizing too early would suffocate the protocol.

**Versioning:** Semantic-style. v0.x indicates pre-stable drafts. v1.0 indicates the first stable specification. Breaking changes only at major version transitions; new optional fields in minor versions.

---

## 17. Initial Acknowledgments

The Warrants protocol draws conceptually on prior work in decentralized trust:

- **Web of Trust** (PGP, OpenPGP) — the foundational insight that trust can be reputation-based and peer-to-peer
- **Self-Sovereign Identity / Verifiable Credentials** (W3C) — the proof-of-attribute model that Warrants chose not to follow, but that informed the design negative space
- **TrustGNN and graph-based trust scoring** — the read-time trust evaluation model
- **Sybil attack research** — the recognition that identity weakness is the hardest problem and shouldn't be solved by protocol fiat
- **OpenTelemetry** — the namespace convention pattern for action types
- **OCSP and PKI revocation history** — the cautionary precedent for revocation discovery and fail-posture design (§8.1)

And practical:

- **OAuth's adoption story** — flat schemas win; complex schemas languish
- **Git's commit DAG** — the right structure for atomic actions with single-parent causation
- **JSON Web Tokens** — the value of human-readable wire formats

Warrants is an attempt to bring these traditions into the AI agent era — where the trust problem is no longer about humans authenticating to systems, but about systems building justified confidence in one another's actions.

---

*"In any sufficiently intelligent system, trust emerges from coherent observation, not from enforced verification." — Zen Banez, May 2026*

*This draft was prepared by Claude in conversation with Zen Banez, building on prior research foundations and the Pulse Messages BYOA implementation. Open for community input ahead of v0 stable release.*
