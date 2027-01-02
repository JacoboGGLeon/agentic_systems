import ast, hashlib
def digest(node):
    return hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest()
PILOT_IDS = ('agentic_systems._mcp.x__json_bytes__mutmut_50', 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'agentic_systems._mcp.x__json_bytes__mutmut_59')
NODE_BY_ID = {'agentic_systems._mcp.x__json_bytes__mutmut_50': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization', 'agentic_systems._mcp.x__json_bytes__mutmut_55': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization', 'agentic_systems._mcp.x__json_bytes__mutmut_57': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization', 'agentic_systems._mcp.x__json_bytes__mutmut_59': 'tests/mcp240/test_json_pure_contracts.py::test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization'}
EXPECTED = [{'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_50', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_50', 'diff_sha256': '2b3e537f32a951b0c7c3ad0d20ce4a0312a981e43e1056c8c6b9f170a186a338'}, {'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_55', 'diff_sha256': '8d42fbf7d9ee5ef779e0f5a5a9cbd665dab0bec38691e9632717abb92a9f1d17'}, {'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_57', 'diff_sha256': '1753da0710246bcf515649adc8019117189f168c4a30533ebc2b79e828f89832'}, {'current_id': 'agentic_systems._mcp.x__json_bytes__mutmut_59', 'historical_reference_only': 'agentic_systems._mcp.x__json_bytes__mutmut_59', 'diff_sha256': '020f201ded70535917d75b664bf7fbd89eb9a5cd8c6862135270abf3591ac7e3'}]
REF_SHA = '6a537985371a2af513e58c72814298437ca1df0b869b2a94928db4b696949eb1'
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
