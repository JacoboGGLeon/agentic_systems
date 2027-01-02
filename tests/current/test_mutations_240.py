"""Regression checks for the 2.4 diagnostic verifier. Never launch a mutant."""
import base64
import importlib.util
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    'verify_mutations_240', Path(__file__).resolve().parents[2] / 'scripts/verify_mutations_240.py')
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)


@pytest.mark.parametrize('index,mode', [(1, None), (2, 'XXjsonXX'), (3, 'JSON')])
def test_json_evidence_demands_matching_observation(index, mode):
    message = f'AssertionError: Selected MCP model_dump expected exactly one mode="json", observed {[mode]!r}'
    failure = ET.Element('failure', message=message)
    failure.text = '_assert_selected_dump(modes, days)\n' + message
    verifier.check_json_observation(verifier.IDS[index], failure)
    with pytest.raises(ValueError, match='exact mode'):
        verifier.check_json_observation(verifier.IDS[1 + index % 3], failure)
    failure.text += '\nMCP call failed or deadline exceeded'
    with pytest.raises(ValueError, match='Ambiguous'):
        verifier.check_json_observation(verifier.IDS[index], failure)
    failure.set('message', 'AssertionError: assert (False)')
    with pytest.raises(ValueError, match='exact mode'):
        verifier.check_json_observation(verifier.IDS[index], failure)


def test_untrusted_input_rejected_before_decoding(tmp_path):
    (tmp_path / 'catalogue').mkdir()
    (tmp_path / 'catalogue/catalogue.json').write_bytes(b'{}')
    with pytest.raises(ValueError, match='Untrusted evidence'):
        verifier.read_evidence(tmp_path)


def test_diagnostic_never_authorizes_release(monkeypatch):
    report = dict(candidate=verifier.BASE, changed_tests=[], unresolved=3101, credited=0, release_ready=False)
    monkeypatch.setattr(verifier, 'verify_adjudication', lambda _: report)
    with pytest.raises(ValueError, match='3101 unresolved'):
        verifier.verify_delivery(None, verifier.BASE, {'release': '2.4.0'})
    report['changed_tests'] = [verifier.TEST]
    with pytest.raises(ValueError, match='test profile'):
        verifier.verify_delivery(None, verifier.BASE, {'release': '2.4.0'})


@pytest.mark.parametrize('fault', ['none', 'error', 'skipped', 'duplicate', 'wrong_class', 'marker', 'digest'])
def test_clean_control_rejects_spurious_success(fault):
    node = verifier.NODES[0]
    classname = 'tests.mcp240.test_tool_binding_contracts'
    child = f'<{fault}/>' if fault in {'error', 'skipped'} else ''
    if fault == 'wrong_class':
        classname = 'unrelated'
    case = f'<testcase classname="{classname}" name="{node}">{child}</testcase>'
    data = ('<testsuites><testsuite errors="0" skipped="0" failures="0" tests="1">'
            + case * (2 if fault == 'duplicate' else 1) + '</testsuite></testsuites>').encode()
    record = dict(phase='clean', raw_exit=0, marker='wrong' if fault == 'marker' else '',
                  dispatch_origin=[], forced_origin=[], xml_base64=base64.b64encode(data))
    result = dict(names=[node], raw_exit=0, failures=0, XML_sha256='' if fault == 'digest' else verifier.sha(data))
    if fault == 'none':
        verifier.check_xml(record, result, 'clean', [node], '')
    else:
        with pytest.raises(ValueError):
            verifier.check_xml(record, result, 'clean', [node], '')


@pytest.mark.parametrize('malformed', [
    'raise TypeError(f"{key}")', 'raise TypeError(name)', 'raise TypeError("bad") from None',
    'raise TypeError("one", "two")', 'raise TypeError(str("bad"))',
])
def test_literal_rule_rejects_nonliteral_or_ambiguous_changes(malformed):
    with pytest.raises((ValueError, SyntaxError)):
        verifier._raise_literal(malformed)


@pytest.mark.parametrize('fault', ['attempt', 'count', 'line', 'cursor'])
def test_extra_attempt_requires_the_precise_record(fault):
    identity = 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_140'
    row = dict(removed='["old"]', added='["new"]', module=verifier.MODULE,
               finding='ATTEMPT_BEFORE_VALIDATION', review_group='DIRECT_CONTRACT')
    failure = ET.Element('failure')
    failure.text = "assert attempts == expected\nLeft contains one more item: ('discover_resources', '1')"
    assert verifier._causal_result(identity, row, 'a\nb\nc\n-old\n+new', failure) == 'EXTRA_ATTEMPT_CONFIRMED'
    old, new = {'attempt': ('discover_resources', 'discover'), 'count': ('one', 'two'),
                'line': ('attempts', 'pages'), 'cursor': ("'1'", "'2'")}[fault]
    failure.text = failure.text.replace(old, new)
    with pytest.raises(ValueError, match='extra attempt'):
        verifier._causal_result(identity, row, 'a\nb\nc\n-old\n+new', failure)


def test_review_is_bound_to_release_candidate(monkeypatch):
    monkeypatch.setattr(verifier, 'verify_adjudication', lambda _: pytest.fail('read unrelated evidence'))
    with pytest.raises(ValueError, match='Wrong release candidate'):
        verifier.verify_delivery(None, '0' * 40, {'release': '2.4.0'})


@pytest.mark.parametrize('number', [10, 11])
def test_memory_error_is_bound_to_exact_key(number):
    identity = 'agentic_systems._context.xǁMemoryǁremember__mutmut_' + str(number)
    assert verifier._native_error(identity, verifier._MEMORY_ERRORS[number])
    assert not verifier._native_error(identity, verifier._MEMORY_ERRORS[21 - number])


