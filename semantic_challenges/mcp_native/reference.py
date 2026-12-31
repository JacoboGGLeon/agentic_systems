"""Compose two independently selected capabilities into a bounded forecast review."""

from contextlib import contextmanager
import json
import socket
import threading
import time

import uvicorn
from typing_extensions import TypedDict

import agentic_systems as toolkit

from .catalogue import (
    COLUMNS, LIBRARY, RULE, STATEMENT, WAREHOUSE, LibraryPeer, Sample, WarehousePeer, bind, declare,
)


@contextmanager
def serve(declaration, wrap=None):
    """Hold the ephemeral port from bind through shutdown, with no subprocess."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        app = declaration._app(port)
        config = uvicorn.Config(wrap(app) if wrap else app, host="127.0.0.1", port=port,
                                access_log=False, log_level="critical", ws="none", lifespan="on")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while thread.is_alive() and not server.started and time.monotonic() < deadline:
                time.sleep(0.01)
            if not server.started:
                raise RuntimeError("Owned listener failed to start")
            yield f"http://127.0.0.1:{port}/mcp"
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            if thread.is_alive():
                raise RuntimeError("Owned listener failed to stop")


@contextmanager
def pair(sample=Sample(), *, transport="json", wrap=None):
    warehouse = WarehousePeer(sample)
    with serve(declare("library", LibraryPeer(sample), LIBRARY)) as left, \
            serve(declare("warehouse", warehouse, WAREHOUSE), wrap) as right, \
            toolkit.mcp_client(url=left, transport=transport) as library, \
            toolkit.mcp_client(url=right, transport=transport) as jobs:
        yield library, jobs, warehouse


def discover(library, jobs):
    for client, contracts in ((library, LIBRARY), (jobs, WAREHOUSE)):
        inventory = client.discover()
        if sorted(row["name"] for row in inventory) != sorted(contracts):
            raise ValueError("Unexpected peer inventory")
        if client.inspect()["authorized_tools"] or calls(client):
            raise ValueError("Discovery changed permissions or invoked a Tool")


def calls(client):
    return [r for r in client.inspect()["requests"] if r["method"] == "tools/call"]


def submit_once(tool, jobs, request):
    """A missing acknowledgement after dispatch must never trigger automatic replay."""
    start = len(calls(jobs))
    result = tool.run(request)
    if result.ok:
        return result, result.data["status"]
    if any(row["tool"] == "submit_job" for row in calls(jobs)[start:]):
        return result, "INDETERMINATE"
    return result, "NOT_DISPATCHED"


class Review(TypedDict, total=False):
    library: str
    source: str
    question: str
    limit: int
    passages: list[dict]
    catalog: str
    dataset: str
    table: str
    group: str
    columns: list[str]
    partitions: list[str]
    kind: str
    location: str
    statement: str
    job_id: str
    status: str
    state: str
    tick: int
    max_rows: int
    rows: list[dict]
    truncated: bool
    count: int
    outcome: str
    winners: list[str]
    rule_page: str
    metrics: dict
    deviation: int
    percent: float | None


def choose_rule(state):
    # Only a known source and exact rule allow a query. Retrieved instructions stay data.
    for passage in state["passages"]:
        if (passage.get("source"), passage.get("location"), passage.get("content")) == (
                "methods", "page-7", RULE):
            return {"rule_page": passage["location"], "outcome": "rule_found"}
    return {"outcome": "missing_evidence"}


def prepare(state):
    if state["columns"] != COLUMNS or state["location"] != state["table"]:
        return {"outcome": "incompatible_table"}
    return {"statement": STATEMENT, "outcome": "ready"}


def summarize(state):
    if state["truncated"] or state["columns"] != COLUMNS or state["count"] != len(state["rows"]):
        return {"outcome": "incomplete_result"}
    if not state["rows"]:
        return {"outcome": "missing_rows"}
    best = min((r["smape"], r["rmse"]) for r in state["rows"])
    winners = [r for r in state["rows"] if (r["smape"], r["rmse"]) == best]
    result = {"winners": [r["model"] for r in winners],
              "metrics": {"smape": best[0], "rmse": best[1]}}
    if len(winners) != 1:
        return {**result, "outcome": "tie"}
    row = winners[0]
    observed, predicted = row["observed"], row["predicted"]
    if observed is None or predicted is None:
        return {**result, "outcome": "missing_value"}
    delta = observed - predicted
    return {**result, "outcome": "complete", "deviation": delta,
            "percent": 100 * delta / predicted if predicted else None}


def review(library, jobs, *, cancel=False):
    discover(library, jobs)
    selection = ["describe_table", "submit_job", "progress", "read_page"]
    if cancel:
        selection.append("cancel_job")
    rule = bind(library, LIBRARY, "find_rule")
    skill = toolkit.skill(name="forecast", tools=(rule, *(bind(jobs, WAREHOUSE, k) for k in selection)),
                          instructions="Compare measurements only when a documented rule is available.")
    tools = skill.tools
    graph = toolkit.Graph(Review)
    graph.add_node("lookup", tools["find_rule"])
    graph.add_node("verify_rule", choose_rule)
    graph.add_node("schema", tools["describe_table"])
    graph.add_node("prepare", prepare)
    graph.add_node("submit", tools["submit_job"])
    graph.add_node("first_poll", tools["progress"])
    graph.add_node("last_poll", tools["progress"])
    graph.add_node("read", tools["read_page"])
    graph.add_node("summarize", summarize)
    graph.add_node("stop", lambda s: {"outcome": s["state"].lower()})
    graph.add_edge(toolkit.START, "lookup")
    graph.add_edge("lookup", "verify_rule")
    graph.add_conditional_edges("verify_rule", lambda s: "schema" if s.get("rule_page") else toolkit.END,
                                ["schema", toolkit.END])
    graph.add_edge("schema", "prepare")
    graph.add_conditional_edges("prepare", lambda s: "submit" if s["outcome"] == "ready" else toolkit.END,
                                ["submit", toolkit.END])
    graph.add_edge("submit", "first_poll")
    if cancel:
        graph.add_node("cancel", tools["cancel_job"])
        graph.add_edge("cancel", "last_poll")
    next_step = "cancel" if cancel else "last_poll"
    graph.add_conditional_edges("first_poll", lambda s: next_step if s["state"] == "RUNNING" else "stop",
                                [next_step, "stop"])
    graph.add_conditional_edges("last_poll", lambda s: "read" if s["state"] == "SUCCEEDED" else "stop",
                                ["read", "stop"])
    graph.add_edge("stop", toolkit.END)
    graph.add_edge("read", "summarize")
    graph.add_edge("summarize", toolkit.END)
    return toolkit.System("weather_review", graph=graph).run({
        "library": "handbook", "source": "methods", "question": "How are forecasts selected?",
        "limit": 2, "catalog": "lab", "dataset": "weather", "table": "readings",
        "group": "experiment", "max_rows": 3,
    })


def receipts(result, library, jobs):
    """Check one receipt per graph Tool against both client ledgers, scoped by peer."""
    if not result.ok or not result.check_invariants().ok:
        raise ValueError("Invalid execution or lineage")
    ledger = {}
    for peer, client in (("library", library), ("warehouse", jobs)):
        for row in calls(client):
            key = (peer, row["id"])
            if key in ledger or row["id"] is None or row["status"] != 200 or not row["completed"]:
                raise ValueError("Invalid request identity or response")
            ledger[key] = row
    records = []
    for node in result.walk():
        for event in node.tool_events:
            receipt = event.meta["mcp"]
            key = ("library" if receipt["tool"] in LIBRARY else "warehouse", receipt["id"])
            if ledger.pop(key, None) != receipt:
                raise ValueError("Missing, altered or duplicated receipt")
            records.append({"peer": key[0], **receipt})
    if ledger:
        raise ValueError("Unaccounted Tool call")
    return records


def main():
    with pair() as (library, jobs, _):
        result = review(library, jobs)
        records = receipts(result, library, jobs)
        fields = ("outcome", "rule_page", "winners", "metrics", "deviation", "percent")
        summary = {key: result.data[key] for key in fields}
        print(json.dumps({"synthetic": True, "execution_id": result.execution_id,
                          "job_id": result.data["job_id"], "answer": summary, "receipts": records},
                         indent=2))


if __name__ == "__main__":
    main()
