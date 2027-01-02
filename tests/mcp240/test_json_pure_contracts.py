"""Original MCP JSON boundary functions only; no transport or business work."""
import hashlib
import json
from pathlib import Path

import pytest

from test_endpoint_public_contracts import constructor_has_no_external_activity  # noqa: F401
from test_guard_semantic_boundaries import bridge, deny_physical  # noqa: F401


SOURCE_SHA = '4c9a2beb645be996c4463a5923d7b804c6f3adca232357959ebc67a4856f769a'
SYNTHETIC = 'PUBLIC_SYNTHETIC_JSON_VALUE'


@pytest.fixture(autouse=True)
def original_json_source_only():
    assert hashlib.sha256(Path("/opt/project/src/agentic_systems/_mcp.py").read_bytes()).hexdigest() == SOURCE_SHA
    assert Path(bridge.__file__) == Path("/opt/project/mutants/src/agentic_systems/_mcp.py")
    assert hashlib.sha256(Path(bridge.__file__).read_bytes()).hexdigest() == 'e9a08a4178079abcf285055b7a9e8f17ed9ef5ba4b6a5c2ae96387067f133f7e'


def test_canonical_bytes_sort_keys_without_ascii_escape_or_unicode_normalization():
    value = {'z': [True, 1, 1.0, -0.0, None, 'é', 'e\u0301'], 'a': {'menu': '和食'}}
    expected = '{"a":{"menu":"和食"},"z":[true,1,1.0,-0.0,null,"é","e\u0301"]}'.encode('utf-8')
    assert bridge._json_bytes(value) == expected
    assert bridge._json_bytes({'a': value['a'], 'z': value['z']}) == expected
    assert value['z'][-2] != value['z'][-1]


@pytest.mark.parametrize('value,wire', [(True, b'true'), (1, b'1'), (1.0, b'1.0'),
                                      (-0.0, b'-0.0'), (None, b'null'), ('和食', '"和食"'.encode('utf-8'))])
def test_scalar_json_roundtrip_preserves_exact_type_and_canonical_bytes(value, wire):
    assert bridge._json_bytes(value) == wire
    decoded = bridge._decode(wire)
    assert type(decoded) is type(value)
    assert bridge._json_bytes(decoded) == wire


def test_object_boundary_returns_the_same_dictionary_without_copy_or_coercion():
    value = {'nested': [True, 1, 1.0, -0.0, None]}
    selected = bridge._object(value)
    assert selected is value and selected['nested'] is value['nested']
    assert bridge._json_bytes(selected) == b'{"nested":[true,1,1.0,-0.0,null]}'


@pytest.mark.parametrize('value', [None, [], 1, SYNTHETIC])
def test_object_boundary_rejects_nonobjects_without_input_echo(value, caplog):
    with pytest.raises(bridge._ProtocolError) as error:
        bridge._object(value)
    assert SYNTHETIC not in str(error.value) + caplog.text


@pytest.mark.parametrize('value', [{'nested': [float('nan')]}, {'nested': [float('inf')]},
                                  {'nested': [SYNTHETIC.encode()]}, {'nested': (1,)},
                                  {'nested': [{1: SYNTHETIC}]}])
def test_nested_values_require_finite_json_types_and_string_keys(value, caplog):
    with pytest.raises(bridge._ProtocolError) as error:
        bridge._json_bytes(value)
    assert SYNTHETIC not in str(error.value) + caplog.text


@pytest.mark.parametrize('shape', ['list', 'mapping'])
@pytest.mark.parametrize('depth,accepted', [(32, True), (33, False)])
def test_recursive_list_values_use_the_actual_depth_budget(shape, depth, accepted):
    value = None
    for _ in range(depth - (shape == 'mapping')):
        value = [value]
    if shape == 'mapping':
        value = {'nested': value}
    if accepted:
        wire = bridge._json_bytes(value)
        assert bridge._decode(wire) == value
    else:
        with pytest.raises(bridge._ProtocolError):
            bridge._json_bytes(value)


@pytest.mark.parametrize('extra_byte', [0, 1])
def test_utf8_canonical_result_byte_limit_is_inclusive(extra_byte):
    size = 1_048_576 + extra_byte
    overhead = len(b'{"payload":""}')
    units, tail = divmod(size - overhead, 3)
    value = {'payload': 'あ' * units + 'x' * tail}
    wire = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')
    assert len(wire) == size
    if extra_byte:
        with pytest.raises(bridge._ProtocolError):
            bridge._json_bytes(value)
        with pytest.raises(bridge._ProtocolError):
            bridge._decode(wire)
    else:
        assert bridge._json_bytes(value) == wire
        assert bridge._decode(wire) == value
    # _decode's size check is on the canonical decoded result, not an
    # independent universal raw-wire body limit (transport owns that boundary).


@pytest.mark.parametrize('wire', [
    b'{"PUBLIC_SYNTHETIC_JSON_VALUE":1,"PUBLIC_SYNTHETIC_JSON_VALUE":2}',
    b'{"nested":{"same":1,"same":2}}', b'{"\\u0061":1,"a":2}',
    b'{"PUBLIC_SYNTHETIC_JSON_VALUE":', b'{"value":NaN}', b'{"value":Infinity}',
    b'\xff', '{"value":1}'.encode('utf-16'),
])
def test_malformed_duplicate_nonfinite_or_non_utf8_bytes_are_rejected_without_echo(wire, caplog):
    with pytest.raises(bridge._ProtocolError) as error:
        bridge._decode(wire)
    assert SYNTHETIC not in str(error.value) + caplog.text


def test_duplicate_detection_is_per_object_and_decode_preserves_parsed_order():
    wire = b'{"z":{"same":1},"a":{"same":2}}'
    decoded = bridge._decode(wire)
    assert list(decoded) == ['z', 'a']
    assert decoded == {'z': {'same': 1}, 'a': {'same': 2}}
    assert bridge._json_bytes(decoded) == b'{"a":{"same":2},"z":{"same":1}}'