@pytest.mark.parametrize("data,allowed", [
    (b"alpha\nbeta\n", True), (b"alpha\r\nbeta\r\n", True),
    (b"alpha\nbeta\r\n", False), (b"alpha\rbeta\n", False),
    (b"alpha \nbeta\n", False), (b"alpha\nbeta", False), (None, False),
])
def test_m7_git_test_bytes(data, allowed):
    assert verifier._matches_git_test(data, verifier.sha(b"alpha\nbeta\n")) is allowed


@pytest.mark.parametrize("number,expected", [(304, "[701] == []"), (313, "[] == [701]"),
                                             (315, "[None] == [701]")])
def test_m7_cancellation_distinguishes_direction_and_id(number, expected):
    row = {"finding": "CANCEL_NOTICE", "test_line": "186"}
    assert verifier._owner_observation(row, "AssertionError: assert " + expected, number).startswith("CANCEL")
    with pytest.raises(ValueError, match="Cancellation"):
        verifier._owner_observation(row, "AssertionError: assert [700] == [701]", number)


def test_m7_wrapped_errors_are_not_successful_attributions():
    row = {"finding": "RETURNED_VALUE", "test_line": "196"}
    error = "AssertionError: assert (_ProtocolError('MCP call failed or deadline exceeded') == {})"
    assert verifier._owner_observation(row, error, 109) == "MASKED_CAUSE"
    with pytest.raises(ValueError, match="wrapped"):
        verifier._owner_observation(row, error, 124)


def test_m7_missing_frame_does_not_turn_an_aggregate_into_a_verdict():
    row = {"finding": "NATIVE_ASSERTION", "test_line": "159",
           "node": "tests/test_context_memory_semantic_contracts.py::test_entries"}
    result = verifier._native_observation(row, "AssertionError: assert False\n where False = all(<generator", 21)
    assert result == "AGGREGATE_ONLY" and result not in verifier._SUPPORTED_EFFECTS


def test_m8_requires_accepted_cursors_and_specific_scenario():
    row = dict(id="owner_113", finding="PAGES_2_EXPECTED_1", test_line="194")
    source = ("assert index < 9 and params.cursor == (str(index) if index else None)\n"
              "pages.append(params.cursor)")
    detail = "assert 2 == 1\n +  where 2 = len([None, '1'])"
    assert verifier._entry_effect(row, detail, "resources_mime", source, "") == "PAGE_AFTER_MIME"
    with pytest.raises(ValueError, match="cursor"):
        verifier._entry_effect(row, detail.replace("'1'", "'2'"), "resources_mime", source, "")
    with pytest.raises(ValueError, match="scenario"):
        verifier._entry_effect(row, detail, "tools_limit", source, "")


def test_m8_no_accepted_action_does_not_prove_no_attempt():
    row = dict(id="owner_257", finding="EMPTY_ACTIONS", test_line="188")
    effect = verifier._entry_effect(row, "assert [] == ['tools/call']", "call", "", "")
    assert effect == "NO_ACCEPTED_ACTION" and effect not in verifier._M8_EFFECTS


def test_m8_binding_requires_actual_mandatory_parameter():
    source = "async def call_tool(name, values, *, read_timeout_seconds): pass"
    before = "called = await session.call_tool(arguments[0], arguments[1], read_timeout_seconds=timedelta(seconds=remaining))"
    after = before.replace("arguments[1], ", "")
    diff = f"--- a\n+++ b\n@@\n-{before}\n+{after}\n if called.isError:"
    assert verifier._missing_parameter(diff, source) == "VALUES_REQUIRED"
    with pytest.raises(ValueError, match="signature"):
        verifier._missing_parameter(diff, source.replace("values,", "values=None,"))
    with pytest.raises(ValueError, match="removed"):
        verifier._missing_parameter(diff.replace(after, before), source)


def test_m9_native_diff_requires_exact_context():
    entry = dict(module="demo.py", original_function_AST_sha256="example",
                 diff="--- demo.py\n+++ demo.py\n@@ -1,2 +1,2 @@\n def f():\n-    return 1\n+    return 2")
    index = {("demo.py", "example"): ["def f():", "    return 1"]}
    assert len(verifier._apply_native(entry, index)) == 64
    index["demo.py", "example"][1] = "    return 3"
    with pytest.raises(ValueError, match="Native context"):
        verifier._apply_native(entry, index)


def test_m9_omitting_read_shifts_write_to_first_position():
    sig = dict(argument="read", default="REQUIRED")
    msg = "TypeError: test.session() missing 1 required positional argument: 'write'"
    assert verifier._transport_effect(54, 178, msg, sig) == "REQUIRED_READ"
    with pytest.raises(ValueError, match="missing argument"):
        verifier._transport_effect(54, 178, msg.replace("write", "read"), sig)


def test_m9_redirect_default_does_not_establish_a_redirect():
    sig = dict(argument="follow_redirects", default="False")
    msg = "TypeError: test.network() missing 1 required keyword-only argument: 'follow_redirects'"
    assert verifier._transport_effect(30, 178, msg, sig) == "SAME_REDIRECT_DEFAULT"
    with pytest.raises(ValueError, match="default"):
        verifier._transport_effect(30, 178, msg, dict(sig, default="True"))


def test_m9_trust_env_and_redirects_are_distinct():
    msg = "AssertionError: assert (False is False and True is False)"
    assert verifier._transport_effect(40, 83, msg, None) == "REDIRECT_TRUE"
    with pytest.raises(ValueError, match="Transport witness"):
        verifier._transport_effect(39, 83, msg, None)


