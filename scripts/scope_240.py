"""Check a closed set of profile-specific equivalences without executing variants."""

import ast
import json
from pathlib import Path
from equivalence_240 import check, digest, one, recover, sha

PIN = "6dd05fe2d8d3c59961e48c548563682a8b593c4984c325762d5ca1022b48dfc1"
ROOT = Path(__file__).resolve().parents[1]


def normalize(fn, line, rule, changed):
    def at(kind):
        return one(fn, kind, lambda n: n.lineno == line)

    def call(name):
        return one(
            fn,
            ast.Call,
            lambda n: n.lineno <= line <= n.end_lineno and ast.unparse(n.func) == name,
        )

    if rule == "OWNER":
        block = one(
            fn, ast.Try, lambda n: n.lineno < line < n.handlers[0].lineno == 780
        )
        (handler,) = block.handlers
        check(
            handler.name is None
            and ast.unparse(handler.type) == "(Exception, asyncio.CancelledError)"
            and "future.set_result((_ProtocolError('MCP call failed or deadline exceeded'), receipt))"
            in ast.unparse(handler)
            and not any(isinstance(t, ast.Raise) for t in ast.walk(handler)),
            "owner error propagation",
        )
        raised = at(ast.Raise)
        check(
            raised.exc is call("_ProtocolError") and raised.cause is None, "owner error"
        )
        (arg,) = raised.exc.args
        check(
            isinstance(arg, ast.Constant)
            and (arg.value is None or isinstance(arg.value, str)),
            "dynamic message",
        )
        arg.value = ""
    elif rule == "CAST":
        expr = call("cast")
        check(
            ast.unparse(expr.args[0]) == ("None" if changed else "dict[str, Any]")
            and ast.unparse(expr.args[1]) == "value",
            "cast value",
        )
        expr.args[0] = ast.Constant(None)
    elif rule in ("HTTP_DEFAULT", "EVENT_STORE", "DECODE_DEFAULT_ERRORS"):
        name, key, value = {
            "HTTP_DEFAULT": ("httpx.AsyncClient", "follow_redirects", False),
            "EVENT_STORE": ("StreamableHTTPSessionManager", "event_store", None),
            "DECODE_DEFAULT_ERRORS": ("line.decode", "errors", "strict"),
        }[rule]
        expr = call(name)
        matching = [arg for arg in expr.keywords if arg.arg == key]
        if changed:
            check(not matching, key)
        else:
            (arg,) = matching
            check(ast.literal_eval(arg.value) == value, key)
            expr.keywords.remove(arg)
    elif rule == "DECODE_DEFAULT_ENCODING":
        expr = call("line.decode")
        check(
            [ast.literal_eval(a) for a in expr.args] == ([] if changed else ["utf-8"]),
            "decode",
        )
        expr.args.clear()
    elif rule == "CONTENT_DEFAULT":
        expr = call("response.headers.get")
        check(
            [ast.literal_eval(a) for a in expr.args]
            == ["content-type", "XXXX" if changed else ""],
            "media fallback",
        )
        expr.args[1] = ast.Constant("")
    elif rule in ("METADATA", "METHOD_CASE", "CODEC_NAME", "HEADER_CASE"):
        if rule == "METADATA":
            arg = call("version").args[0]
            check(arg.value.lower() == "mcp", "distribution")
        elif rule == "METHOD_CASE":
            arg = call("httpx.Request").args[0]
            check(arg.value.upper() in ("DELETE", "POST"), "method")
        elif rule == "CODEC_NAME":
            arg = one(
                fn,
                ast.Constant,
                lambda n: n.lineno == line and n.value in ("utf-8", "UTF-8"),
            )
        else:
            allowed = {
                "mcp-session-id",
                "content-encoding",
                "content-type",
                "authorization",
                "proxy-authorization",
                "cookie",
                "last-event-id",
                "set-cookie",
            }
            for token in ast.walk(fn):
                if (
                    isinstance(token, ast.Constant)
                    and token.lineno == line
                    and isinstance(token.value, str)
                    and token.value.lower() in allowed
                ):
                    token.value = token.value.lower()
            return
        arg.value = arg.value.lower()
    else:
        raise ValueError(rule)


def verify(rows, catalogue, raw):
    check(sha(raw) == PIN, "profile scope digest")
    policy = json.loads(raw)
    check(
        policy["lock"]
        == "a384f03bac8ec3e85cd132d628c1639cf150dacb4f0e1f8bcf0b4de248963f72",
        "profile lock",
    )
    ledger = {r["id"]: r for r in rows}
    result = {}
    for entry in policy["rows"]:
        key = entry["id"]
        r = ledger[key]
        check(
            key not in result
            and r["decision"]
            in ("REVIEW_EQUIVALENCE", "REVIEW_FAILURE", "REVIEW_SINGLE_TEST_PASS")
            and all(entry[k] == r[k] for k in ("module", "diff_sha256", "mutant_ast")),
            "ineligible case",
        )
        source = (ROOT / r["module"]).read_bytes()
        check(sha(source) == entry["source"], "profile source drift")
        old, new, line = recover(r, catalogue[key], source.decode())
        normalize(old, line, entry["rule"], False)
        normalize(new, line, entry["rule"], True)
        check(digest(old) == digest(new), key)
        result[key] = entry["rule"]
    check(len(result) == 67, "scope count")
    return result


def admit(rows, files):
    """Replay the approved profile only, independently of the verifier host."""
    raw = (ROOT / "release/scope67.json").read_bytes()
    catalogue = {
        r["id"]: r for r in json.loads(files["catalogue/catalogue.json"])["rows"]
    }
    check(len({r["id"] for r in rows}) == len(rows), "duplicate ledger entry")
    accepted = verify(rows, catalogue, raw)
    policy = json.loads(raw)
    for row in rows:
        if row["id"] in accepted:
            row.update(
                previous_decision=row["decision"],
                decision="PROFILE_EQUIVALENT",
                equivalence_rule=accepted[row["id"]],
                scope_sha256=PIN,
            )
    return dict(
        profile=policy["profile"],
        scope=policy["scope"],
        lock=policy["lock"],
        sha256=PIN,
    )
