"""Zero-dependency offline structural reference validator for Warrants Protocol v0 (v0.3).

Checks single warrant record well-formedness (§4-§5, schema/v0/warrant.schema.json)
and append-only DAG trail integrity (§6, §6.1, §10): duplicate IDs, cycles, and
unresolved parent (`from`) references.

Scope notice: this tool performs OFFLINE STRUCTURAL VALIDATION ONLY. It does
not verify cryptographic signatures, resolve external content hashes or
commitments, or establish runtime trust or authorization.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

CONTENT_HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
ACTION_RE = re.compile(r"^[a-z][a-z0-9_-]*(\.[a-z0-9_-]+)+$")
UTC_RFC3339_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z$")
APPROVAL_MODES = frozenset({"auto", "human", "pre_authorized", "unknown"})


def _is_nonblank_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_json_integer(value: Any) -> bool:
    """Match JSON Schema Draft 2020-12 `type: integer` (finite, zero fractional part, non-bool)."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value) and value.is_integer()
    return False


def _is_valid_utc_timestamp(value: Any) -> bool:
    """Validate RFC 3339 UTC timestamp string with real calendar/clock bounds."""
    if not isinstance(value, str):
        return False
    match = UTC_RFC3339_RE.match(value)
    if not match:
        return False
    year, month, day, hour, minute, second = (int(part) for part in match.groups())
    try:
        datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
    except ValueError:
        return False
    return True


def validate_warrant(record: Any, location: str = "<record>") -> list[str]:
    """Validate one parsed JSON object against Warrants v0 §4-§5 structural rules."""
    errors: list[str] = []
    if not isinstance(record, dict):
        return [f"{location}: record must be a JSON object"]

    if record.get("version") != "v0":
        errors.append(f"{location}: version must be 'v0' (got {record.get('version')!r})")

    for field in ("warrant_id", "agent"):
        if not _is_nonblank_str(record.get(field)):
            errors.append(f"{location}: {field} must be a non-empty non-whitespace string")

    action = record.get("action")
    if not isinstance(action, str) or not ACTION_RE.match(action):
        errors.append(
            f"{location}: action {action!r} must be a lowercase dot-separated namespace (e.g. 'crm.contact.update')"
        )

    target = record.get("target")
    commitment = record.get("target_commitment")
    has_target = _is_nonblank_str(target)
    has_commitment = isinstance(commitment, str) and bool(CONTENT_HASH_RE.match(commitment))
    if not has_target and not has_commitment:
        errors.append(
            f"{location}: either target (non-empty non-whitespace string) or target_commitment (sha256:<64 hex>) is required"
        )
    if target is not None and not has_target:
        errors.append(f"{location}: target must be a non-empty non-whitespace string or null")
    if commitment is not None and (not isinstance(commitment, str) or not CONTENT_HASH_RE.match(commitment)):
        errors.append(f"{location}: target_commitment must match sha256:<64 lowercase hex> or null")

    chash = record.get("content_hash")
    if not isinstance(chash, str) or not CONTENT_HASH_RE.match(chash):
        errors.append(f"{location}: content_hash {chash!r} must match sha256:<64 lowercase hex>")

    parent = record.get("from")
    if parent is not None and not _is_nonblank_str(parent):
        errors.append(f"{location}: from must be null/omitted or a non-empty non-whitespace warrant_id")

    issued_at = record.get("issued_at")
    if not _is_valid_utc_timestamp(issued_at):
        errors.append(
            f"{location}: issued_at {issued_at!r} must be a valid RFC 3339 UTC timestamp with 'Z' suffix"
        )

    if "risk_class" in record:
        rc = record["risk_class"]
        if not _is_json_integer(rc) or not (1 <= rc <= 5):
            errors.append(f"{location}: risk_class must be integer 1..5 (null disallowed; got {rc!r})")

    if "approval_mode" in record:
        am = record["approval_mode"]
        if not isinstance(am, str) or am not in APPROVAL_MODES:
            errors.append(
                f"{location}: approval_mode must be one of {sorted(APPROVAL_MODES)} (got {am!r})"
            )

    if "context" in record and not isinstance(record["context"], dict):
        errors.append(f"{location}: context must be a JSON object (null disallowed)")

    if "signature" in record:
        sig = record["signature"]
        if not isinstance(sig, dict):
            errors.append(f"{location}: signature must be a JSON object (null disallowed)")
        else:
            for sfield in ("type", "issuer", "value"):
                if not _is_nonblank_str(sig.get(sfield)):
                    errors.append(f"{location}: signature.{sfield} must be a non-empty non-whitespace string")

    return errors