def test_m10_sentinel_alone_does_not_prove_a_pending_future():
    row = dict(id="owner_134", test_line="180", added='["return"]')
    assert verifier._client_effect(row, "assert (not [None])", "resources") == "SENTINEL_ONLY"
    row.update(id="owner_290", added='["if future.done():"]')
    with pytest.raises(ValueError, match="Pending future"):
        verifier._client_effect(row, "assert (not [None])", "call")


def test_m10_requires_the_full_message_delta():
    row = dict(id="owner_85", test_line="201", added='["future.set_result((_ProtocolError(None), None))"]')
    detail = "assert 'None' == 'MCP client is closing'\n  - MCP client is closing\n  + None"
    assert verifier._client_effect(row, detail, "closing") == "CLOSING_MESSAGE"
    with pytest.raises(ValueError, match="Message delta"):
        verifier._client_effect(row, detail.replace("+ None", "+ False"), "closing")


@pytest.mark.parametrize("n,value,effect", [(326, "None", "FALSEY_LIST_FLAG"), (327, "True", "LIST_FLAG_STILL_TRUE")])
def test_m10_guard_identity_and_truth(n, value, effect):
    row = dict(id=f"owner_{n}", test_line="183", added=f'["guard.list_allowed = {value}"]')
    detail = f"assert ({value} is False)\n where {value} = guard.list_allowed"
    assert verifier._client_effect(row, detail, "tools") == effect
    with pytest.raises(ValueError, match="cleanup"):
        verifier._client_effect(row, detail.replace(".list_allowed", ".resource_list_allowed"), "tools")


def test_m11_memory_requires_the_specific_key():
    signal = dict(id="remember_21", test_line="159", removed='["\\"ok\\": result.ok"]',
                  added='["\\"XXokXX\\": result.ok"]')
    text = "AssertionError: assert False\n +  where False = all(<generator object test>)"
    source = ('assert len(entries) == 2\nassert all(set(entry) == '
              '{"execution_id", "revision", "ok", "context", "lineage"} for entry in entries)')
    assert verifier._native_effect_m11(signal, text, source) == "MEMORY_KEY_OK"
    with pytest.raises(ValueError, match="Memory key"):
        verifier._native_effect_m11(signal, text, source.replace("lineage", "other"))


def test_m11_timeout_needs_the_corresponding_field():
    signal = dict(id="module.factory_36", test_line="30", added='["return ProfileSession(read, write, )"]')
    text = ("assert None == datetime.timedelta(seconds=2, microseconds=750000)\n"
            "None = <agentic_systems._mcp.factory_36.ProfileSession>._session_read_timeout_seconds")
    assert verifier._session_effect_m11(signal, text) == "SESSION_READ_TIMEOUT_SECONDS"
    with pytest.raises(ValueError, match="session field"):
        verifier._session_effect_m11(signal, text.replace("_session_read_timeout_seconds", "_read_stream"))


def test_m11_logger_checks_both_record_and_expected_warning():
    signal = dict(id="warning_8", test_line="31")
    normal = "Tool quote not listed by server, cannot validate any structured content"
    text = f"At index 0 diff: ('root', 'WARNING', '{normal}') != ('client', 'WARNING', '{normal}')"
    assert verifier._session_effect_m11(signal, text) == "LOGGER_NAME"
    with pytest.raises(ValueError, match="warning record"):
        verifier._session_effect_m11(signal, text.replace("root", "client"))


def test_m11_format_error_requires_logging_frame():
    signal = dict(id="warning_4", test_line="27")
    with pytest.raises(ValueError, match="Logger formatting"):
        verifier._session_effect_m11(signal, "TypeError: not all arguments converted during string formatting")


def test_m12_pages_need_the_matching_cursor_list():
    detail = "assert 1 == 2\n +  where 1 = len([None])"
    assert verifier._entry_witness_m12("ONLY_FIRST_ACCEPTED", "tools", detail) == detail
    with pytest.raises(ValueError, match="Page count"):
        verifier._entry_witness_m12("ONLY_FIRST_ACCEPTED", "tools", detail.replace("[None]", "[]"))


def test_m12_masked_inventory_cannot_replace_the_call_result():
    message = "assert (_ProtocolError('MCP call failed or deadline exceeded') == {'t0': {}})"
    assert verifier._entry_witness_m12("MASKED_INVENTORY", "tools", message) == message
    with pytest.raises(ValueError, match="masked response"):
        verifier._entry_witness_m12("MASKED_RESPONSE", "call", message)


def test_m12_missing_action_needs_the_expected_method():
    with pytest.raises(ValueError, match="Action mismatch"):
        verifier._entry_witness_m12("NO_ACCEPTED_ACTION", "read", "assert [] == ['tools/call']")


def test_m12_dependency_cannot_be_promoted_by_changing_route():
    signal = dict(id="owner_95", removed='["remaining"]', added='["None"]')
    rule = dict(route="CHECK_DEADLINE", before=signal["removed"], after=signal["added"],
                static_basis="requires observation", credit="0", execution_authorized="NO")
    assert verifier._static_basis_m12(rule, signal, "", None) == "DEPENDENCY_REVIEW"
    with pytest.raises(ValueError, match="Unobserved dependency"):
        verifier._static_basis_m12(dict(rule, route="EARLY_EXPIRY"), signal, "", None)


