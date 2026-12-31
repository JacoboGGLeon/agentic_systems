"""Only read pinned data and exercise the verifier. No SDK or mutation engine."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_isolated_221 as gate  # noqa: E402


class VerificationTests(unittest.TestCase):
    def test_candidate_and_sealing_roundtrip(self):
        commit = gate.git("rev-parse", "HEAD").decode().strip()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "receipt"
            result = gate.write_receipt(folder, commit)
            self.assertEqual(
                result["totals"],
                dict(total=2493, killed=2486, equivalent=7, unresolved=0),
            )
            self.assertEqual(result["new_mutations"], 0)
            policy = json.loads((gate.ROOT / "release/policy-2.2.1.json").read_bytes())
            for file, reason in (
                ("verified.json", "verification receipt"),
                ("index.json", "index digest"),
                ("receipts.zip", "archive digest"),
                ("mutation-equivalents.json", "approvals"),
            ):
                with self.subTest(file=file):
                    path = folder / file
                    old = path.read_bytes()
                    path.write_bytes(old + b"X")
                    with self.assertRaisesRegex(ValueError, reason):
                        gate.verify_delivery(folder, commit, policy)
                    path.write_bytes(old)
            with self.assertRaisesRegex(ValueError, "wrong revision"):
                gate.verify_delivery(folder, "0" * 40, policy)
            with self.assertRaisesRegex(ValueError, "policy"):
                gate.verify_delivery(folder, commit, dict(policy, mutation_evidence={}))
            (folder / "mutation-run.log").write_bytes(b"legacy input")
            with self.assertRaisesRegex(ValueError, "artifact scope"):
                gate.verify_delivery(folder, commit, policy)

    def setUp(self):
        self.key = "fn__mutmut_1"
        self.controls = {
            "associations": {"fn": ["test"]},
            "baseline_tests": 108,
            "revision": "r",
            "files": {"quality/general221-focus.json": "pin"},
        }
        self.row = dict(
            event="result",
            id=self.key,
            errors_or_skips=0,
            guard_events=0,
            hits=1,
            failures=["test"],
            passed=0,
            pytest_exit=1,
            status="TEST_FAILURE",
            dispatched=["test"],
        )
        self.start = dict(
            event="start",
            revision="r",
            attempt=1,
            workers=1,
            size=1,
            run="17",
            policy="pin",
        )
        self.reserve = dict(event="reserve", id=self.key, diff_sha256="hash")
        self.end = dict(event="complete", containers_remaining=0)

    def test_failure_needs_a_matching_dispatch(self):
        self.assertEqual(
            gate.validate_result(self.row, self.controls, True), "TEST_FAILURE"
        )
        for field, value in dict(
            failures=["other"],
            dispatched=[],
            hits=0,
            errors_or_skips=1,
            guard_events=1,
            passed=1,
            pytest_exit=3,
            status="SURVIVED",
        ).items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.validate_result(
                    dict(self.row, **{field: value}), self.controls, True
                )

    def test_attempt_order_scope_and_cleanup(self):
        def replay(rows, prior="SURVIVED"):
            return gate.consume(
                rows,
                self.controls,
                dict(member="17-focus.zip", revision="r", count=1),
                {self.key: "hash"},
                {self.key: prior},
                True,
            )

        rows = [self.start, self.reserve, self.row, self.end]
        self.assertEqual(replay(rows), {self.key: "TEST_FAILURE"})
        with self.assertRaises(ValueError):
            replay(rows, "TEST_FAILURE")
        for change in [
            dict(self.start, attempt=2),
            dict(self.start, workers=2),
            dict(self.start, policy="other"),
        ]:
            with self.assertRaises(ValueError):
                replay([change, *rows[1:]])
        for malformed in [
            rows[:-1],
            rows[:3] + rows[1:],
            rows[:-1] + [dict(self.end, containers_remaining=1)],
            [self.start, dict(self.reserve, diff_sha256="other"), *rows[2:]],
            [*rows[:2], dict(self.row, id="other"), self.end],
        ]:
            with self.assertRaises(ValueError):
                replay(malformed)

    def test_changed_input_and_partial_catalogue_rejected(self):
        with self.assertRaisesRegex(ValueError, "changed input"):
            gate.check_files({"src/feature.py": "a"}, {"src/feature.py": "b"}, "r")
        with self.assertRaisesRegex(ValueError, "inventory"):
            gate.adjudicate({}, {}, {})


if __name__ == "__main__":
    unittest.main()
