"""Profile-only decisions for the final review. No effect on publication."""

import ast
import json
from pathlib import Path

from equivalence_240 import check, digest, one, recover, sha

ROOT = Path(__file__).resolve().parents[1]
PIN = "08ceba8c9e35cc671d67a1f7acbcf6e9895356269f735cb1e5122f168e7ef726"


def canonical(tree, rule, line, changed):
    def call(name):
        return one(
            tree,
            ast.Call,
            lambda t: t.lineno <= line <= t.end_lineno and ast.unparse(t.func) == name,
        )

    def literal(node, a, b):
        check(
            isinstance(node, ast.Constant) and node.value == (b if changed else a), rule
        )
        node.value = a

    if rule in ("ENSURE_ASCII", "ALLOW_NAN"):
        opts = {kw.arg: kw.value for kw in call("json.dumps").keywords}
        field = "allow_nan" if rule == "ALLOW_NAN" else "ensure_ascii"
        value = opts[field]
        check(value.value is (None if changed else False), field)
        value.value = False
        check(opts["ensure_ascii"].value is False, "fast encoder")
    elif rule == "VIEW_FLAG":
        stmt = one(tree, ast.Assign, lambda t: t.lineno == line)
        check(
            ast.unparse(stmt.targets[0]) == "self._is_view"
            and stmt.value.value is (None if changed else False),
            rule,
        )
        stmt.value.value = False
    elif rule == "RESOURCE_CAST":
        cast = call("cast")
        check(
            ast.unparse(cast.args[0]) == ("None" if changed else "Mapping[str, Any]")
            and ast.unparse(cast.args[1]) == "resources",
            rule,
        )
        cast.args[0] = ast.Constant(None)
    elif rule == "ROUTE":
        methods = next(k.value for k in call("Route").keywords if k.arg == "methods")
        (method,) = methods.elts
        literal(method, "POST", "post")
    elif rule == "EXTRA_NAME":
        name = call("distribution.metadata.get_all").args[0]
        check(name.value.lower() == "provides-extra", rule)
        name.value = "Provides-Extra"
    elif rule == "MARKER":
        target = call("req.marker.evaluate")
        check(
            ast.literal_eval(target.args[0]) == (None if changed else {"extra": ""}),
            rule,
        )
        target.args[0] = ast.Constant(None)
    elif rule == "REPEATED_JSON":
        expr = call("_json_bytes")
        block = one(
            tree,
            ast.If,
            lambda t: (
                len(t.orelse) > 1 and getattr(t.orelse[-2], "value", None) is expr
            ),
        )
        check(
            ast.unparse(block.orelse[-1]) == "_validate(arguments[3], result)"
            and ast.unparse(expr.args[0]) == ("None" if changed else "result"),
            rule,
        )
        expr.args[0] = ast.Constant(None)
    elif rule == "HEADER_NAME":
        names = {
            "accept-encoding",
            "mcp-session-id",
            "mcp-protocol-version",
            "content-type",
        }
        token = one(
            tree,
            ast.Constant,
            lambda n: (
                n.lineno == line
                and isinstance(n.value, str)
                and n.value.lower() in names
            ),
        )
        token.value = token.value.lower()
    else:
        raise ValueError("Unapproved normalization")
    return digest(tree)


def admit(rows, files, scope):
    raw = (ROOT / "release/scope18.json").read_bytes()
    check(sha(raw) == PIN, "review digest")
    policy = json.loads(raw)
    check(scope == policy["parent"], "different profile")
    catalogue = {
        x["id"]: x for x in json.loads(files["catalogue/catalogue.json"])["rows"]
    }
    pending = {
        x["id"]: x
        for x in rows
        if x["decision"] not in ("KILLED", "EQUIVALENT", "PROFILE_EQUIVALENT")
    }
    entries = policy["rows"]
    check(
        len(entries) == len(pending) == 18
        and {x["id"] for x in entries} == set(pending),
        "review population",
    )
    accepted = {}
    for entry in entries:
        key = entry["id"]
        row = pending[key]
        check(
            row["decision"] == entry["prior_decision"]
            and all(
                row[k] == entry[k] for k in ("module", "mutant_ast", "diff_sha256")
            ),
            key,
        )
        src = (ROOT / row["module"]).read_bytes()
        check(sha(src) == entry["source_sha256"], "source drift")
        old, new, line = recover(row, catalogue[key], src.decode())
        check(line == entry["line"], "site drift")
        if entry["disposition"] == "OPEN_PUBLIC_VALUE":
            check(
                key == "agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_45"
                and entry["rule"] == "OBSERVABLE_HEADER_VALUE",
                key,
            )
            continue
        rule = entry["rule"]
        check(
            entry["disposition"] == "PROFILE_EQUIVALENT"
            and canonical(old, rule, line, False) == canonical(new, rule, line, True),
            key,
        )
        accepted[key] = rule
    check(len(accepted) == 17, "profile count")
    for key, rule in accepted.items():
        row = pending[key]
        row.update(
            previous_decision=row["decision"],
            decision="PROFILE_EQUIVALENT",
            equivalence_rule=rule,
            scope_sha256=PIN,
        )
    return dict(scope, additional_review_sha256=PIN)