def test_m13_redirect_omission_preserves_false():
    import json
    row = dict(id="agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_30", node="node",
               xml_sha256="xml", diff_sha256="diff", technical_result="REVIEW_FAILURE")
    signal = dict(row, removed="before", added="after")
    rule = dict(row, before="before", after="after", route="DOMAIN_REDIRECT", lane="TRANSPORT")
    files = {"certification/m2-signatures.json": json.dumps({"30": dict(argument="follow_redirects",
                                                                        default="False")}).encode()}
    contracts = {"defaults": {"follow_redirects": "False"}}
    assert verifier._audit_m13(rule, row, signal, contracts, "", files) == "DOMAIN_REVIEW"
    contracts["defaults"]["follow_redirects"] = "True"
    with pytest.raises(ValueError, match="HTTPX default drift"):
        verifier._audit_m13(rule, row, signal, contracts, "", files)


def test_m13_no_exit_credit_for_closing_sentinel():
    row = dict(id="agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_89", node="node",
               xml_sha256="xml", diff_sha256="diff", technical_result="REVIEW_FAILURE", m10_effect="SENTINEL_ONLY")
    signal = dict(row, removed='["continue"]', added='["break"]')
    rule = dict(row, lane="CLIENT", before=signal["removed"], after=signal["added"],
                prior="SENTINEL_ONLY", route="DOMAIN_SHUTDOWN")
    assert verifier._audit_m13(rule, row, signal, {}, "", {}) == "DOMAIN_REVIEW"
    with pytest.raises(ValueError, match="identity"):
        verifier._audit_m13(dict(rule, after='["return"]'), row, signal, {}, "", {})


def test_m13_reservation_by_count_cannot_claim_named_approval(monkeypatch):
    row = dict(id="agentic_systems._mcp.x__validate__mutmut_21", node="node", run="13",
               xml_sha256="xml", diff_sha256="diff", technical_result="REVIEW_FAILURE")
    signal = dict(row, removed="before", added="after")
    rule = dict(row, lane="RESERVATION", before="before", after="after", route="COUNT_ONLY")
    claim = dict(run_id="13", reserved_attempts=4)
    monkeypatch.setattr(verifier, "_members", lambda _: {"mcp-focal-claim.json": claim})
    files = {"gh-pilot-04/claim.zip": b""}
    assert verifier._audit_m13(rule, row, signal, {}, "", files) == "NO_NAMED_CLAIM"
    claim["reserved_ids"] = [row["id"]]
    with pytest.raises(ValueError, match="Reservation drift"):
        verifier._audit_m13(rule, row, signal, {}, "", files)


def test_m14_boolean_reset_is_not_identity():
    result, _ = verifier._domain_m14(326, "DOMAIN_FALSEY", "not self.list_allowed",
                                     "assert not client._guard.list_allowed")
    assert result == "FALSEY_ONLY"
    with pytest.raises(ValueError, match="exact reset"):
        verifier._domain_m14(330, "DOMAIN_URI", "", "assert not client._guard.resource_allowed")


def test_m14_consumed_readiness_value_prevents_discard_claim():
    assert verifier._domain_m14(70, "DOMAIN_READY", "ready.result()", "")[0] == "RESULT_DISCARDED"
    with pytest.raises(ValueError, match="Ready value used"):
        verifier._domain_m14(71, "DOMAIN_READY", "ok = ready.result()", "")


def test_m14_shutdown_sentinel_does_not_establish_a_second_waiter():
    sdk = 'self._queue.put(None, timeout=self.timeout_s)\nfuture.set_result((_ProtocolError("MCP client is closing"), None))'
    assert verifier._domain_m14(89, "DOMAIN_SHUTDOWN", sdk, "")[0] == "MULTIPLE_WAITERS_UNOBSERVED"


def test_m14_server_reference_distinguishes_value_and_error_text():
    prefix = "agentic_systems._mcp.xǁ_Serverǁrun__mutmut_"
    assert verifier._server_reference_m14(prefix + "15")[1] == "ERROR_TEXT_UNCHECKED"
    assert verifier._server_reference_m14(prefix + "13")[0].endswith("[127.0.0.1-65536]")
    assert verifier._server_reference_m14(prefix + "20")[1] == "CAPTURE_START"
    with pytest.raises(ValueError, match="Unknown start target"):
        verifier._server_reference_m14("other_15")


def test_m15_skipped_waiter_is_not_a_clean_control():
    data = (b'<testsuites><testsuite tests="1" errors="0" failures="0" skipped="0">'
            b'<testcase classname="test_owner_two_waiters" name="test_close_after_dequeue_with_two_admitted_waiters">'
            b'<skipped/></testcase></testsuite></testsuites>')
    with pytest.raises(ValueError, match="two-waiter control"):
        verifier._clean_m15(data)


@pytest.mark.parametrize("before,after,why", [
    ("not self.list_allowed", "self.list_allowed is False", "List identity"),
    ("ready.result(timeout=", "result = ready.result(timeout=", "Ready value"),
    ("follow_redirects=False", "follow_redirects=True", "Redirect default"),
])
def test_m15_domain_requires_preserved_consumers(before, after, why):
    sdk = (verifier.ROOT / verifier.MODULE).read_text(encoding='utf8')
    contracts = dict(versions={"httpx": "0.29.0"}, defaults={"follow_redirects": "False"})
    with pytest.raises(ValueError, match=why):
        verifier._domain_m15(sdk.replace(before, after), contracts)


@pytest.mark.parametrize('key,value', [('approved', 'YES'), ('credit', '1'), ('execution_authorized', 'YES'),
                                       ('counterexample', ''), ('xml_sha256', 'other')])
