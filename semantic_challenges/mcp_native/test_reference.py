"""Exercise real loopback peers with fictional data and deterministic failures."""

import asyncio
import json
from pathlib import Path

import pytest

import agentic_systems as toolkit

from .catalogue import (
    LIBRARY, NOISE, RULE, STATEMENT, WAREHOUSE, Job, Page, Sample, bind,
)
from .reference import calls, discover, pair, receipts, review, submit_once


CATALOG = {"catalog": "lab"}
DATASET = {**CATALOG, "dataset": "weather"}
SOURCE = {"library": "handbook", "source": "methods"}
REQUEST = {**DATASET, "group": "experiment", "statement": STATEMENT}
EXPECTED = ["find_rule", "describe_table", "submit_job", "progress", "progress", "read_page"]


def checked(operation, payload):
    result = operation.run(payload)
    assert result.ok and result.check_invariants().ok
    assert len(result.tool_events) == 1
    assert result.meta["mcp"] == result.tool_events[0].meta["mcp"]
    return result.data


def test_reference_inventory_and_explicit_selection():
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["library"]) == set(LIBRARY) and len(LIBRARY) == 3
    assert set(manifest["warehouse"]) == set(WAREHOUSE) and len(WAREHOUSE) == 9
    assert manifest["synthetic"] is True and manifest["expected"]["tools"] == EXPECTED
    with pair() as (library, jobs, backend):
        assert library.inspect()["profile"] == jobs.inspect()["profile"] == manifest["protocol"]
        with pytest.raises(ValueError):
            bind(library, LIBRARY, "documents")
        discover(library, jobs)
        assert not backend.jobs
        with pytest.raises(ValueError):
            bind(jobs, LIBRARY, "documents")
        with pytest.raises(ValueError):
            jobs.tool("progress", input_schema=Page, output_schema=Job)
        datasets = bind(jobs, WAREHOUSE, "datasets")
        with pytest.raises(ValueError):
            bind(jobs, WAREHOUSE, "datasets")
        with pytest.raises(ValueError):
            toolkit.skill(name="duplicate", tools=(datasets, datasets))
        assert jobs.inspect()["authorized_tools"] == ["datasets"]
        for invalid in ({"limit": True}, {"limit": 0}, {"limit": 1, "other": "x"}, {"limit": "1"}):
            assert not datasets.run({**CATALOG, **invalid}).ok
        assert not calls(jobs)
        assert checked(datasets, {**CATALOG, "limit": 1}) == {"datasets": ["weather"], "count": 1}
        assert checked(bind(jobs, WAREHOUSE, "describe_dataset"), DATASET)["parameters"] == {"units": "mm"}
        tables = bind(jobs, WAREHOUSE, "tables")
        assert checked(tables, {**DATASET, "limit": 1, "prefix": "read"}) == {"tables": ["readings"], "count": 1}
        assert checked(tables, {**DATASET, "limit": 1, "prefix": "bad"}) == {"tables": [], "count": 0}
        assert list(checked(bind(library, LIBRARY, "collections"), {})["libraries"]) == ["handbook"]
        assert checked(bind(library, LIBRARY, "documents"), SOURCE)["documents"] == ["page-7", "page-8"]
        assert not backend.jobs
    assert all(x.inspect()["state"] == "CLOSED" for x in (library, jobs))
    assert not datasets.run({**CATALOG, "limit": 1}).ok


@pytest.mark.parametrize("transport", ["json", "streamable-http"])
def test_reference_graph_and_receipts(transport):
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
    with pair(Sample(hostile=True), transport=transport) as (library, jobs, backend):
        result = review(library, jobs)
        records = receipts(result, library, jobs)
        assert result.execution_id and result.execution_id != result.data["job_id"]
        assert result.data["outcome"] == "complete"
        assert result.data["rule_page"] == "page-7"
        assert [row["content"] for row in result.data["passages"]] == [RULE, NOISE]
        assert result.data["winners"] == ["pine"]
        assert result.data["metrics"] == {"smape": 7, "rmse": 2}
        assert (result.data["deviation"], result.data["percent"]) == (5, 5.0)
        assert list(backend.jobs) == [result.data["job_id"]] == ["job-1"]
        assert result.data["status"] == "SUBMITTED"
        assert result.data["state"] == "SUCCEEDED" and result.data["tick"] == 2
        assert library.inspect()["authorized_tools"] == ["find_rule"]
        assert jobs.inspect()["authorized_tools"] == sorted(set(EXPECTED[1:]))
        assert [r["tool"] for r in records] == EXPECTED
        assert {**{field: result.data[field] for field in
                   ("rule_page", "winners", "metrics", "deviation", "percent")},
                "tools": [r["tool"] for r in records]} == manifest["expected"]
        assert all(r["method"] == "tools/call" and r["status"] == 200 for r in records)
        assert all(set(r) <= {"peer", "method", "tool", "id", "status", "completed", "transport",
                              "session_owned", "events", "wire_mime"} for r in records)
        assert not any(s in json.dumps(records) for s in (NOISE, STATEMENT, "job-1", RULE))
        if transport == "streamable-http":
            assert all(r["transport"] == transport and not r["session_owned"] for r in records)


