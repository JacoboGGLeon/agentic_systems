import ast, hashlib
def digest(node):
    return hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest()
PILOT_IDS = ('agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_93', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_140', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_244')
NODE_BY_ID = {'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_93': 'tests/current/native221/test_owner_attempts.py::test_attempts_before_validation[expired]', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_140': 'tests/current/native221/test_owner_attempts.py::test_attempts_before_validation[resources_cycle]', 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_244': 'tests/current/native221/test_owner_attempts.py::test_attempts_before_validation[tools_cycle]'}
EXPECTED = [{'current_id': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_93', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_93', 'diff_sha256': 'bd8e0f90a96ba635a661f22b0cc53d33985314690b52e70251745271f5092f9a'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_140', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_140', 'diff_sha256': '9e1b192bc900302c86a2ce3c8a31ecddfbf195bd2fcedcd17732862ae4bb10d8'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_244', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_244', 'diff_sha256': 'cd1d3494403d91e66638c4371e1137c684bc1d55fea3e06aff134a694a6de225'}]
REF_SHA = '737afb7fa5218798ede6e32f2c3beab5419b1fc342187782a40cb60325b878f9'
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
