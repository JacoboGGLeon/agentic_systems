"""Synthetic host checks only. No SDK, subprocess or mutation imports."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import general221_preflight as gate
import general221_focal as focal


class Focal(unittest.TestCase):
    def test_policy(self):
        policy = focal.load(gate.ROOT)
        selected = policy["selected"]
        self.assertEqual(focal.selection(policy, selected), selected)
        self.assertEqual(
            gate.sha(
                (gate.ROOT / policy["tests"]).read_bytes().replace(b"\r\n", b"\n")
            ),
            policy["source"],
        )
        with self.assertRaises(ValueError):
            focal.selection(policy, dict.fromkeys(selected, "bad"))
        with self.assertRaises(ValueError):
            focal.selection(dict(policy, selected={}), selected)

    def test_focal_invocation_bound_to_approved_parent_and_attempt(self):
        env = dict(
            GITHUB_RUN_ID="123",
            GITHUB_RUN_ATTEMPT="1",
            APPROVED_PARENT=gate.APPROVED,
            GITHUB_EVENT_NAME="push",
            GITHUB_REF="refs/heads/tmp/native221-catalogue",
            GITHUB_REPOSITORY="JacoboGGLeon/agentic_systems",
        )
        with (
            patch.object(gate, "preflight") as p,
            patch.object(gate.sys, "argv", ["gate", "--focal"]),
        ):
            for key in env:
                with (
                    patch.dict(os.environ, {**env, key: "bad"}),
                    self.assertRaises(ValueError),
                ):
                    gate.main()
            p.assert_not_called()

    def test_reservation_and_unrelated_failure(self):
        receipt = {"inventory": {"test": "sha"}, "revision": "fixture"}
        policy = {"selected": receipt["inventory"], "nodes": ["a", "b"]}
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, RUNNER_TEMP=folder, GITHUB_RUN_ID="123"),
            patch.object(focal, "COUNT", 1),
            patch.object(
                focal,
                "classify",
                return_value=dict(status="TEST_FAILURE", failures=["b"]),
            ),
        ):
            path = Path(folder) / "general221-ledger.jsonl"

            def execute(key):
                self.assertEqual(
                    json.loads(path.read_text().splitlines()[-1])["event"], "reserve"
                )
                return dict(dispatched=["a"])

            focal.run(receipt, policy, execute, lambda: None)
            self.assertEqual(
                json.loads(path.read_text().splitlines()[2])["status"], "INCONCLUSIVE"
            )
            with self.assertRaises(FileExistsError):
                focal.run(receipt, policy, execute, lambda: None)


if __name__ == "__main__":
    unittest.main()
