"""Synthetic parent/matcher controls, no official generation or SDK execution."""
import ast
import base64
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import os
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'


def module(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + '.py'))
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


parent = module('mcp_focal_parent')
matcher = module('mcp_focal_catalogue')
approval = module('mcp_focal_approval')


def encoded(cases):
    return base64.b64encode(('<testsuites><testsuite>' + cases + '</testsuite></testsuites>').encode()).decode()


class Protocol(unittest.TestCase):
    def test_approval_empty_history_and_run_retry_deny(self):
        with tempfile.TemporaryDirectory() as own:
            root = Path(own); (root / 'quality').mkdir()
            (root / 'quality/mcp-isolation-binding.json').write_text(json.dumps({'pilot_enabled': True, 'approved_reviewer_ids': [99]}))
            env = {'GITHUB_JOB': 'pilot', 'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_REPOSITORY': 'owner/repo', 'GITHUB_RUN_ID': '123'}
            with patch.object(approval, 'ROOT', root), patch.dict(os.environ, env, clear=True), patch.object(approval, 'api', return_value=[]) as api:
                with self.assertRaises(RuntimeError): approval.main()
                api.assert_called_once()
            env['GITHUB_RUN_ATTEMPT'] = '2'
            with patch.object(approval, 'ROOT', root), patch.dict(os.environ, env, clear=True), patch.object(approval, 'api') as api:
                with self.assertRaises(RuntimeError): approval.main()
                api.assert_not_called()

    def test_receipt_sha_mismatch_denies_before_parse(self):
        with tempfile.TemporaryDirectory() as own:
            target = Path(own) / 'mcp-approved-preflight'; target.mkdir(); (target / 'receipt.json').write_text('{}')
            with patch.dict(os.environ, {'APPROVED_PREFLIGHT_SHA': '0' * 64, 'RUNNER_TEMP': own}, clear=True), self.assertRaises(RuntimeError):
                approval.previous_receipt()
    def test_ledger_consumes_before_attempt_and_no_retry(self):
        with tempfile.TemporaryDirectory() as own:
            path = Path(own) / 'ledger.json'; path.write_text('{"attempted":[]}')
            parent.claim(path, 'current-1')
            self.assertEqual(json.loads(path.read_text())['attempted'], ['current-1'])
            with self.assertRaises(RuntimeError): parent.claim(path, 'current-1')
            for n in range(2, 5): parent.claim(path, 'current-' + str(n))
            with self.assertRaises(RuntimeError): parent.claim(path, 'current-5')

    def test_baseline_exact_two_cases(self):
        cases = ''.join('<testcase name="' + n.split('::')[1] + '"/>' for n in parent.NODES)
        self.assertEqual(parent.junit(encoded(cases), 0, 'clean')['failures'], 0)
        with self.assertRaises(RuntimeError): parent.junit(encoded(cases), 1, 'clean')

    def test_forced_real_class_and_absolute_source_required(self):
        name = parent.NODES[0].split('::')[1]
        text = (
            f'File "/opt/project/mutants/{parent.FILE}", line 94, in {name}\n'
            'File "/site/mutmut/mutation/trampoline.py", line 203, in _trampoline_wrapper\n'
            'File "/site/mutmut/mutation/trampoline.py", line 117, in trampoline\n'
            'mutmut.core.MutmutProgrammaticFailException: forced'
        )
        good = '<testcase name="' + name + '"><failure>' + text + '</failure></testcase>'
        generated = 'a' * 64
        origin = {
            'node': parent.NODES[0], 'source': '/opt/project/mutants/src/agentic_systems/_mcp.py',
            'original': 'x__validate__mutmut_orig', 'sha256': generated,
            'trampoline_sha256': '4cde874fdaff0f765213f3546537e614eda58677b76397963bc1e68de59694e4',
        }

        def verify(xml, records):
            return parent.junit(encoded(xml), 1, 'forced', origins=records, generated_sha=generated)

        self.assertEqual(verify(good, [origin])['forced_origin'], [origin])
        for bad in [good.replace('MutmutProgrammaticFailException', 'AssertionError'),
                    good.replace('/opt/project/', '/other/'), good.replace('failure', 'error'),
                    good.replace('trampoline.py', 'untrusted.py'), good.replace('_trampoline_wrapper', 'other')]:
            with self.assertRaises(RuntimeError): verify(bad, [origin])
        for records in [None, [], [origin, origin], *[[{**origin, k: 'wrong'}] for k in origin]]:
            with self.assertRaises(RuntimeError): verify(good, records)
        # A plausible XML path and exception alone never establish provenance.
        with self.assertRaises(RuntimeError): verify(good.replace(text, origin['source'] + text), [])

    def test_exit_types_and_no_tests_not_kills(self):
        for raw in [True, None, 2, 3, 33, 35, 36, 86]:
            with self.subTest(raw=raw), self.assertRaises(RuntimeError): parent.junit(encoded(''), raw, 'mutant')

    def test_one_behavior_failure_preserves_raw_one(self):
        case = '<testcase name="' + parent.NODES[1].split('::')[1] + '"><failure>assert result</failure></testcase>'
        self.assertEqual(parent.junit(encoded(case), 1, 'mutant')['raw_exit'], 1)
        with self.assertRaises(RuntimeError): parent.junit(encoded(case), 0, 'mutant')

    def test_model_dump_complete_statement_one_edit(self):
        diff = '--- a\n+++ b\n@@\n- return self._submit("call", (name, payload.model_dump(mode="json"),\n+ return self._submit("call", (name, payload.model_dump(mode=None),\n      descriptor["inputSchema"], descriptor["outputSchema"]))'
        self.assertIsNotNone(matcher.delta_key(diff, True))
        evil = diff.replace('+ return self._submit', '+ return evil() or self._submit')
        self.assertIsNone(matcher.delta_key(evil, True))

    def test_selector_unique_current_ids_never_old_suffix_assumption(self):
        diff = '--- a\n+++ b\n- value = 1\n+ value = None'
        key = matcher.delta_key(diff)
        refs = {'source_mcp_sha256': 'source', 'rows': []}; rows = []
        for n in range(4):
            refs['rows'].append({'removed_AST_sha256': key[0], 'added_AST_sha256': key[1],
                'current_function_AST_sha256': str(n), 'historical_reference_only': 'old-' + str(n), 'semantic_match_scope': 'assignment'})
            rows.append({'id': 'fresh-' + str(n + 100), 'diff': diff, 'original_function_AST_sha256': str(n)})
        self.assertEqual([r['current_id'] for r in matcher.match_four(rows, refs, 'source')], ['fresh-' + str(n + 100) for n in range(4)])
        with self.assertRaises(ValueError): matcher.match_four(rows + [rows[0]], refs, 'source')
        with self.assertRaises(ValueError): matcher.match_four(rows, refs, 'changed')


if __name__ == '__main__': unittest.main()