def test_m16_scoped_review_cannot_grant_credit(key, value):
    evidence = dict.fromkeys(('domain', 'reason', 'counterexample', 'limit', 'witness', 'mutant_ast', 'diff_sha256',
                              'xml_sha256', 'node', 'test_sha256', 'clean_xml', 'forced_xml'), 'bound')
    rows = {i: evidence for i in range(9)}
    decisions = {i: dict(decision='SCOPED_ARGUMENT') for i in rows}
    peers = {i: dict(evidence, route='SUPPORTED_LIMITED', credit='0', approved='NO',
                     execution_authorized='NO', verdict='UNRESOLVED') for i in rows}
    verifier._review_m16(peers, decisions, rows, rows)
    peers[8][key] = value
    with pytest.raises(ValueError, match='M16 scoped evidence'):
        verifier._review_m16(peers, decisions, rows, rows)


def test_m16_modified_trace_is_rejected(tmp_path):
    directory = tmp_path / 'certification'
    directory.mkdir()
    for name in verifier.M16_DIGESTS:
        (directory / name).write_bytes(b'invalid')
    with pytest.raises(ValueError, match='M16 evidence changed'):
        verifier._validated_m16(tmp_path, {}, {})


def test_m17_deterministic_cover_keeps_unobserved_out():
    cases = {"1": {"b", "a"}, "2": {"b", "c"}, "3": set(), "4": {"d", "e"}}
    assert verifier._select_m17(cases) == {"1": "b", "2": "b", "4": "d"}


@pytest.mark.parametrize('change,mode', [('TimeoutError', 'order'), ('', 'unicode'), ('PermissionError', 'order')])
def test_m17_wrong_control_or_infrastructure_is_not_evidence(change, mode):
    suite = ET.Element('testsuite', tests='1', failures='1', errors='0', skipped='0')
    case = ET.SubElement(suite, 'testcase', classname='probe', name='canonical')
    failure = ET.SubElement(case, 'failure')
    failure.text = "assert bridge._json_bytes(value) == expected\nAt index 2 diff: b'z' != b'a'"
    verifier._control_m17(ET.tostring(suite), 'probe.py::canonical', 'order')
    failure.text += change
    with pytest.raises(ValueError, match='M17 control mismatch'):
        verifier._control_m17(ET.tostring(suite), 'probe.py::canonical', mode)
    with pytest.raises(ValueError, match='M17 control identity'):
        verifier._control_m17(ET.tostring(suite), 'other.py::canonical', 'order')


@pytest.mark.parametrize('fault', ['skipped', 'error', 'failure', 'duplicate'])
def test_m18_xml_requires_one_unambiguous_result_per_node(fault):
    suite = ET.Element('testsuite', tests='1', failures='0', errors='0', skipped='0')
    case = ET.SubElement(suite, 'testcase', classname='probe', name='test_reason')
    assert list(verifier._cases_m18(ET.tostring(suite), 1)) == ['probe.py::test_reason']
    if fault == 'duplicate':
        suite.append(case)
    else:
        ET.SubElement(case, fault)
    with pytest.raises(ValueError, match='M18 XML mismatch'):
        verifier._cases_m18(ET.tostring(suite), 1)


def test_m18_assertion_inventory_stays_within_selected_test():
    src = 'def other(): assert False\ndef target():\n    with pytest.raises(ValueError): fail()\n    assert ok()'
    assert verifier._assertions_m18(src, 'target') == '3,4'


def test_m18_swapped_interceptor_cannot_count_as_owner():
    plan = b'{"owner_only":[{"node":"probe.py::owner"}],"json_only":[{"node":"probe.py::json"}]}'
    suite = ET.Element('testsuite', tests='2', failures='0', errors='0', skipped='0')
    for name in ('owner', 'json'):
        case = ET.SubElement(suite, 'testcase', classname='probe', name=name)
        ET.SubElement(case, 'property', name='_json_bytes', value='2')
    with pytest.raises(ValueError, match='M18 interceptor mismatch'):
        verifier._binding_m18({'certification/m16-selection.json': plan,
                               'certification/m18-binding.xml': ET.tostring(suite)})


@pytest.mark.parametrize("field,value", [("execution_authorized", True), ("workers", 2), ("retries", 1)])
def test_m19_pilot_never_inherits_an_authorization(field, value):
    import json
    plan = dict(execution_authorized=False, workers=1, retries=0)
    plan[field] = value
    with pytest.raises(ValueError, match='M19 pilot authority'):
        verifier._pilots_m19({'certification/m16-selection.json': json.dumps(plan).encode()})


def test_m19_empty_review_cannot_claim_coverage():
    files = {'certification/m19-' + k + '.csv': b'id,assessment' for k in ('independent', 'session', 'guard', 'core')}
    with pytest.raises(ValueError, match='M19 incomplete coverage'):
        verifier._reviews_m19(files, {'missing': {}})


def test_m19_wrong_repair_is_rejected():
    suite = ET.Element('testsuite', tests='7', failures='1', errors='0', skipped='0')
    for n in range(7):
        case = ET.SubElement(suite, 'testcase', classname='probe', name=str(n))
    ET.SubElement(case, 'failure').text = "wrong failure"
    fixed = ET.Element('testsuite', tests='1', failures='0', errors='0', skipped='0')
    ET.SubElement(fixed, 'testcase', classname='probe', name='other')
    with pytest.raises(ValueError, match='M19 repair identity'):
        verifier._controls_m19({'certification/m19-controls.xml': ET.tostring(suite),
                                'certification/m19-call.xml': ET.tostring(fixed)})


@pytest.mark.parametrize('fault', ['raw_value', 'normalized', 'extra'])
def test_m20_case_only_requires_unchanged_header_values(fault):
    key = 'content-type'
    left = dict(raw_hex=[[key.encode().hex(), '41']], lookup='A')
    right = dict(raw_hex=[[key.upper().encode().hex(), '41']], lookup='A')
    sample = dict(field=key, baseline=left, comparison=right)
    assert verifier._http_m20(sample) == 'DISTINCT_EFFECT'
    if fault == 'normalized':
        right['lookup'] = 'B'
    elif fault == 'extra':
        right['raw_hex'].append(['43', '44'])
    else:
        right['raw_hex'][0][1] = '42'
    with pytest.raises(ValueError, match='M20'):
        verifier._http_m20(sample)


