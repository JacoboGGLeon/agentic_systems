import ast, hashlib
def digest(node):
    return hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest()
PILOT_IDS = ('agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_89',)
NODE_BY_ID = {'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_89': 'tests/mcp240/test_owner_completion_240.py::test_owner_finishes_both_before_return'}
EXPECTED = [{'current_id': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_89', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_89', 'diff_sha256': 'fc46aa0bbf15cbe9a1e798e1aa0130a9d08551dba56b1f16911f85c643a2217c'}]
REF_SHA = 'b4bc036af76832829d8c41caf8fe14249cc5755c2f1c53e4375d633bb769a79c'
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
