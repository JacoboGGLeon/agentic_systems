"""Run the introductory README offline; model responses are simulated, not live."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tutorials'))
from _offline import enforce_offline, blocked_attempts  # noqa: E402

enforce_offline()
from botocore.client import BaseClient  # noqa: E402

markdown = (ROOT / 'docs/history/README_LONDON_220.md').read_text(encoding='utf-8')
walkthrough = (ROOT / 'docs/WINDOW_COMPARISON.md').read_text(encoding='utf-8')
first_run = (ROOT / 'docs/ONBOARDING_FIRST_RUN.md').read_text(encoding='utf-8')
steps = re.findall(r'```python\n(.*?)\n```', first_run, re.S)
story = markdown.split('<!-- london-start -->')[1].split('<!-- london-end -->')[0]
legacy = markdown.replace(story, '')
intro = re.findall(r'```python\n(.*?)\n```', legacy, re.S)
story_log = io.StringIO()
with redirect_stdout(story_log):
    demo = {}
    for block in re.findall(r'```python\n(.*?)\n```', story, re.S):
        exec(compile(block, 'README:London', 'exec'), demo)
    assert demo['check'].run().ok
    assert story_log.getvalue().strip() == re.search(r'```text\n(.*?)\n```', story, re.S)[1]
blocks = re.findall(r'```python\n(.*?)\n```', walkthrough, re.S)
model = next(block for block in blocks if 'runtime = toolkit.runtime(' in block)
namespace = {}
log = io.StringIO()
with redirect_stdout(log):
    first = {}
    for block in intro:
        exec(compile(block, 'README:first_tool', 'exec'), first)
    assert first['result'].ok and first['result'].data == {'quantity': 4, 'status': 'ready'}
    assert first['episodes'].ok and first['episodes'].check_invariants().ok
    assert first['half_dozen'].usage['inference_requests'] == 0
    shown = re.findall(r'```text\n(.*?)\n```', legacy, re.S)
    assert len(shown) == 7 and log.getvalue().splitlines() == '\n'.join(shown).splitlines()
    advanced = (ROOT / 'docs/INVOICE_AUDIT.md').read_text(encoding='utf-8')
    audit_log = io.StringIO()
    audit_scope = {}
    with redirect_stdout(audit_log):
        for block in re.findall(r'```python\n(.*?)\n```', advanced, re.S):
            exec(compile(block, 'INVOICE_AUDIT', 'exec'), audit_scope)
    assert audit_scope['result'].ok and audit_scope['result'].data == {'missing': 8, 'disputed_usd': 200}
    receipts = re.findall(r'```text\n(.*?)\n```', advanced, re.S)
    assert len(receipts) == 7 and audit_log.getvalue().splitlines() == receipts
    assert len(steps) == 4
    short = {}
    for step in steps:
        exec(compile(step, 'ONBOARDING_FIRST_RUN', 'exec'), short)
    answer = short['answer']
    assert answer.data == {'value': 8} and answer.check_invariants().ok
    assert answer.evidence() == answer.to_dict()
    for block in blocks:
        if block != model:
            exec(compile(block, 'README:local', 'exec'), namespace)
toolkit = namespace['toolkit']
assert namespace['result'].data['difference'] == 5.0
assert namespace['checked'].data['verified'] is True
round_result = namespace['round_result']
assert len(round_result.data['outputs']) == 2
assert [row['previous_episodes'] for row in round_result.data['outputs']] == [0, 1]
assert round_result.data['summary']['state']['processed'] == 2
assert namespace['accepted'].ok
negative = toolkit.Eval('negative_control', unit=namespace['system'],
    cases=({'input': namespace['sample'], 'expected': {'ok': True}},),
    checks=(lambda result, case: {'ok': result.data['difference'] == 0.0},)).run()
assert not negative.ok
invalid = namespace['actuator'].run({'values': [1, 2, 3]})
assert not invalid.ok
calls = []


def simulated_converse(self, operation, params):
    assert operation == 'Converse'
    has_result = (not params.get('toolConfig', {}).get('tools')) or any(
        'toolResult' in block for message in params['messages'] for block in message['content'])
    text = ' '.join(block['text'] for message in params['messages']
                    if message['role'] == 'user' for block in message['content'] if 'text' in block)
    tool = 'profile_series' if 'describe' in text.lower() else 'compare_windows'
    calls.append(tool)
    content = [{'text': 'Recorded Tool result.'}] if has_result else [{'toolUse': {
        'toolUseId': 'offline-' + str(len(calls)), 'name': tool,
        'input': {'values': [10, 10, 15, 15]},
    }}]
    return {'output': {'message': {'role': 'assistant', 'content': content}},
            'stopReason': 'end_turn' if has_result else 'tool_use',
            'usage': {'inputTokens': 1, 'outputTokens': 1, 'totalTokens': 2},
            'metrics': {'latencyMs': 1}, 'ResponseMetadata': {'HTTPStatusCode': 200}}


config = {'AWS_REGION': 'us-east-1', 'AWS_ACCESS_KEY_ID': 'offline-placeholder',
          'AWS_SECRET_ACCESS_KEY': 'offline-placeholder', 'AWS_EC2_METADATA_DISABLED': 'true'}
with patch.dict(os.environ, config), patch.object(BaseClient, '_make_api_call', simulated_converse):
    exec(compile(model, 'README:model-declaration', 'exec'), namespace)
    for question, expected in [('Describe these observations: 10, 10, 15, 15.', 'profile_series'),
                               ('Compare these observations: 10, 10, 15, 15.', 'compare_windows')]:
        result = namespace['actor'].run(question)
        assert result.ok, [(r.errors, r.meta) for r in result.walk() if not r.ok]
        events = [e for run in result.walk() for e in run.tool_events]
        assert len(events) == 1 and events[0].name == expected and events[0].ok
        assert events[0].input == {'values': [10, 10, 15, 15]}
        assert result.check_invariants().ok
for result in [namespace['result'], namespace['checked'], round_result, namespace['accepted'], negative, invalid]:
    assert result.check_invariants().ok
for target in re.findall(r'\]\(([^)]+)\)', markdown):
    prefix = 'https://github.com/JacoboGGLeon/agentic_systems/'
    if target.startswith(prefix) and '/main/' in target:
        assert (ROOT / target.split('/main/', 1)[1].split('#')[0]).exists(), target
# Keep the live boundary offline and test the actual model-to-graph handoff.
import boto3

with patch.dict(os.environ, config):
    for quantity, status in [(6, "ready"), (None, "ask"), (12, "ask owner"), (8, "ready")]:
        reply = {"output": {"message": {"role": "assistant", "content": [
            {"text": json.dumps({"quantity": quantity})}]}}, "stopReason": "end_turn",
            "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}}
        with patch.object(BaseClient, "_make_api_call", return_value=reply) as call:
            order = first["take_order"]("Order", boto3.Session(region_name="us-east-1"), "amazon.nova-pro-v1:0")
            assert order.ok and order.data["status"] == status, (order.data, order.errors)
            assert call.call_count == 1
    for confirmed in (False, True):
        answer = {"loaves": 1 if confirmed else None, "conchas": 6 if confirmed else None,
                  "flavor": "chocolate" if confirmed else None, "budget_mxn": 300, "question": None if confirmed else "Which tray?"}
        reply["output"]["message"]["content"][0]["text"] = json.dumps(answer)
        runtime = toolkit.runtime(provider="bedrock-runtime", session=boto3.Session(region_name="us-east-1"),
                                  region="us-east-1", model="amazon.nova-pro-v1:0", max_retries=0)
        with patch.object(BaseClient, "_make_api_call", return_value=reply) as call:
            parsed = first["interpret"]("One loaf and six conchas" if confirmed else "Those", runtime)
            assert parsed.ok and call.call_count == 1
            basket = first["Basket"].model_validate(parsed.data)
            assert first["quote_basket"](basket) == (shown[4].splitlines()[0] if confirmed else "Which tray?")
assert blocked_attempts() == 0
report = {'sdk_version': toolkit.__version__, 'readme_sha256': hashlib.sha256(markdown.encode()).hexdigest(),
          'python_blocks': len(blocks) + len(intro), 'local_output': log.getvalue(),
          'first_run_blocks': len(steps), 'first_run_sha256': hashlib.sha256(first_run.encode()).hexdigest(),
          'walkthrough_sha256': hashlib.sha256(walkthrough.encode()).hexdigest(),
          'local_result_and_trajectory': 'PASS', 'environment_stop_and_memory': 'PASS',
          'negative_controls': 'PASS', 'native_two_tool_simulation': 'PASS',
          'simulated_converse_calls': len(calls) + 6, 'real_inference_requests': 0,
          'live_model_acceptance': 'NOT RUN'}
out = ROOT / '.tmp/readme-validation'
out.mkdir(parents=True, exist_ok=True)
(out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))

# The new public Tokyo lesson is the same executable notebook, not a mocked summary.
import nbformat
tokyo = nbformat.read(ROOT / "docs/tokyo/Agentic_Systems_Tokyo_Reviewed.ipynb", 4)
recorded = nbformat.read(ROOT / "docs/tokyo/Agentic_Systems_Tokyo_Reviewed.executed.ipynb", 4)
public = (ROOT / "README.md").read_text(encoding="utf-8")
public_blocks = re.findall(r"```python\n(.*?)\n```", public, re.S)
scope = {}
cells = [cell for cell in tokyo.cells if cell.cell_type == "code"]
expected = [cell for cell in recorded.cells if cell.cell_type == "code" and cell.metadata.get("kind") in {"lesson", "negative"}]
assert len(cells) == len(expected) == 19
for cell, evidence in zip(cells, expected):
    assert cell.source == evidence.source
    assert cell.source.strip() in [block.strip() for block in public_blocks]
    captured = io.StringIO()
    with redirect_stdout(captured):
        exec(compile(cell.source, "README:Tokyo", "exec"), scope)
    printed = "".join(output.get("text", "") for output in evidence.get("outputs", []) if output.output_type == "stream")
    assert captured.getvalue().strip() == printed.strip()
assert blocked_attempts() == 0
print("Tokyo: 19 blocks and recorded text outputs verified offline")