@pytest.mark.parametrize('signal', ['queue.Empty', 'TimeoutError', 'PermissionError'])
def test_m20_owner_requires_positive_snapshot(signal):
    suite = ET.Element('testsuite', tests='1', failures='0', errors='0', skipped='0')
    case = ET.SubElement(suite, 'testcase', classname='tests.mcp240.test_owner_completion_240',
                         name='test_owner_finishes_both_before_return')
    clean = ET.tostring(suite)
    suite.set('failures', '1')
    failure = ET.SubElement(case, 'failure', message='AssertionError: owner returned with second admitted waiter unresolved')
    failure.text = "in check_snapshot\nin force\noriginal(('returned', (True, False), (False, False)))"
    verifier._owner_m20(clean, ET.tostring(suite))
    failure.text += signal
    with pytest.raises(ValueError, match='M20 missing forced'):
        verifier._owner_m20(clean, ET.tostring(suite))


def test_m21_unrelated_repair_cannot_mask_setup_failure():
    suite = ET.Element('testsuite', tests='8', failures='1', errors='0', skipped='0')
    for i in range(8):
        case = ET.SubElement(suite, 'testcase', classname='probe', name=str(i))
    ET.SubElement(case, 'failure').text = 'in decorate single-parameter Tool'
    repaired = ET.Element('testsuite', tests='1', failures='0', errors='0', skipped='0')
    ET.SubElement(repaired, 'testcase', classname='probe', name='other')
    with pytest.raises(ValueError, match='M21 invalid setup repair'):
        verifier._probes_m21({'certification/m21-controls.xml': ET.tostring(suite),
                              'certification/m21-repair.xml': ET.tostring(repaired)})


@pytest.mark.parametrize('field,value', [('head_branch', 'other'), ('run_attempt', 2), ('event', 'pull_request')])
def test_m21_preflight_requires_expected_branch_and_attempt(field, value):
    import json
    plan = b'{}'
    stage = dict(plan_sha256=verifier.sha(plan), execution_authorized=False, pilot_enabled=False,
                 batches={'owner_only': dict(branch='expected')})
    run = dict(head_branch='expected', event='push', status='completed', run_attempt=1,
               path='.github/workflows/mcp-preflight-only.yml')
    run[field] = value
    with pytest.raises(ValueError, match='M21 branch identity'):
        verifier._preflight_m21({'certification/m20-pilots.json': plan,
                                 'certification/m21-stage.json': json.dumps(stage).encode(),
                                 'gh-preflight-21-owner/run.json': json.dumps(run).encode()}, 'owner')


@pytest.mark.parametrize('change', ['pilot_enabled', 'execution_authorized', 'worker_bound_for_child', 'template'])
def test_m22_rejects_expanded_preflight(change):
    import json
    stage = dict(worker_bound_for_child=True, pilot_enabled=False, execution_authorized=False,
                 template='base', plan_sha256=verifier.sha(b'{}'), batches={'json_only': {}, 'owner_only': {}})
    stage[change] = not stage[change]
    with pytest.raises(ValueError, match='M22 stage scope'):
        verifier._stage_m22({'certification/m22-stage.json': json.dumps(stage).encode(),
                             'certification/m21-stage.json': b'{"template":"base"}',
                             'certification/m20-pilots.json': b'{}'})


def test_m22_rejects_altered_reference_before_reading_csv(tmp_path, monkeypatch):
    monkeypatch.setattr(verifier, 'M22_DIGESTS', {'review.csv': verifier.sha(b'original')})
    (tmp_path / 'review.csv').write_bytes(b'changed')
    with pytest.raises(ValueError, match='M22 evidence changed'):
        verifier._validated_m22(tmp_path, {}, {})


@pytest.mark.parametrize('kind', ['other', '', 'owner_only', 'json_only'])
def test_m23_unknown_cohort_rejected_before_loading_files(kind):
    with pytest.raises(ValueError, match='M23 cohort'):
        verifier._pilot_m23({}, kind)


@pytest.mark.parametrize('payload', [b'<!DOCTYPE a>', b'<!ENTITY x>', b'<a>\x00</a>'])
def test_m23_rejects_unsafe_observation(payload):
    import base64
    record = dict(xml_base64=base64.b64encode(payload), raw_exit=0)
    with pytest.raises(ValueError, match='M23 observation'):
        verifier._observation_m23(record, {}, '', 'clean', {}, '_json_bytes')


def test_m23_evidence_is_pinned(tmp_path, monkeypatch):
    monkeypatch.setattr(verifier, 'M23_DIGESTS', {'evidence.zip': verifier.sha(b'original')})
    (tmp_path / 'evidence.zip').write_bytes(b'changed')
    with pytest.raises(ValueError, match='M23 evidence changed'):
        verifier._validated_m23(tmp_path, {}, {})


def test_m24_changed_archive_rejected_before_processing(tmp_path, monkeypatch):
    monkeypatch.setattr(verifier, 'M24_DIGESTS', {'witnesses.csv': verifier.sha(b'original')})
    (tmp_path / 'witnesses.csv').write_bytes(b'changed')
    with pytest.raises(ValueError, match='M24 evidence changed'):
        verifier._validated_m24(tmp_path, {}, {})


def test_m24_missing_review_is_not_an_empty_approval():
    with pytest.raises(ValueError, match='M24 review identities'):
        verifier._review_m24({'certification/' + name: b'id\n' for name in
                              ('m23-register.csv', 'm15-register.csv', 'm24-independent.csv')})