def validate_trail(records: list[tuple[str, Any]], *, check_orphans: bool = True) -> dict[str, Any]:
    """Validate record schemas plus DAG uniqueness, acyclic `from` links, and lineage summary."""
    errors: list[str] = []
    by_id: dict[str, tuple[str, dict[str, Any]]] = {}
    root_commissions: list[str] = []
    revocations: list[tuple[str, str | None]] = []

    for location, rec in records:
        rec_errors = validate_warrant(rec, location)
        errors.extend(rec_errors)
        if not isinstance(rec, dict):
            continue
        wid = rec.get("warrant_id")
        if _is_nonblank_str(wid):
            if wid in by_id:
                prev_loc, _ = by_id[wid]
                errors.append(f"{location}: duplicate warrant_id {wid!r} (previously seen at {prev_loc})")
            else:
                by_id[wid] = (location, rec)
                action = rec.get("action")
                if rec.get("from") is None and isinstance(action, str) and action.endswith(".task.commission"):
                    root_commissions.append(wid)
                if action == "warrants.revoke":
                    target = rec.get("target")
                    revocations.append((wid, target if _is_nonblank_str(target) else None))

    for wid, (location, rec) in by_id.items():
        curr = rec.get("from")
        seen = {wid}
        while _is_nonblank_str(curr):
            if curr in seen:
                errors.append(f"{location}: cycle in parent lineage involving {curr!r}")
                break
            seen.add(curr)
            if curr not in by_id:
                if check_orphans:
                    errors.append(f"{location}: orphan parent 'from' {curr!r} not present in trail")
                break
            curr = by_id[curr][1].get("from")

    return {
        "scope": "offline_structural_only",
        "valid": len(errors) == 0,
        "count": len(records),
        "errors": errors,
        "root_commissions": root_commissions,
        "revocations": revocations,
    }


def load_jsonl(paths: list[Path]) -> tuple[list[tuple[str, Any]], list[str]]:
    records: list[tuple[str, Any]] = []
    parse_errors: list[str] = []
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        for lineno, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            loc = f"{path}:{lineno}"
            try:
                records.append((loc, json.loads(stripped)))
            except json.JSONDecodeError as exc:
                parse_errors.append(f"{loc}: invalid JSON ({exc.msg})")
    return records, parse_errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Offline structural validator for Warrants v0 JSONL files "
            "(checks schema and DAG structure only; does not verify signatures, "
            "external hashes, trust, or authorization)."
        )
    )
    parser.add_argument("files", nargs="+", type=Path, help="JSONL warrant files to validate")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")
    parser.add_argument(
        "--allow-external-parents",
        action="store_true",
        help="Allow `from` references that resolve outside the supplied files",
    )
    args = parser.parse_args(argv)

    records, parse_errors = load_jsonl(args.files)
    report = validate_trail(records, check_orphans=not args.allow_external_parents)
    if parse_errors:
        report["errors"] = parse_errors + report["errors"]
        report["valid"] = False

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if report["valid"] else "FAIL"
        print(
            f"{status} (offline structural only): {report['count']} warrant(s) checked across "
            f"{len(args.files)} file(s); does not verify signatures, trust, or authorization"
        )
        for err in report["errors"]:
            print(f"  ERROR: {err}", file=sys.stderr)
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
