"""Offline diagnostics for alternative installed metadata."""

from email.message import Message
from types import SimpleNamespace

import pytest
from packaging.markers import UndefinedEnvironmentName

from agentic_systems import _doctor


@pytest.mark.parametrize("unknown", ["XXextraXX", "EXTRA"])
def test_unknown_marker_key_is_not_an_implicit_empty_extra(tmp_path, monkeypatch, unknown):
    # Exercise the real Requirement parser. This synthetic distribution has
    # the running version but its metadata does not come from the SDK wheel.
    monkeypatch.setattr(_doctor, "sdk_file", str(tmp_path / "site" / "pkg" / "__init__.py"))
    distribution = SimpleNamespace(
        version=_doctor.__version__,
        metadata=Message(),
        requires=[f'addon; "" == "{unknown}"'],
    )
    with pytest.raises((UndefinedEnvironmentName, KeyError)) as exc:
        _doctor._requirements(distribution)
    assert exc.value.args == (unknown,)