@pytest.mark.parametrize('missing', ['source', 'sha256', 'lines', 'probe_sha256'])
def test_m24_clean_case_requires_all_trace_properties(missing):
    import json
    import xml.etree.ElementTree as xml
    suite = xml.Element('testsuite', tests='4', failures='0', errors='0', skipped='0')
    props = dict(source='_mcp.py', lines='45', sha256='pinned', probe_sha256=verifier.sha(b'probe'))
    del props[missing]
    for name in ('test_distribution_spelling', 'second', 'third', 'fourth'):
        case = xml.SubElement(suite, 'testcase', classname='probes24.test_gaps', name=name)
        properties = xml.SubElement(case, 'properties')
        for key, value in props.items():
            xml.SubElement(properties, 'property', name=key, value=value)
    path = 'src/agentic_systems/_mcp.py'
    with pytest.raises(ValueError, match='M24 probe trace'):
        verifier._probes_m24({
            'certification/m24-clean.xml': xml.tostring(suite),
            'stage22/json_only/quality/mcp-isolation-binding.json': json.dumps({'source107': {path: 'pinned'}}).encode(),
            'certification/m23-independent.csv': (
                'id,assessment,group,module,target_lines\nx,NEEDS_PROBE,DISTRIBUTION,' + path + ',[45]\n').encode(),
            'probes24/test_gaps.py': b'probe'})


def test_m26_preflight_archive_must_match_digest():
    files = {'gh-preflight-10/evidence.zip': b'altered',
             'gh-preflight-10/artifacts.json': b'[{"digest":"sha256:wrong"}]'}
    with pytest.raises(ValueError, match='M26 preflight artifact'):
        verifier._runner_m26(files, '10')


@pytest.mark.parametrize('phases', [[], ['forced'], ['clean', 'clean'], ['forced', 'clean']])
def test_m26_control_order(phases):
    archive = {'receipt.json': {'modules': {'_context': {}}},
               'junit-records.json': [dict(module='_context', phase=p) for p in phases]}
    with pytest.raises(ValueError, match='M26 control phases'):
        verifier._controls_m26(archive, '_context', {})


def test_m26_clean_result_cannot_substitute_another_node():
    xml = (b'<testsuite tests="1" failures="0" errors="0" skipped="0">'
           b'<testcase classname="other" name="test_memory"/></testsuite>')
    control = dict(XML_sha256=verifier.sha(xml), raw_exit=0, failures=0)
    record = dict(phase='clean', module='_context', raw_exit=0, marker='', dispatch_origin=[],
                  observer_invalid=False, xml_base64=base64.b64encode(xml))
    archive = {'receipt.json': {'modules': {'_context': {'controls': {'clean': control}}}},
               'junit-records.json': [record, dict(phase='forced', module='_context')]}
    with pytest.raises(ValueError, match='M26 control XML'):
        verifier._controls_m26(archive, '_context', {'nodes': ['real.py::test_memory']})


def test_m26_reject_changed_review_before_loading(monkeypatch, tmp_path):
    monkeypatch.setattr(verifier, 'M26_DIGESTS', {'ledger.csv': verifier.sha(b'original')})
    (tmp_path / 'ledger.csv').write_bytes(b'changed')
    with pytest.raises(ValueError, match='M26 evidence changed'):
        verifier._validated_m26(tmp_path, {}, {})


@pytest.fixture(scope='module')
def m27_snapshot():
    import hashlib
    import zipfile

    bundle = verifier.ROOT / 'quality/mutation-review-240.zip'
    pin = verifier.ROOT / 'release/mutation-review-240.sha256'
    assert hashlib.sha256(bundle.read_bytes()).hexdigest() == pin.read_text().strip()
    with zipfile.ZipFile(bundle) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


@pytest.fixture(scope='module')
def m27_rows(m27_snapshot):
    return verifier._audit_m27(m27_snapshot)


def test_m27_selects_later_failures_only(m27_rows):
    owner = [r for r in m27_rows if r['id'].startswith('agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_')
             and r['id'].rsplit('_', 1)[1] in ('93', '140', '244')]
    assert len(owner) == 3
    assert all(r['batch'] == '14' and r['run'] == '53203556691' for r in owner)
    assert len({r['id'] for r in m27_rows}) == len({r['failure_xml'] for r in m27_rows}) == 455


def test_m27_counter_absence_is_not_one(m27_rows):
    assert sum(r['hits'] == '' for r in m27_rows) == 6
    assert all((r['hits'] == '') == (r['batch'] == '06') for r in m27_rows)


@pytest.mark.parametrize('source,old,new,error', [
    ('m27-independent.csv', b'DIAGNOSTIC_ONLY', b'APPROVED', 'native linkage'),
    ('m27-profiles.csv', b'ARCHIVE_REACHED', b'ARCHIVE_DISPATCH', 'archived linkage'),
    ('m27-profiles.csv', b'UNRESOLVED', b'KILLED', 'peer identity'),
    ('m27-independent.csv', b'NOT_ADMITTED', b'ADMITTED', 'native linkage'),
])
def test_m27_rejects_peer_drift(m27_snapshot, m27_rows, source, old, new, error):
    name = 'certification/' + source
    raw = m27_snapshot[name]
    assert old in raw
    with pytest.raises(ValueError, match=error):
        verifier._register_m27({**m27_snapshot, name: raw.replace(old, new, 1)}, m27_rows)


