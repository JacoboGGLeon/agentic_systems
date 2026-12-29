"""Synthetic Docker pipes only. No worker or SDK invocation."""

import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_prepare_contracts import prepare


class Channels(unittest.TestCase):
    def receive(self, chunks, raw=0):
        child = Mock()
        child.wait.return_value = child.poll.return_value = raw
        events = Mock()
        events.get_map.side_effect = [True] * len(chunks) + [False]
        events.select.side_effect = [
            [
                (
                    SimpleNamespace(
                        fd=fd, fileobj=child.stderr if fd == 2 else child.stdout
                    ),
                    1,
                )
            ]
            for fd, _ in chunks
        ]
        state = [{"State": {"Running": False, "ExitCode": raw, "OOMKilled": False}}]
        with (
            patch.object(prepare.subprocess, "Popen", return_value=child) as launch,
            patch.object(prepare.selectors, "DefaultSelector", return_value=events),
            patch.object(prepare.os, "read", side_effect=[data for _, data in chunks]),
            patch.object(
                prepare.subprocess, "check_output", return_value=json.dumps(state)
            ),
        ):
            result = prepare.bounded_start("synthetic", {"nonce": "test"})
        self.assertEqual(launch.call_args.kwargs["stderr"], subprocess.PIPE)
        child.stdout.close.assert_called_once()
        child.stderr.close.assert_called_once()
        return result

    def test_fragmented_with_diagnostics(self):
        self.assertEqual(
            self.receive(
                [(2, b"warning"), (1, b'{"non'), (2, b"::error::"), (1, b'ce":"test"}')]
            ),
            {"nonce": "test"},
        )

    def test_reject_broken_or_mixed_output(self):
        for body in (
            b"",
            b"not json",
            b'{"nonce":"test"}{}',
            b'{"nonce":"test","nonce":"test"}',
            b'{"nonce":"test","x":NaN}',
            b"[]",
        ):
            with self.subTest(body=body), self.assertRaises(RuntimeError):
                self.receive([(1, body), (2, b'{"nonce":"test"}')])

    def test_diagnostic_limit(self):
        with self.assertRaises(RuntimeError):
            self.receive([(2, b"x" * 65537), (1, b'{"nonce":"test"}')])

    def test_invalid_binding(self):
        for body in (b'{"nonce":"wrong"}', b'{"nonce":"test","raw_exit":1}'):
            with self.assertRaises(RuntimeError):
                self.receive([(1, body)])

    def test_forced_failure_exit_retained(self):
        self.assertEqual(
            self.receive([(1, b'{"nonce":"test","raw_exit":1}')], raw=1)["raw_exit"], 1
        )


if __name__ == "__main__":
    unittest.main()
