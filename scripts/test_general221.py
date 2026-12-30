"""Offline unit tests for the trusted controller. No SDK, Docker or variant execution."""

import base64
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import general221_preflight as gate
from general221_worker import validate_request

ROOT = gate.ROOT


class Preflight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (ROOT / gate.INPUT).read_bytes().replace(b"\r\n", b"\n")
        assert gate.sha(data) == gate.PIN
        cls.info = json.loads(data)
        cls.policy = json.loads(
            (ROOT / "mutation-equivalents.json").read_text(encoding="utf8")
        )
        cls.config = tomllib.loads(
            (ROOT / "pyproject.toml").read_text(encoding="utf8")
        )["tool"]["mutmut"]

    def test_covered_inventory_and_approved_pairs(self):
        self.assertEqual(
            len(gate.validate_policy(self.policy, self.config, self.info)), 7
        )
        self.assertEqual(sum(gate.COUNTS.values()), 2493)
        for change in ("scope", "digest", "coverage", "tool", "missing", "duplicate"):
            config, policy, info = map(deepcopy, (self.config, self.policy, self.info))
            if change == "scope":
                policy["mutants_by_file"]["src/agentic_systems/_contracts.py"] = 615
            elif change == "digest":
                policy["equivalents"][0]["reviewed_diff"] += " "
            elif change == "coverage":
                config["mutate_only_covered_lines"] = False
            elif change == "tool":
                policy["versions"]["mutmut"] = "3.10.0"
            elif change == "missing":
                info["coverage"].popitem()
            else:
                policy["equivalents"][1] = policy["equivalents"][0]
            with self.subTest(change), self.assertRaises(ValueError):
                gate.validate_policy(policy, config, info)

    def test_closed_requirements(self):
        original = (ROOT / gate.LOCK).read_text()
        result = gate.requirements(original, self.info["tool_lock"])
        self.assertNotIn(b"mutmut==3.10.0", result)
        self.assertIn(b"mutmut==3.8.1", result)
        with self.assertRaises((ValueError, SystemExit)):
            gate.requirements(original, self.info["tool_lock"] + "--index-url bad\n")

    def test_serial_partitions_are_disjoint_and_exhaustive(self):
        cases = {f"case{i}": str(i) for i in range(2493)}
        parts = [gate.campaign.partition(cases, i) for i in range(5)]
        self.assertEqual([len(p) for p in parts], [499, 499, 499, 498, 498])
        self.assertEqual({k: v for p in parts for k, v in p.items()}, cases)
        for invalid in (-1, 5, None, True):
            with self.assertRaises(ValueError):
                gate.campaign.partition(cases, invalid)
        with self.assertRaises(ValueError):
            gate.campaign.partition({}, 0)

    def test_deadline_last_preserves_case_identity_and_partition(self):
        key = gate.campaign.DEADLINE_CASE
        cases = {"a": "1", key: "2", "c": "3"}
        ordered = gate.campaign.deadline_last(cases)
        self.assertEqual(cases, ordered)
        self.assertEqual(list(ordered), ["a", "c", key])
        self.assertEqual(gate.campaign.deadline_last({"a": "1"}), {"a": "1"})

    def test_reservation_fence(self):
        cases = {f"case{i}": str(i) for i in range(2493)}
        ordered = sorted(cases)
        prior = set(ordered[::5] + ordered[1::5] + ordered[2::5] + ordered[3::5][:43])
        untouched = set(ordered) - prior
        with self.assertRaises(ValueError):
            gate.campaign.remaining(cases, 3)
        with (
            patch.object(
                gate.campaign, "RESERVED", gate.sha(json.dumps(sorted(prior)).encode())
            ),
            patch.object(
                gate.campaign,
                "UNTOUCHED",
                gate.sha(json.dumps(sorted(untouched)).encode()),
            ),
        ):
            with self.assertRaises(ValueError):
                gate.campaign.remaining(cases, 0)
            parts = [gate.campaign.remaining(cases, i) for i in range(3, 5)]
            self.assertEqual([len(p) for p in parts], [455, 498])
            self.assertEqual(set().union(*parts), untouched)
            self.assertFalse(set().union(*parts) & prior)

    def test_worker_checks_readonly_selection(self):
        with patch.object(Path, "read_bytes", return_value=b'["fixture"]'):
            request = dict(phase="mutant", nonce="n", identity="fixture")
            self.assertEqual(validate_request(request), "mutant")
            for key in ("other", "fail", "", [], None):
                with self.assertRaises(ValueError):
                    validate_request(dict(request, identity=key))

    def test_single_attempt_records_before_failure(self):
        rows = []

        def fail(identity):
            self.assertEqual(rows, [dict(event="reserve", id="one", diff_sha256="a")])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            gate.campaign.measure_once({"one": "a", "two": "b"}, [], fail, rows.append)
        self.assertEqual(len(rows), 1)

    def test_prior_control_attestation(self):
        receipt = dict(
            generated_hashes=gate.campaign.GENERATED,
            baseline_tests=107,
            linked_to_smoke=2493,
            associations={"a": ["test"]},
            clean=dict(status="CLEAN"),
            forced=dict(status="FORCED_CONFIRMED"),
        )
        with self.assertRaises(ValueError):
            gate.campaign.validate_controls(receipt)
        with patch.object(
            gate.campaign,
            "ASSOCIATIONS",
            gate.sha(json.dumps(receipt["associations"]).encode()),
        ):
            gate.campaign.validate_controls(receipt)
            for key in receipt:
                with self.assertRaises(ValueError):
                    wrong = dict(status="invalid") if key in ("clean", "forced") else 0
                    gate.campaign.validate_controls({**receipt, key: wrong})

    def test_no_business_selector(self):
        for phase, identity in [
            ("baseline", None),
            ("catalogue", None),
            ("clean", ""),
            ("forced", "fail"),
        ]:
            request = dict(phase=phase, nonce="fixture")
            if phase == "catalogue":
                request["module"] = "_contracts"
            if identity is not None:
                request["identity"] = identity
            self.assertEqual(validate_request(request), phase)
            for wrong in ("mutant", "x__mutmut_1", "stats"):
                with self.assertRaises(ValueError):
                    validate_request(dict(request, identity=wrong))
        with self.assertRaises(ValueError):
            validate_request(dict(phase="mutant", nonce="fixture", identity=""))

    def test_catalogue_requires_a_single_known_module(self):
        for module in ("", "_tools", "../_results", "_results.py", None):
            with self.assertRaises(ValueError):
                validate_request(dict(phase="catalogue", nonce="n", module=module))
        with self.assertRaises(ValueError):
            validate_request(dict(phase="catalogue", nonce="n"))

    def test_module_attestation_and_one_attempt(self):
        def reply(name, phase, *, module):
            self.assertEqual(phase, "catalogue")
            return dict(
                module=module,
                generated_hashes={module: "1" * 64},
                payload={module: "opaque"},
                rows=[
                    dict(
                        id=f"agentic_systems.{module}.x_f__mutmut_1",
                        diff_sha256="2" * 64,
                    )
                ],
            )

        expected = {f"agentic_systems.{m}.x_f__mutmut_1": "2" * 64 for m in gate.STEMS}
        with (
            patch.object(
                gate,
                "INVENTORY_SHA",
                gate.sha(json.dumps(expected, sort_keys=True).encode()),
            ),
            patch.object(gate, "COUNTS", dict.fromkeys(gate.STEMS, 1)),
            patch.object(gate, "isolated", side_effect=reply) as execute,
        ):
            hashes, payload, rows = gate.collect_inventory("fixture", set())
            self.assertEqual(len(rows), 3)
            self.assertEqual(set(hashes), set(payload))
            self.assertEqual(
                [call.kwargs["module"] for call in execute.call_args_list],
                list(gate.STEMS),
            )
        with patch.object(
            gate,
            "isolated",
            return_value=reply("fixture", "catalogue", module="_results"),
        ) as execute:
            with self.assertRaises(ValueError):
                gate.collect_inventory("fixture", set())
            self.assertEqual(execute.call_count, 1)

    def test_exact_rows_and_pairs(self):
        digest = "1" * 64
        first = "agentic_systems._contracts.x_demo__mutmut_1"
        rows = [
            {"id": first, "diff_sha256": digest},
            {"id": first[:-1] + "2", "diff_sha256": "2" * 64},
        ]
        pairs = {("src/agentic_systems/_contracts.py", digest)}
        expected = {r["id"]: r["diff_sha256"] for r in rows}
        with (
            patch.object(gate, "COUNTS", {"_contracts": 2}),
            patch.object(
                gate,
                "INVENTORY_SHA",
                gate.sha(json.dumps(expected, sort_keys=True).encode()),
            ),
        ):
            self.assertEqual(len(gate.inventory(rows, pairs)), 2)
            for bad in [
                [rows[0], dict(rows[1], diff_sha256="3" * 64)],
                [rows[0], dict(rows[1], id=first[:-1] + "3")],
                rows[:1],
                rows[:1] * 2,
                [dict(rows[0], diff_sha256="0" * 64), rows[1]],
                [rows[0], dict(rows[1], diff_sha256=digest)],
                [rows[0], dict(rows[1], id="elsewhere")],
            ]:
                with self.assertRaises(ValueError):
                    gate.inventory(bad, pairs)

    def test_exact_test_nodes(self):
        nodes = self.info["baseline_nodes"]
        self.assertEqual(len(nodes), 107)
        xml = "".join(
            '<testcase classname="%s" name="%s"/>' % tuple(n.split("::", 1))
            for n in nodes
        )

        def check(cases):
            return gate.original(
                dict(
                    offline_profile="urllib3-2.8.1-offline-no-ipv6-probe",
                    xml=base64.b64encode(
                        ("<testsuite>" + cases + "</testsuite>").encode()
                    ),
                ),
                nodes,
            )

        self.assertEqual(len(check(xml)), 64)
        for bad in [xml.replace("/>", "><skipped/></testcase>", 1), xml + xml, ""]:
            with self.assertRaises(ValueError):
                check(bad)

    def test_association_scope(self):
        keys = ["agentic_systems." + stem + ".x_demo" for stem in gate.STEMS]
        rows = [k + "__mutmut_1" for k in keys] + [keys[0] + "_extra__mutmut_2"]
        links = {k: ["test"] for k in keys}
        with self.assertRaises(ValueError):
            gate.links(links, rows, ["test"])
        links[keys[0] + "_extra"] = ["test"]
        self.assertEqual(gate.links(links, rows, ["test"]), 4)
        with self.assertRaises(ValueError):
            gate.links(links, rows, ["other"])
        links.pop(keys[0])
        with self.assertRaises(ValueError):
            gate.links(links, rows, ["test"])

    def test_workflow_denies_retries_and_wrong_revision(self):
        env = dict(
            GITHUB_RUN_ID="137",
            GENERAL_PART="3",
            GITHUB_RUN_ATTEMPT="1",
            APPROVED_PARENT=gate.PARENT,
            GITHUB_EVENT_NAME="push",
            GITHUB_REF="refs/heads/tmp/native221-catalogue",
            GITHUB_REPOSITORY="JacoboGGLeon/agentic_systems",
        )
        with (
            patch.object(gate, "preflight") as runner,
            patch.object(gate.sys, "argv", ["test", "--campaign"]),
        ):
            for field in env:
                with (
                    self.subTest(field),
                    patch.dict(gate.os.environ, {**env, field: "wrong"}),
                    self.assertRaises(ValueError),
                ):
                    gate.main()
            with (
                patch.dict(gate.os.environ, env),
                patch.object(gate.sys, "argv", ["test", "--invalid"]),
                self.assertRaises(ValueError),
            ):
                gate.main()
            runner.assert_not_called()

    def test_sentinel_is_one_real_test_failure_not_collection_or_dispatch(self):
        node = "test_configuration_contracts::" + gate.CONTROL

        def synthetic(tag):
            data = f'<testsuite><testcase classname="test_configuration_contracts" name="{gate.CONTROL}"><{tag}/></testcase></testsuite>'
            return dict(
                phase="forced",
                identity="fail",
                guard_events=0,
                offline_profile="urllib3-2.8.1-offline-no-ipv6-probe",
                xml=base64.b64encode(data.encode()),
                pytest_exit=1,
                failed=1,
                passed=0,
                hits=0,
                forced=True,
            )

        def check(reply):
            return gate.classify(reply, "forced", "fail", [node], control=node)

        self.assertEqual(check(synthetic("failure"))["status"], "FORCED_CONFIRMED")
        for wrong in [
            synthetic("error"),
            synthetic("skipped"),
            dict(synthetic("failure"), hits=1),
            dict(synthetic("failure"), forced=False),
            dict(synthetic("failure"), pytest_exit=3),
        ]:
            with self.assertRaises(RuntimeError):
                check(wrong)

    def test_image_contains_only_fixed_files(self):
        def fake_run(cmd, **kwargs):
            if cmd[0] != "docker":
                directory = Path(cmd[cmd.index("--dest") + 1])
                for i in range(63):
                    (directory / f"{i}.whl").touch()
            else:
                self.assertIn("--network=none", cmd)

        with (
            tempfile.TemporaryDirectory() as folder,
            patch("native221_preflight.subprocess.run", fake_run),
        ):
            tmp = Path(folder)
            paths = [
                *gate.PROJECT_TESTS,
                "scripts/native221_probe.py",
                "scripts/native221_worker.py",
                "scripts/native221_guard.py",
                "scripts/native221_os.py",
                "scripts/native221_offline.py",
                "scripts/native221_diagnostics.py",
                "scripts/native221_campaign.py",
                "mutation-equivalents.json",
            ]
            paths.append("pyproject.toml")
            paths.extend(k for k in self.info["files"] if k.startswith("src/"))
            manifest = {k: gate.sha((ROOT / k).read_bytes()) for k in paths}
            gate.build(
                tmp,
                "fixture",
                manifest,
                requirements=b"fixture",
                project_tests=gate.PROJECT_TESTS,
                extra_files={"general221_worker.py": b"fixture"},
            )
            policy = tmp / "policy"
            self.assertEqual(
                set(p.name for p in policy.iterdir()),
                {
                    "native221_guard.py",
                    "native221_os.py",
                    "native221_worker.py",
                    "native221_diagnostics.py",
                    "native221_offline.py",
                    "native221_probe.py",
                    "general221_worker.py",
                    "baseline.json",
                    "catalogue.json",
                    "project",
                },
            )
            self.assertEqual(
                {
                    p.relative_to(policy / "project").as_posix()
                    for p in (policy / "project/tests").rglob("*.py")
                },
                set(gate.PROJECT_TESTS),
            )
            self.assertEqual(
                len(json.loads((policy / "baseline.json").read_text())["sources"]), 105
            )
            self.assertIn(
                '"/opt/general221_worker.py"', (tmp / "Dockerfile").read_text()
            )


if __name__ == "__main__":
    unittest.main()
