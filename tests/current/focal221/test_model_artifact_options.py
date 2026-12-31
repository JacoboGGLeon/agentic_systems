"""Check portable model declarations without loading weights or starting a server."""

import pytest

import agentic_systems as toolkit


def test_artifact_keeps_identity_and_detaches_nested_provenance():
    model = "tokyo/quote-v2"
    metadata = {"labels": ["\u6771\u4eac"], "sizes": (0, 6)}
    artifact = toolkit.model_artifact(model, metadata=metadata)
    metadata["labels"].clear()
    view = artifact.inspect()
    assert view["model"] == model
    assert view["metadata"] == {"labels": ["\u6771\u4eac"], "sizes": [0, 6]}
    view["metadata"]["sizes"].append(12)
    assert artifact.inspect()["metadata"]["sizes"] == [0, 6]
    assert toolkit.model_artifact(model).inspect()["metadata"] == {}


def test_artifact_rejects_nontext_revision_at_declaration():
    with pytest.raises(ValueError):
        toolkit.model_artifact("tokyo/quote-v2", revision=42)
