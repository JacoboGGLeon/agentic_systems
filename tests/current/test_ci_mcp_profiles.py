"""Candidate installation preserves dependency constraints and profile boundaries."""
from pathlib import Path
import re
import subprocess
import sys

import pytest

from scripts import install_candidate


@pytest.fixture
def candidate(tmp_path):
    for name in ('agentic_systems-2.4.0-py3-none-any.whl',
                 'agentic_systems_studio-2.2.0-py3-none-any.whl',
                 'agentic_systems_ada-2.2.0-py3-none-any.whl'):
        (tmp_path / name).write_bytes(b'fixture command construction only')
    return tmp_path


def test_sdk_only_does_not_install_historical_companions(candidate, monkeypatch):
    commands = []
    monkeypatch.setattr(sys, 'argv', ['install_candidate.py', str(candidate), '--sdk-only', '--extras', 'mcp'])
    monkeypatch.setattr(install_candidate.subprocess, 'run', lambda command, **kw: commands.append(command))
    install_candidate.main()
    assert len(commands) == 2
    assert commands[0][-1].endswith('.whl[mcp]')
    assert not any('studio' in arg or '_ada-' in arg for command in commands for arg in command)
    assert commands[1][-2:] == ['pip', 'check']


def test_default_preserves_apps_but_resolves_with_exact_sdk_constraint(candidate, monkeypatch):
    commands = []
    monkeypatch.setattr(sys, 'argv', ['install_candidate.py', str(candidate)])
    monkeypatch.setattr(install_candidate.subprocess, 'run', lambda command, **kw: commands.append(command))
    install_candidate.main()
    assert len(commands) == 2
    assert '--no-deps' not in commands[0]
    assert any('agentic_systems-2.4.0-' in arg for arg in commands[0])
    assert any('agentic_systems_studio-2.2.0-' in arg for arg in commands[0])
    assert any('agentic_systems_ada-2.2.0-' in arg for arg in commands[0])
    assert commands[-1][-2:] == ['pip', 'check']


def test_companion_conflict_is_not_hidden_or_retried(candidate, monkeypatch):
    commands = []

    def resolve(command, **kwargs):
        commands.append(command)
        assert kwargs['check'] is True
        if len(commands) == 1:
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(sys, 'argv', ['install_candidate.py', str(candidate)])
    monkeypatch.setattr(install_candidate.subprocess, 'run', resolve)
    with pytest.raises(subprocess.CalledProcessError):
        install_candidate.main()
    assert len(commands) == 1


def test_quality_keeps_current_mcp_and_historical_installed_profiles_separate():
    root = Path(__file__).resolve().parents[2]
    text = (root / '.github/workflows/quality.yml').read_text(encoding='utf-8')
    pieces = re.split(r'^  ([a-z][a-z0-9-]*):\s*$', text, flags=re.M)
    jobs = dict(zip(pieces[1::2], pieces[2::2]))
    assert {'build', 'release-integrity', 'offline', 'windows-portability',
            'mcp-minimal', 'historical-apps-220'} <= jobs.keys()
    mcp = jobs['mcp-minimal']
    assert '--sdk-only --extras mcp' in mcp
    assert "u.find_spec('strands') is None and u.find_spec('agents') is None" in mcp
    assert 'python scripts/test_mcp_240.py' in mcp and '--junitxml=' in mcp
    assert "AGENTIC_MCP_REQUIRE_MINIMAL: '1'" in mcp
    legacy = jobs['historical-apps-220']
    assert 'e5182f4338e949ab84b311dd628b3ed383d552a333158ec4303036edd91b1c10' in legacy
    assert 'sha256sum --check --strict' in legacy
    assert 'python scripts/install_candidate.py .tmp/legacy/dist' in legacy
    assert legacy.index('agentic-systems-studio[ui]==2.2.0') < legacy.index('agentic-systems-ada doctor')
    assert 'agentic-systems-ada doctor' in legacy
    assert 'examples/agentic_systems_studio/tests tests/current/test_ada.py' in legacy
    assert 'PYTHONPATH:' not in legacy
    current, marker, lessons = jobs['offline'].partition('      - name: Resolve historical applications')
    assert marker
    assert 'python -m venv .tmp/learning' in lessons
    assert lessons.index('source .tmp/learning/bin/activate') < lessons.index('agentic-systems-ada doctor')
    assert 'scripts/verify_learning_sdk.py' in lessons and '--no-write-source' in lessons
    assert 'install_candidate.py .tmp/current/dist --sdk-only' in current
    assert 'historical companions remain source fixtures only' in current
    assert 'agentic-systems-ada doctor' not in current
    assert 'source-tests.xml' in current and 'installed-tests.xml' in current
    assert '--extras dev,bedrock,openai,openai-agents,strands,mcp' in current
    assert "version('mcp') == '1.30.0'" in current
    assert current.count('coverage run') == 4
    assert current.count('coverage run --rcfile=quality/coverage-layers.ini --append') == 1
    assert current.count('coverage run --append') == 1
    assert 'scripts/test_mcp_240.py --source' in current
    assert 'scripts/test_mcp_240.py --junitxml=' in current
    assert 'coverage report --show-missing --fail-under=100' in current
    assert '--fail-under=0' not in text and '--fail-under 0' not in text
    assert text.count('persist-credentials: false') == text.count('uses: actions/checkout@')
    assert text.count('github.event.pull_request.head.sha || github.sha') == text.count('uses: actions/checkout@')
