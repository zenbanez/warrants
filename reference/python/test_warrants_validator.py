from __future__ import annotations

from datetime import datetime, timezone
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from warrants_validator import load_jsonl, validate_trail, validate_warrant

try:
    import jsonschema
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:  # pragma: no cover - optional in zero-dependency stdlib runs
    jsonschema = None
    Draft202012Validator = None
    FormatChecker = None


TRAIL_LEVEL_INVALID_FIXTURES = frozenset(
    {
        "cycle.jsonl",
        "duplicate-warrant-id.jsonl",
        "orphan-parent.jsonl",
    }
)

UTC_FORMAT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z$")


def _base_warrant(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "version": "v0",
        "warrant_id": "w_test00000001",
        "agent": "agent-v1",
        "action": "crm.contact.update",
        "target": "contact_01",
        "content_hash": "sha256:" + "a" * 64,
        "from": None,
        "issued_at": "2026-12-06T12:00:00Z",
    }
    record.update(overrides)
    return record


def _build_schema_validator(*, with_format_checker: bool = False):
    schema = json.loads((ROOT / "schema" / "v0" / "warrant.schema.json").read_text(encoding="utf-8"))
    if not with_format_checker:
        return Draft202012Validator(schema)

    checker = FormatChecker()

    @checker.checks("date-time", ValueError)
    def _check_utc_datetime(value: object) -> bool:
        if not isinstance(value, str):
            return True
        match = UTC_FORMAT_RE.match(value)
        if not match:
            raise ValueError("not an RFC 3339 UTC timestamp with Z suffix")
        year, month, day, hour, minute, second = (int(part) for part in match.groups())
        datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
        return True

    return Draft202012Validator(schema, format_checker=checker)


