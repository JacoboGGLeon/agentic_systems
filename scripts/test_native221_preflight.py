"""Benign helper tests: all process interactions mocked, no Docker/SDK."""

import json
from types import SimpleNamespace
from native221_diagnostics import Diagnosis, validated
import hashlib
import base64
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import native221_preflight as prepare


def safe_item():
    return {
        "HostConfig": {
            "NetworkMode": "none",
            "Privileged": False,
            "ReadonlyRootfs": True,
            "CapDrop": ["ALL"],
            "CapAdd": [],
            "Binds": [],
            "Devices": [],
            "PidMode": "",
            "SecurityOpt": ["no-new-privileges:true"],
        },
        "Config": {"User": "65532:65532"},
        "Mounts": [],
    }


class Contracts(unittest.TestCase):
    def test_exact_hashed_lock(self):
        prepare.validate_lock(
            "pytest==9.2.0 --hash=sha256:" + "a" * 64, {"pytest": "9.2.0"}
        )
        prepare.validate_lock(
            "pytest==9.2.0 \\\n    --hash=sha256:" + "a" * 64, {"pytest": "9.2.0"}
        )

    def test_lock_directives_urls_markers_and_unhashed_reject(self):
        for line in [
            "-r other",
            "-c other",
            "--index-url https://example.invalid",
            "-e .",
            "x @ https://example.invalid/x.whl",
            'x==1; python_version>"3"',
            "--find-links /tmp",
            "x==1",
            "x>=1 --hash=sha256:" + "a" * 64,
        ]:
            with self.subTest(line=line), self.assertRaises(SystemExit):
                prepare.validate_lock(line, {})

    def test_misleading_name_does_not_satisfy_pin(self):
        with self.assertRaises(SystemExit):
            prepare.validate_lock(
                "notpytest==9.2.0 --hash=sha256:" + "a" * 64, {"pytest": "9.2.0"}
            )

    def test_member_positive_and_hash_drift(self):
        with tempfile.TemporaryDirectory() as own:
            root = Path(own)
            (root / "a").write_bytes(b"public")
            prepare.verify_member(root, "a", hashlib.sha256(b"public").hexdigest())
            with self.assertRaises(SystemExit):
                prepare.verify_member(root, "a", "0" * 64)

    def test_traversal_private_and_absolute_members_reject(self):
        for name in ["../a", "/a", "C:/a", "a\\b", ".env", ".git/config", "a//b"]:
            with self.subTest(name=name), self.assertRaises(SystemExit):
                prepare.verify_member(Path("/irrelevant"), name, "0" * 64)

    def test_cleanup_wrong_identity_never_calls_docker(self):
        with patch.object(prepare.subprocess, "check_output") as call:
            for name in [
                "jsonschema",
                "native221-preflight-",
                "native221-preflight-1-2;bad",
            ]:
                with self.assertRaises(SystemExit):
                    prepare.cleanup(name)
            call.assert_not_called()

    def test_cleanup_removes_exact_name_and_verifies_absence(self):
        with (
            patch.object(prepare.subprocess, "check_output", side_effect=[b"id", b""]),
            patch.object(prepare.subprocess, "run") as run,
        ):
            prepare.cleanup("native221-preflight-123-1")
            self.assertEqual(
                run.call_args.args[0],
                ["docker", "rm", "-f", "native221-preflight-123-1"],
            )

    def test_cleanup_remaining_is_failure(self):
        with (
            patch.object(
                prepare.subprocess, "check_output", side_effect=[b"id", b"id"]
            ),
            patch.object(prepare.subprocess, "run"),
            self.assertRaises(SystemExit),
        ):
            prepare.cleanup("native221-preflight-123-1")

    def test_inspect_positive(self):
        prepare.validate_container(safe_item())

    def test_inspect_rejects_relaxations(self):
        for key, value in [
            ("NetworkMode", "host"),
            ("Privileged", True),
            ("ReadonlyRootfs", False),
            ("CapDrop", []),
            ("CapAdd", ["SYS_ADMIN"]),
            ("Binds", ["/host:/host"]),
            ("Devices", ["x"]),
            ("PidMode", "host"),
            ("SecurityOpt", []),
        ]:
            item = safe_item()
            item["HostConfig"][key] = value
            with self.subTest(key=key), self.assertRaises(SystemExit):
                prepare.validate_container(item)
        for item in [
            dict(safe_item(), Config={"User": "0"}),
            dict(safe_item(), Mounts=[{"Type": "bind", "Destination": "/host"}]),
        ]:
            with self.assertRaises(SystemExit):
                prepare.validate_container(item)

    def test_timeout_kills_only_owned_launcher(self):
        process = Mock()
        process.stdout = Mock()
        process.poll.return_value = None
        selector = Mock()
        selector.get_map.return_value = True
        with (
            patch.object(prepare.subprocess, "Popen", return_value=process),
            patch.object(prepare.selectors, "DefaultSelector", return_value=selector),
            patch.object(prepare.time, "monotonic", side_effect=[0, 241]),
            self.assertRaises(RuntimeError),
        ):
            prepare.bounded_start(
                "native221-preflight-123-1", {"phase": "baseline", "nonce": "test"}
            )
        process.kill.assert_called_once()

    def test_output_limit_kills_only_owned_launcher(self):
        process = Mock()
        process.stdout = Mock()
        process.poll.return_value = None
        selector = Mock()
        selector.get_map.return_value = True
        selector.select.return_value = [(Mock(fd=7), None)]
        with (
            patch.object(prepare.subprocess, "Popen", return_value=process),
            patch.object(prepare.selectors, "DefaultSelector", return_value=selector),
            patch.object(prepare.time, "monotonic", side_effect=[0, 1]),
            patch.object(prepare.os, "read", return_value=b"x" * (8 * 1048576 + 1)),
            self.assertRaises(RuntimeError),
        ):
            prepare.bounded_start(
                "native221-preflight-123-1", {"phase": "baseline", "nonce": "test"}
            )
        process.kill.assert_called_once()

    def test_no_mutation_or_unapproved_phase(self):
        with patch.object(prepare.subprocess, "run") as launch:
            for phase in ("mutant", "pilot", "forced", "unknown"):
                with self.assertRaises(ValueError):
                    prepare.isolated("native221-preflight-123-1", phase)
            launch.assert_not_called()

    def test_xml_requires_all_103_distinct_and_passed(self):
        def report(cases):
            return {
                "xml": base64.b64encode(
                    ("<testsuites>" + cases + "</testsuites>").encode()
                ).decode()
            }

        cases = [
            f'<testcase classname="native" name="c{i}"></testcase>' for i in range(103)
        ]
        valid = "".join(cases)
        self.assertEqual(len(prepare.baseline_digest(report(valid))), 64)
        for invalid in [
            "".join(cases[:-1]),
            cases[0] * 103,
            *[
                valid.replace("</testcase>", f"<{kind}/></testcase>", 1)
                for kind in ("skipped", "error", "failure")
            ],
        ]:
            with self.assertRaises(ValueError):
                prepare.baseline_digest(report(invalid))

    def test_strict_envelope(self):
        with self.assertRaises(ValueError):
            prepare.unique_object([("nonce", "n"), ("nonce", "n")])
        with self.assertRaises(ValueError):
            prepare.reject_constant("NaN")


