"""Controller-only synthetic receipts. No SDK imports or mutations."""

import base64
import unittest
from unittest.mock import patch
import native221_campaign as campaign


def reply(phase, identity, problem=""):
    name = campaign.CONTROL if phase == "forced" else "sample::test"
    cls, case = name.split("::")
    body = "<failure/>" if phase == "forced" else problem
    xml = f'<testsuites><testsuite><testcase classname="{cls}" name="{case}">{body}</testcase></testsuite></testsuites>'
    return dict(
        phase=phase,
        identity=identity,
        offline_profile="urllib3-2.8.1-offline-no-ipv6-probe",
        hits=int(phase == "mutant"),
        forced=phase == "forced",
        pytest_exit=int(bool(body)),
        passed=int(not body),
        failed=int(bool(body)),
        guard_events=0,
        xml=base64.b64encode(xml.encode()).decode(),
    )


class Controls(unittest.TestCase):
    def test_outcomes_require_dispatch_and_test_call(self):
        for body, expected in (
            ("", "SURVIVED"),
            ("<failure/>", "TEST_FAILURE"),
            ("<error/>", "INCONCLUSIVE"),
            ("<skipped/>", "INCONCLUSIVE"),
        ):
            record = reply("mutant", "case", body)

            def status(data):
                return campaign.classify(data, "mutant", "case", ["sample::test"])[
                    "status"
                ]

            self.assertEqual(status(record), expected)
            self.assertEqual(status(dict(record, hits=0)), "NO_DISPATCH")
            self.assertEqual(status(dict(record, pytest_exit=2)), "INCONCLUSIVE")
            for key, value in [
                ("identity", "other"),
                ("guard_events", 1),
                ("hits", True),
                ("phase", "forced"),
            ]:
                with self.assertRaises(RuntimeError):
                    status(dict(record, **{key: value}))

    def test_forced_must_be_proven(self):
        with self.assertRaises(RuntimeError):
            campaign.classify(
                dict(reply("forced", "fail"), forced=False),
                "forced",
                "fail",
                [campaign.CONTROL],
            )

    @patch("builtins.print")
    def test_single_worker_ledger(self, _):
        state = {"cases": []}
        order = []
        selected = {str(i): str(i) for i in range(222)}

        def execute(phase, identity):
            if phase == "mutant":
                self.assertEqual(saved[-1], (identity, "RESERVED"))
                order.append(identity)
            return reply(phase, identity)

        saved = []

        def save():
            if state["cases"]:
                last = state["cases"][-1]
                saved.append((last["id"], last["status"]))

        campaign.run_once(state, selected, ["sample::test"], execute, save)
        self.assertEqual(order, list(selected))
        self.assertEqual(state["counts"], {"SURVIVED": 222})
        with self.assertRaises(RuntimeError):
            campaign.run_once(state, selected, ["sample::test"], execute, save)

    @patch("builtins.print")
    def test_no_retry_after_timeout(self, _):
        def execute(phase, identity):
            if phase == "mutant":
                raise TimeoutError
            return reply(phase, identity)

        state = {"cases": []}
        with self.assertRaises(TimeoutError):
            campaign.run_once(
                state,
                {str(i): str(i) for i in range(222)},
                ["sample::test"],
                execute,
                lambda: None,
            )
        self.assertEqual([c["status"] for c in state["cases"]], ["RESERVED"])


if __name__ == "__main__":
    unittest.main()
