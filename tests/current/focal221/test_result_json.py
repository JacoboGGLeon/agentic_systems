"""Validate model-backed evidence before serialization can conceal invalid numbers."""

import json

import pytest
from pydantic import BaseModel, field_serializer

import agentic_systems as toolkit


class Quote(BaseModel):
    rows: tuple[dict[str, float], ...]

    @field_serializer("rows", when_used="json")
    def render_rows(self, rows):
        return [str(row["amount"]) for row in rows]


def test_finite_model_values_use_json_serializer_and_keep_scalar_types():
    quote = Quote(rows=({"amount": 0.0}, {"amount": 264.6}))
    result = toolkit.RunResult(data={"quote": quote, "flags": (None, False, 0, 0.5)})
    quote.rows[0]["amount"] = 42.0
    data = result.evidence()["data"]
    assert data["quote"] == {"rows": ["0.0", "264.6"]}
    assert json.dumps(data["flags"], allow_nan=False) == "[null, false, 0, 0.5]"


@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), float("-inf")])
def test_serializer_cannot_hide_nonfinite_numbers_in_later_tuple_rows(invalid):
    quote = Quote(rows=({"amount": 0.0}, {"amount": invalid}))
    with pytest.raises(TypeError, match="^Expected finite JSON data$"):
        toolkit.RunResult(data={"quote": quote})