class DiagnosticTests(unittest.TestCase):
    def test_exception_and_denial_are_distinct_and_redacted(self):
        diag = Diagnosis()
        diag.stage = "pytest"
        diag.guard = SimpleNamespace(
            violations=["process or native-loader denied"], denial_event="ctypes.dlopen"
        )
        try:
            raise PermissionError("SECRET_SENTINEL ::warning::")
        except PermissionError as exc:
            diag.pytest_exception_interact(
                None,
                SimpleNamespace(when="collect", excinfo=SimpleNamespace(value=exc)),
                None,
            )
        diag.code = 2
        result = validated(diag.failure(RuntimeError("SECRET_SENTINEL")))
        self.assertEqual(result["event"], "ctypes.dlopen")
        self.assertEqual(result["pytest_exception"], "PermissionError")
        self.assertEqual(result["pytest_phase"], "collect")
        self.assertNotIn("SECRET_SENTINEL", json.dumps(result))
        self.assertNotIn("::", json.dumps(result))

    def test_reject_untrusted_values(self):
        data = Diagnosis().failure(ValueError())
        for changes in (
            dict(passed=True),
            dict(stage="::error::"),
            dict(denials=-1),
            dict(event="untrusted"),
            dict(frames=[["/private/file", 1]]),
            dict(frames=[["other", 42]] * 9),
            dict(extra="unexpected"),
        ):
            with self.assertRaises(ValueError):
                validated(dict(data, **changes))

    def test_failure_receipt_does_not_enable_success(self):
        request = dict(phase="baseline", nonce="abc")
        msg = dict(request, failure=Diagnosis().failure(RuntimeError()))
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(prepare.os.environ, RUNNER_TEMP=folder, GITHUB_SHA="fixture"),
        ):
            for raw, payload in [
                (0, msg),
                (86, dict(msg, nonce="bad")),
                (86, dict(msg, phase="catalogue")),
                (86, dict(msg, extra=1)),
            ]:
                with self.assertRaises(RuntimeError):
                    prepare.reject_failure(payload, raw, request)
            self.assertFalse(list(Path(folder).iterdir()))
            with (
                self.assertRaisesRegex(RuntimeError, "exit 86"),
                patch("builtins.print"),
            ):
                prepare.reject_failure(msg, 86, request)
            data = json.loads((Path(folder) / "native221-diagnostic.json").read_bytes())
            self.assertEqual(data["exit_code"], 86)
            self.assertEqual(data["mutants_executed"], 0)

    def test_os_reason_allowlist(self):
        diag = Diagnosis()
        diag.stage = "os"
        self.assertEqual(
            diag.failure(SystemExit("PREFLIGHT_FAIL:DNS"))["os_check"], "DNS"
        )
        self.assertEqual(
            diag.failure(SystemExit("SECRET_SENTINEL"))["os_check"], "none"
        )