@pytest.mark.parametrize("sample,cancel,outcome,expected", [
    (Sample(prediction=0), False, "complete", EXPECTED),
    (Sample(tie=True), False, "tie", EXPECTED),
    (Sample(missing_rule=True), False, "missing_evidence", ["find_rule"]),
    (Sample(incompatible_table=True), False, "incompatible_table", EXPECTED[:2]),
    (Sample(empty=True), False, "missing_rows", EXPECTED),
    (Sample(fail=True), False, "failed", EXPECTED[:-1]),
    (Sample(), True, "cancelled", EXPECTED[:4] + ["cancel_job", "progress"]),
])
def test_reference_boundaries(sample, cancel, outcome, expected):
    with pair(sample) as (library, jobs, backend):
        result = review(library, jobs, cancel=cancel)
        records = receipts(result, library, jobs)
        assert [r["tool"] for r in records] == expected
        assert result.data["outcome"] == outcome
        assert len(backend.jobs) == expected.count("submit_job")
        if outcome == "complete":
            assert result.data["deviation"] == 105 and result.data["percent"] is None
        elif outcome == "tie":
            assert result.data["winners"] == ["fir", "pine"]
            assert "deviation" not in result.data
        else:
            assert "winners" not in result.data and "percent" not in result.data
        if cancel:
            assert result.data["status"] == "CANCEL_REQUESTED"
            assert result.data["state"] == "CANCELLED"


def test_reference_async_jobs_nulls_and_ownership():
    with pair() as (library, jobs, backend):
        discover(library, jobs)
        selected = {name: bind(jobs, WAREHOUSE, name) for name in
                    ("submit_job", "progress", "cancel_job", "read_page", "recent_jobs")}
        submit = selected["submit_job"]
        denied, outcome = submit_once(submit, jobs, {**REQUEST, "group": "foreign"})
        assert not denied.ok and outcome == "NOT_DISPATCHED"
        assert not backend.jobs and not calls(jobs)
        first = checked(submit, REQUEST)
        assert first == {"job_id": "job-1", "status": "SUBMITTED"}
        job = {"job_id": first["job_id"]}
        assert not selected["cancel_job"].run({"job_id": "unowned"}).ok
        assert not selected["read_page"].run({**job, "max_rows": 1}).ok

        async def poll():
            return [await selected["progress"].arun(job) for _ in range(2)]

        progress = asyncio.run(poll())
        assert all(result.ok for result in progress)
        assert [result.data["state"] for result in progress] == ["RUNNING", "SUCCEEDED"]
        assert len({result.meta["mcp"]["id"] for result in progress}) == 2
        assert not selected["cancel_job"].run(job).ok
        partial = checked(selected["read_page"], {**job, "max_rows": 1})
        assert partial["count"] == 1 and partial["truncated"]
        page = checked(selected["read_page"], {**job, "max_rows": 3})
        assert page["rows"][2]["observed"] is None and not page["truncated"]
        assert [r["model"] for r in page["rows"]] == ["fir", "pine", "oak"]
        assert checked(selected["recent_jobs"], {"group": "experiment", "limit": 1}) == {
            "job_ids": ["job-1"], "count": 1,
        }
        assert len(backend.jobs) == 1


def fault(mode):
    """Change one response at the HTTP boundary after a real synthetic dispatch."""
    def wrap(app):
        async def wrapped(scope, receive, send):
            if scope["type"] != "http":
                return await app(scope, receive, send)
            head = {}
            body = bytearray()

            async def intercept(message):
                if message["type"] == "http.response.start":
                    head.update(message)
                    return
                body.extend(message.get("body", b""))
                if message.get("more_body"):
                    return
                payload = json.loads(body) if body else {}
                data = payload.get("result", {})
                if mode == "missing_schema" and "tools" in data:
                    for tool in data["tools"]:
                        if tool["name"] == "submit_job":
                            tool.pop("outputSchema")
                elif "structuredContent" in data:
                    if mode == "lost_reply":
                        head["status"] = 503
                        payload = {}
                    elif mode == "text":
                        data.pop("structuredContent")
                        data["content"] = [{"type": "text", "text": '{"job_id":"unknown","status":"SUBMITTED"}'}]
                    elif mode == "bad_output":
                        data["structuredContent"]["job_id"] = 123
                content = json.dumps(payload).encode() if body else b""
                head["headers"] = [(k, v) for k, v in head["headers"] if k.lower() != b"content-length"]
                head["headers"].append((b"content-length", str(len(content)).encode()))
                await send(head)
                await send({"type": "http.response.body", "body": content})

            await app(scope, receive, intercept)
        return wrapped
    return wrap


@pytest.mark.parametrize("mode", ["bad_output", "text", "lost_reply"])
def test_reference_effect_uncertain_without_replay(mode):
    with pair(wrap=fault(mode)) as (library, jobs, backend):
        discover(library, jobs)
        submit = bind(jobs, WAREHOUSE, "submit_job")
        failed, outcome = submit_once(submit, jobs, REQUEST)
        assert not failed.ok and outcome == "INDETERMINATE"
        assert list(backend.jobs) == ["job-1"]
        assert [row["tool"] for row in calls(jobs)] == ["submit_job"]
        assert "unknown" not in str(failed.errors).lower()
        assert STATEMENT not in str(calls(jobs))


def test_reference_mixed_metadata_is_not_permission():
    with pair(transport="streamable-http", wrap=fault("missing_schema")) as (library, jobs, backend):
        discover(library, jobs)
        with pytest.raises(ValueError, match="advertised structured output schema"):
            bind(jobs, WAREHOUSE, "submit_job")
        assert not calls(jobs) and not jobs.inspect()["authorized_tools"] and not backend.jobs
