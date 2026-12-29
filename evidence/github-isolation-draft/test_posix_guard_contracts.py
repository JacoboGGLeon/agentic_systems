"""Synthetic guard controls, mocked hook installation; not OS isolation proof."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('guard_under_test', Path(__file__).resolve().parents[2] / 'scripts/mcp_focal_posix_guard.py')
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class Controls(unittest.TestCase):
    def test_verified_source_compile_without_execution_ignores_pyc(self):
        with tempfile.TemporaryDirectory() as own:
            root = Path(own); path = root / 'agentic_systems'; path.mkdir()
            data = b'raise RuntimeError("MUST_NOT_EXECUTE")\n'
            (path / '__init__.py').write_bytes(data)
            loader = guard.VerifiedSourceLoader('agentic_systems', root, 'agentic_systems/__init__.py', hashlib.sha256(data).hexdigest())
            with patch.object(guard.importlib.machinery.SourceFileLoader, 'get_data', side_effect=AssertionError('cache loader used')):
                code = loader.get_code('agentic_systems')
            self.assertEqual(code.co_filename, str(path / '__init__.py'))
            (path / '__init__.py').write_bytes(b'changed')
            with self.assertRaises(PermissionError): loader.get_code('agentic_systems')

    def test_source_path_denials(self):
        for name in ['../x', '/x', 'x//y', 'C:/x', 'x\\y']:
            with self.subTest(name=name), self.assertRaises(PermissionError):
                guard.checked_source(Path('/irrelevant'), name, '0' * 64)

    def test_unknown_sdk_finder_denies_instead_of_fallback(self):
        finder = guard.BoundSDK(Path('/synthetic'), {})
        with self.assertRaises(PermissionError): finder.find_spec('agentic_systems.unknown')
        self.assertIsNone(finder.find_spec('unrelated'))

    def test_bootstrap_hard_failure(self):
        with patch.object(guard, 'install', side_effect=PermissionError), patch.object(guard.os, '_exit', side_effect=RuntimeError('hardexit')) as exit_call:
            with self.assertRaisesRegex(RuntimeError, 'hardexit'): guard.bootstrap('/synthetic')
            exit_call.assert_called_once_with(86)

    def test_captured_hook_denials_no_real_operations(self):
        with tempfile.TemporaryDirectory() as own:
            root = Path(own); source = root / 'agentic_systems'; source.mkdir()
            files = {}
            for n in range(107):
                name = f'agentic_systems/tiny{n}.py'; (root / name).write_bytes(b'x=1\n'); files[name] = hashlib.sha256(b'x=1\n').hexdigest()
            binding = root / 'binding.json'; binding.write_text(json.dumps({'sdk_root': str(root), 'sources': files}))
            previous = sys.meta_path[:]
            try:
                with patch.object(guard.sys, 'platform', 'linux'), patch.object(guard.os, 'getuid', return_value=65532, create=True), patch.object(guard.sys, 'addaudithook') as hook:
                    guard.install(binding)
                    audit = hook.call_args.args[0]
                for event, args in [('socket.connect', (None, ('192.0.2.1', 9))), ('socket.getaddrinfo', ('example.invalid',)), ('subprocess.Popen', ('anything',)), ('os.fork', ()), ('open', (str(root / '.AWS/config'), 'r', 0)), ('open', (str(root / '.ENV.local'), 'r', 0)), ('open', (str(source / 'tiny0.py'), 'w', os.O_WRONLY)), ('os.remove', (str(source / 'tiny0.py'),))]:
                    with self.subTest(event=event), self.assertRaises(PermissionError): audit(event, args)
                code = compile('x=1', '/outside/agentic_systems/fallback.py', 'exec')
                with self.assertRaises(PermissionError): audit('exec', (code,))
            finally:
                sys.meta_path[:] = previous


if __name__ == '__main__': unittest.main()