class OfflineImportTests(unittest.TestCase):
    def exercise(self, mode):
        import native221_offline as offline

        guard = SimpleNamespace(generation=mode == "catalogue", violations=[])
        modules = {"urllib3": object()} if mode == "preloaded" else {}
        fake_socket = SimpleNamespace(has_ipv6=True)
        dist = SimpleNamespace(version="2.8.1", locate_file=lambda path: __file__)

        def load(name):
            self.assertFalse(fake_socket.has_ipv6)
            if mode == "error":
                raise ImportError
            if mode == "denied":
                guard.violations.append("blocked")
            modules["urllib3"] = SimpleNamespace(__file__=__file__)
            modules[name] = SimpleNamespace(
                __file__=__file__, HAS_IPV6=mode == "unexpected"
            )
            return modules[name]

        with (
            patch.object(offline, "socket", fake_socket),
            patch.object(offline, "sys", SimpleNamespace(modules=modules)),
            patch.object(offline, "distribution", return_value=dist),
            patch.object(offline, "importlib", SimpleNamespace(import_module=load)),
        ):
            try:
                return offline.prepare_baseline(guard)
            finally:
                self.assertIs(fake_socket.has_ipv6, True)
                if mode == "denied":
                    self.assertEqual(guard.violations, ["blocked"])

    def test_scoped_import(self):
        self.assertEqual(self.exercise("ok"), "urllib3-2.8.1-offline-no-ipv6-probe")

    def test_restore_on_failed_import(self):
        with self.assertRaises(ImportError):
            self.exercise("error")

    def test_reject_wrong_phase_cache_probe_or_denial(self):
        for mode in ("catalogue", "preloaded", "unexpected", "denied"):
            with self.subTest(mode=mode), self.assertRaises(RuntimeError):
                self.exercise(mode)


if __name__ == "__main__":
    unittest.main()