@pytest.mark.parametrize('batch', ['06', '11', '12', '13', '14'])
def test_m27_rejects_historical_worker_change(m27_snapshot, batch):
    name = f'certification/m27-runner-{batch}.json'
    raw = m27_snapshot[name]
    assert b'--noconftest' in raw
    with pytest.raises(ValueError, match='runner source'):
        verifier._batch_m27({**m27_snapshot, name: raw.replace(b'--noconftest', b'--changed', 1)}, batch)


def test_m27_rejects_unbound_register_before_processing(monkeypatch, tmp_path):
    monkeypatch.setattr(verifier, 'M27_DIGESTS', {'register.csv': verifier.sha(b'original')})
    (tmp_path / 'register.csv').write_bytes(b'changed')
    with pytest.raises(ValueError, match='M27 evidence changed'):
        verifier._validated_m27(tmp_path, {}, {})


@pytest.mark.parametrize('batch', ['09', '13'])
@pytest.mark.parametrize('file,old,new,error', [
    ('approvals', b'approved', b'pending', 'approval status'),
    ('steps', b'Verify actual human review', b'ignored', 'diagnostic exit'),
    ('exit', b'exit code 2', b'exit code 0', 'diagnostic exit'),
    ('artifacts', b'sha256:', b'invalid:', 'pilot artifact'),
])
def test_m28_rejects_missing_pilot_provenance(m27_snapshot, batch, file, old, new, error):
    name = f'gh-pilot-{batch}/{file}.json'
    raw = m27_snapshot[name]
    assert old in raw
    with pytest.raises(ValueError, match=error):
        verifier._provenance_m28({**m27_snapshot, name: raw.replace(old, new)}, batch)


@pytest.mark.parametrize('name,old,new,error', [
    ('profiles.csv', b'CONTRACT_EFFECT', b'OBSERVER_EFFECT', 'classification'),
    ('independent.csv', b'DOUBLE_ASSERTION', b'REAL_EXCEPTION', 'classification'),
    ('profiles.csv', b'Left contains one more item', b'invented witness', 'witness'),
    ('profiles.csv', b'UNRESOLVED', b'CREDITED', 'identity'),
    ('lineage.json', b'environment: mcp-focal-pilot', b'environment: other', 'protected job'),
])
def test_m28_rejects_false_attribution(m27_snapshot, name, old, new, error):
    path = 'certification/m28-' + name
    raw = m27_snapshot[path]
    assert old in raw
    with pytest.raises(ValueError, match=error):
        verifier._review_m28({**m27_snapshot, path: raw.replace(old, new)})


def test_m28_rejects_misplaced_baseline(m27_snapshot):
    prefix = 'certification/m28-ci/offline-python-3.10-source-'
    with pytest.raises(ValueError, match='missing baseline'):
        verifier._review_m28({**m27_snapshot, prefix + 'tests.xml': m27_snapshot[prefix + 'mcp-tests.xml']})


def test_m28_checks_pin_before_parsing(monkeypatch, tmp_path):
    monkeypatch.setattr(verifier, 'M28_DIGESTS', {'baseline.xml': verifier.sha(b'original')})
    (tmp_path / 'baseline.xml').write_bytes(b'changed')
    with pytest.raises(ValueError, match='M28 evidence changed'):
        verifier._validated_m28(tmp_path, {}, {})


def test_m29_uses_controls_and_references_without_credit(m27_snapshot):
    from collections import Counter

    if sys.version_info < (3, 13):
        with pytest.raises(ValueError, match="M29 owner AST"):
            verifier._audit_m29(m27_snapshot)
        return
    rows, references = verifier._audit_m29(m27_snapshot)
    assert len(rows) == len({r['failure_xml'] for r in rows}) == 63
    assert Counter(r['missing_argument'] for r in rows) == {
        '': 55, '_SessionTransport.timeout_s': 3, '_GuardTransport.inner': 2,
        'streamable_http_client.url': 1, '_profile_session.write': 2}
    assert len(references) == 44 and all(r['credit'] == '0' for r in rows + references)
    assert all(r['verdict'] == 'UNRESOLVED' and r['execution_authorized'] == 'NO' for r in rows)


@pytest.mark.parametrize('name,old,new,error', [
    ('m29-profiles.csv', b'PROFILE_COMPATIBLE', b'ADMITTED', 'scope'),
    ('m29-profiles.csv', b'ADMISSION,assert scoped.lineage', b'ADMISSION,assert other.lineage', 'assertion'),
    ('m29-independent.csv', b'STATIC_INFERENCE', b'OBSERVED', 'public guard'),
    ('m29-independent.csv', b'UNRESOLVED', b'APPROVED', 'identity'),
    ('m29-provenance.json', b'1.30.0', b'1.29.0', 'dependency'),
    ('m29-provenance.json', b'9c903e7', b'0000000', 'manifest'),
    ('m19-controls.xml', b'test_explicit_call_contract', b'test_submit_and_close_limits', 'M18 XML mismatch'),
    ('m28-ci/mcp-minimal-mcp-minimal.xml', b'bad-initialize', b'unrelated', 'missing reference'),
])
def test_m29_rejects_drift(m27_snapshot, name, old, new, error):
    path = 'certification/' + name
    raw = m27_snapshot[path]
    assert old in raw
    with pytest.raises(ValueError, match=error):
        verifier._audit_m29({**m27_snapshot, path: raw.replace(old, new)})


def test_m29_verifies_inputs_before_parsing(monkeypatch, tmp_path):
    monkeypatch.setattr(verifier, 'M29_DIGESTS', {'review.csv': verifier.sha(b'original')})
    (tmp_path / 'review.csv').write_bytes(b'changed')
    with pytest.raises(ValueError, match='M29 evidence changed'):
        verifier._validated_m29(tmp_path, {}, {})