class WarrantsV0ConformanceTest(unittest.TestCase):
    def _assert_both_valid(self, record: dict[str, object], *, check_date_format: bool = False) -> None:
        errs = validate_warrant(record)
        self.assertEqual(errs, [], f"Python validator unexpectedly rejected {record!r}: {errs}")
        if Draft202012Validator is not None:
            validator = _build_schema_validator(with_format_checker=check_date_format)
            schema_errs = sorted(validator.iter_errors(record), key=lambda e: list(e.path))
            self.assertEqual(
                schema_errs,
                [],
                f"JSON Schema unexpectedly rejected {record!r}: {[e.message for e in schema_errs]}",
            )

    def _assert_both_invalid(
        self,
        record: dict[str, object],
        *,
        expect_schema_pass_without_format: bool = False,
        check_date_format: bool = True,
    ) -> list[str]:
        errs = validate_warrant(record)
        self.assertTrue(errs, f"Python validator unexpectedly accepted {record!r}")
        if Draft202012Validator is not None:
            raw_validator = _build_schema_validator(with_format_checker=False)
            raw_errs = list(raw_validator.iter_errors(record))
            if expect_schema_pass_without_format:
                self.assertEqual(raw_errs, [], f"Expected raw regex alone to allow {record!r}")
            else:
                self.assertTrue(raw_errs, f"Raw JSON Schema unexpectedly accepted {record!r}")

            if check_date_format:
                fmt_validator = _build_schema_validator(with_format_checker=True)
                self.assertTrue(
                    list(fmt_validator.iter_errors(record)),
                    f"Format-checked JSON Schema unexpectedly accepted {record!r}",
                )
        return errs

    def test_schema_is_valid_json_and_draft_2020_12(self):
        schema_path = ROOT / "schema" / "v0" / "warrant.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["version"]["const"], "v0")
        self.assertIn("warrant_id", schema["required"])
        self.assertTrue(schema["additionalProperties"])
        if Draft202012Validator is not None:
            Draft202012Validator.check_schema(schema)

    def test_all_valid_fixtures_pass_python_and_schema(self):
        valid_files = sorted((ROOT / "fixtures" / "valid").glob("*.jsonl"))
        self.assertGreaterEqual(len(valid_files), 4)
        schema_validator = _build_schema_validator(with_format_checker=True) if Draft202012Validator else None
        for path in valid_files:
            with self.subTest(fixture=path.name):
                recs, parse_errs = load_jsonl([path])
                self.assertEqual(parse_errs, [])
                report = validate_trail(recs)
                self.assertEqual(report["scope"], "offline_structural_only")
                self.assertTrue(report["valid"], report["errors"])
                if schema_validator is not None:
                    for loc, rec in recs:
                        self.assertEqual(list(schema_validator.iter_errors(rec)), [], f"Schema failed on {loc}")

    def test_full_chain_captures_commission_and_revocation(self):
        path = ROOT / "fixtures" / "valid" / "full-chain.jsonl"
        recs, _ = load_jsonl([path])
        report = validate_trail(recs)
        self.assertTrue(report["valid"])
        self.assertEqual(report["root_commissions"], ["w_111111111111"])
        self.assertEqual(report["revocations"], [("w_444444444444", "w_333333333333")])

    def test_all_invalid_fixtures_fail_consistently(self):
        invalid_files = sorted((ROOT / "fixtures" / "invalid").glob("*.jsonl"))
        self.assertGreaterEqual(len(invalid_files), 14)
        raw_schema_validator = _build_schema_validator(with_format_checker=False) if Draft202012Validator else None
        for path in invalid_files:
            with self.subTest(fixture=path.name):
                recs, parse_errs = load_jsonl([path])
                self.assertEqual(parse_errs, [])
                report = validate_trail(recs)
                self.assertFalse(report["valid"], f"Expected trail failure for {path.name}")
                if path.name in TRAIL_LEVEL_INVALID_FIXTURES:
                    for loc, rec in recs:
                        self.assertEqual(validate_warrant(rec, loc), [], f"Expected record valid in {loc}")
                        if raw_schema_validator is not None:
                            self.assertEqual(list(raw_schema_validator.iter_errors(rec)), [], f"Schema error in {loc}")
                else:
                    self.assertTrue(
                        any(validate_warrant(rec, loc) for loc, rec in recs),
                        f"Expected Python record validation error in {path.name}",
                    )
                    if raw_schema_validator is not None:
                        self.assertTrue(
                            any(list(raw_schema_validator.iter_errors(rec)) for _, rec in recs),
                            f"Expected JSON Schema error in {path.name}",
                        )

    def test_orphan_parent_can_be_deferred_for_cross_segment_reads(self):
        path = ROOT / "fixtures" / "invalid" / "orphan-parent.jsonl"
        recs, _ = load_jsonl([path])
        self.assertFalse(validate_trail(recs, check_orphans=True)["valid"])
        self.assertTrue(validate_trail(recs, check_orphans=False)["valid"])

    def test_optional_null_policy_alignment(self):
        # Nullable by spec: target (with commitment), target_commitment (with target), and from.
        self._assert_both_valid(_base_warrant(**{"from": None}))
        self._assert_both_valid(_base_warrant(target=None, target_commitment="sha256:" + "b" * 64))
        self._assert_both_valid(_base_warrant(target="c1", target_commitment=None))

        # Non-nullable optional metadata must be omitted when unused, never set to null.
        for field in ("risk_class", "approval_mode", "context", "signature"):
            with self.subTest(field=field):
                self._assert_both_invalid(_base_warrant(**{field: None}))

    def test_blank_and_whitespace_identifiers_rejected(self):
        for blank in ("", "   ", "\t\n"):
            with self.subTest(blank=repr(blank)):
                self._assert_both_invalid(_base_warrant(warrant_id=blank))
                self._assert_both_invalid(_base_warrant(agent=blank))
                self._assert_both_invalid(_base_warrant(target=blank))
                self._assert_both_invalid(
                    _base_warrant(target=blank, target_commitment="sha256:" + "b" * 64)
                )
                self._assert_both_invalid(_base_warrant(**{"from": blank}))
                for sig_field in ("type", "issuer", "value"):
                    sig = {"type": "ed25519", "issuer": "did:example:1", "value": "sig123"}
                    sig[sig_field] = blank
                    self._assert_both_invalid(_base_warrant(signature=sig))

    def test_risk_class_json_schema_integer_semantics(self):
        for ok_val in (1, 3, 5, 1.0, 3.0, 5.0):
            with self.subTest(valid=ok_val):
                self._assert_both_valid(_base_warrant(risk_class=ok_val))

        for bad_val in (True, False, 0, 6, 0.0, 6.0, 2.5, "3", None, [3], {"value": 3}):
            with self.subTest(invalid=bad_val):
                self._assert_both_invalid(_base_warrant(risk_class=bad_val))

        for non_finite in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(non_finite=non_finite):
                self.assertTrue(validate_warrant(_base_warrant(risk_class=non_finite)))

    def test_malformed_approval_mode_returns_structured_errors(self):
        for bad_mode in (["auto"], {"mode": "auto"}, 123, True, None, "delegated", ""):
            with self.subTest(bad_mode=bad_mode):
                errs = self._assert_both_invalid(_base_warrant(approval_mode=bad_mode))
                self.assertTrue(any("approval_mode" in e for e in errs))

    def test_issued_at_utc_calendar_and_clock_validation(self):
        for valid_ts in (
            "2024-02-29T23:59:59Z",
            "2026-12-06T00:00:00Z",
            "2026-12-06T12:00:00.123456789Z",
        ):
            with self.subTest(valid_ts=valid_ts):
                self._assert_both_valid(_base_warrant(issued_at=valid_ts), check_date_format=True)

        for pattern_rejected in (
            "0000-01-01T00:00:00Z",
            "2026-02-30T12:00:00Z",
            "2026-04-31T12:00:00Z",
            "2026-13-01T00:00:00Z",
            "2026-12-06T24:00:00Z",
            "2026-12-06T12:60:00Z",
            "2026-12-06T12:00:60Z",
            "2026-12-06T12:00:00+00:00",
            "2026-12-06 12:00:00Z",
        ):
            with self.subTest(pattern_rejected=pattern_rejected):
                errs = self._assert_both_invalid(_base_warrant(issued_at=pattern_rejected))
                self.assertTrue(any("issued_at" in e for e in errs))

        # Non-leap Feb 29 passes static regex syntax, but is rejected by calendar validation
        # in both Python and Draft 2020-12 date-time format checking.
        errs = self._assert_both_invalid(
            _base_warrant(issued_at="2026-02-29T12:00:00Z"),
            expect_schema_pass_without_format=True,
            check_date_format=True,
        )
        self.assertTrue(any("issued_at" in e for e in errs))

    def test_cli_exit_codes_and_offline_structural_scope(self):
        script = str(Path(__file__).resolve().parent / "warrants_validator.py")
        ok = subprocess.run(
            [sys.executable, script, str(ROOT / "fixtures" / "valid" / "full-chain.jsonl")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("offline structural only", ok.stdout)
        self.assertIn("does not verify signatures, trust, or authorization", ok.stdout)

        ok_json = subprocess.run(
            [sys.executable, script, "--json", str(ROOT / "fixtures" / "valid" / "minimal.jsonl")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(ok_json.returncode, 0, ok_json.stderr)
        parsed = json.loads(ok_json.stdout)
        self.assertEqual(parsed["scope"], "offline_structural_only")
        self.assertTrue(parsed["valid"])

        bad = subprocess.run(
            [sys.executable, script, str(ROOT / "fixtures" / "invalid" / "cycle.jsonl")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(bad.returncode, 1)
        self.assertIn("offline structural only", bad.stdout)
        self.assertIn("cycle", bad.stderr)


if __name__ == "__main__":
    unittest.main()
