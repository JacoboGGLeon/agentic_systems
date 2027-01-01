import ast, hashlib
def digest(node):
    return hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest()
PILOT_IDS = ('agentic_systems._mcp.x__profile_session__mutmut_1', 'agentic_systems._mcp.x__profile_session__mutmut_31', 'agentic_systems._mcp.x__profile_session__mutmut_32', 'agentic_systems._mcp.x__profile_session__mutmut_33', 'agentic_systems._mcp.x__profile_session__mutmut_34', 'agentic_systems._mcp.x__profile_session__mutmut_35', 'agentic_systems._mcp.x__profile_session__mutmut_36')
NODE_BY_ID = {'agentic_systems._mcp.x__profile_session__mutmut_1': 'tests/current/native221/test_session_factory.py::test_session_preserves_timeout_streams_and_restrictive_default', 'agentic_systems._mcp.x__profile_session__mutmut_31': 'tests/current/native221/test_session_factory.py::test_session_preserves_timeout_streams_and_restrictive_default', 'agentic_systems._mcp.x__profile_session__mutmut_32': 'tests/current/native221/test_session_factory.py::test_session_preserves_timeout_streams_and_restrictive_default', 'agentic_systems._mcp.x__profile_session__mutmut_33': 'tests/current/native221/test_session_factory.py::test_session_preserves_timeout_streams_and_restrictive_default', 'agentic_systems._mcp.x__profile_session__mutmut_34': 'tests/current/native221/test_session_factory.py::test_session_preserves_timeout_streams_and_restrictive_default', 'agentic_systems._mcp.x__profile_session__mutmut_35': 'tests/current/native221/test_session_factory.py::test_session_preserves_timeout_streams_and_restrictive_default', 'agentic_systems._mcp.x__profile_session__mutmut_36': 'tests/current/native221/test_session_factory.py::test_session_preserves_timeout_streams_and_restrictive_default'}
EXPECTED = [{'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_1', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_1', 'diff_sha256': '0a9024687bf0a4954e0a52df536c597f4b67372ef4c6c7f0f9d046c2e867105c'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_31', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_31', 'diff_sha256': '6cb85b304a4d0e8b765af19a4369992095d1416db3c0331da315ad8def3c1649'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_32', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_32', 'diff_sha256': '4972efb620afa953b4cf54beb51485b8a2366fb67c430f6922dbac574d1c0af5'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_33', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_33', 'diff_sha256': 'b4bd8cebfcc5452384308e0a05ea2ead3de9ce257cd30f45dcdfeac2918e28b8'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_34', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_34', 'diff_sha256': '8a517d25edfa9a395bc7f39febaf509de84802b8b9121bdc85c46a52cd5a72f3'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_35', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_35', 'diff_sha256': 'c0b688688abd125e75aa7a94596f8e60b28d1b3865446ab556440ab68ffc3c2c'}, {'current_id': 'agentic_systems._mcp.x__profile_session__mutmut_36', 'historical_reference_only': 'agentic_systems._mcp.x__profile_session__mutmut_36', 'diff_sha256': '249e03d8124da38fb923c4e4dfcc62b377bff4f9a7e1d8d0ed51b7dec8c18c69'}]
REF_SHA = '071731427c62c83e176969c7ddfcd77c2df6d6fd072707ac8ef45ec30afbe35a'
def ids_for(module):
    if module not in ('_mcp',):
        raise RuntimeError('module scope')
    return tuple(i for i in PILOT_IDS if i.split('.')[1]==module)
def json_rows(selected,module):
    ids=ids_for(module)
    if selected!=[x for x in EXPECTED if x['current_id'] in ids]:
        raise RuntimeError('native selection drift')
    return selected
def match_four(rows,refs,source_sha,module):
    import json
    ids=ids_for(module)
    if hashlib.sha256(json.dumps(refs,sort_keys=True).encode()).hexdigest()!=REF_SHA or refs[module]['source']!=source_sha:
        raise RuntimeError('reference drift')
    if len(rows)!=len(ids) or sorted(rows,key=lambda x:x['id'])!=sorted(refs[module]['rows'],key=lambda x:x['id']):
        raise RuntimeError('delta or original drift')
    chosen=[x for x in EXPECTED if x['current_id'] in ids]
    if {x['id']:hashlib.sha256(x['diff'].encode()).hexdigest() for x in rows}!={x['current_id']:x['diff_sha256'] for x in chosen}:
        raise RuntimeError('fingerprint drift')
    return json_rows(chosen,module)
