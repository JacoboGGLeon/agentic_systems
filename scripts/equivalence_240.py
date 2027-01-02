"""Closed set of approved behavioral equivalences. Never evaluate generated code."""

import ast
import hashlib
import json
from pathlib import Path
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]
PIN = "c572039d582dfa4a0dd83d3a83afdb6db2bd8bf3a2bcd69167719ee177438b83"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(node):
    return sha(ast.dump(node).encode())


def one(tree, kind, predicate):
    (result,) = (n for n in ast.walk(tree) if isinstance(n, kind) and predicate(n))
    return result


def recover(v, entry, source):
    """Bind a unique single-line catalogue edit to the original function."""
    key = v["id"]
    patch = entry["diff"].splitlines()
    check(
        entry["module"] == v["module"]
        and patch[:2] == ["--- " + v["module"], "+++ " + v["module"]],
        key,
    )
    check(sha(entry["diff"].encode()) == v["diff_sha256"] == entry["diff_sha256"], key)
    fn = one(
        ast.parse(source),
        (ast.FunctionDef, ast.AsyncFunctionDef),
        lambda n: digest(n) == entry["original_function_AST_sha256"],
    )
    start = min([fn.lineno] + [d.lineno for d in fn.decorator_list])
    lines = textwrap.dedent(
        "\n".join(source.splitlines()[start - 1 : fn.end_lineno])
    ).splitlines()
    body = patch[3:]
    (old,) = (s[1:] for s in body if s.startswith("-"))
    (new,) = (s[1:] for s in body if s.startswith("+"))
    context = [s[1:] for s in body if s.startswith((" ", "-"))]
    (pos,) = (i for i in range(len(lines)) if lines[i : i + len(context)] == context)
    pos += body.index("-" + old)
    check(lines[pos] == old and old != new, key)
    lines[pos] = new
    (changed,) = ast.parse("\n".join(lines)).body
    check(digest(changed) == v["mutant_ast"], key)
    return fn, ast.increment_lineno(changed, start - 1), start + pos


def static_alias(n):
    if isinstance(n, ast.Name):
        return n.id in {"Any", "str", "BaseModel", "_NativeTool", "Validator"}
    if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name):
        args = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
        return n.value.id in {"type", "dict", "list", "tuple"} and all(
            static_alias(a) or isinstance(a, ast.Constant) and a.value is Ellipsis
            for a in args
        )
    return False


def semantic(tree, line, rule, changed):
    """Normalize the affected expression only, retaining all surrounding evaluation."""
    if rule.startswith("CAST_"):
        call = one(
            tree, ast.Call, lambda n: n.lineno == line and ast.unparse(n.func) == "cast"
        )
        typ, value = call.args
        check(
            not call.keywords
            and (ast.unparse(typ) == "None" if changed else static_alias(typ)),
            line,
        )
        call.args[0] = ast.Constant(None)
        return (
            "typing.cast estándar, nombres vinculados y tipos incorporados de Python >=3.10. "
            "Se conserva íntegro el argumento de valor y se excluyen inspección de marcos, "
            "reasignación de símbolos, efectos de agotamiento de recursos y tipado estático."
        )
    if rule == "SYS_VERSION":
        cmp = one(tree, ast.Compare, lambda n: n.lineno == line)
        check(
            ast.unparse(cmp.left) == "sys.version_info"
            and len(sys.version_info) == 5
            and ast.literal_eval(cmp.comparators[0]) == (3, 11)
            and len(cmp.ops) == 1
            and isinstance(cmp.ops[0], ast.Gt if changed else ast.GtE),
            line,
        )
        cmp.ops = [ast.Gt()]
        return "sys.version_info real tiene cinco componentes. Nunca iguala el par (3, 11). Se excluye un par simulado."
    if rule in {"SSE_FIRST", "LOCAL_CLEANUP"}:
        flag, condition = (
            ("first", "first and len(buffer) >= 3")
            if rule == "SSE_FIRST"
            else ("success", "not success")
        )
        (use,) = (
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Name) and n.id == flag and isinstance(n.ctx, ast.Load)
        )
        one(
            tree,
            ast.If,
            lambda n: ast.unparse(n.test) == condition and use in ast.walk(n.test),
        )
        assign = one(
            tree,
            ast.Assign,
            lambda n: n.lineno == line and ast.unparse(n.targets[0]) == flag,
        )
        check(ast.literal_eval(assign.value) is (None if changed else False), line)
        assign.value = ast.Constant(False)
        return f"Única lectura de {flag} en {condition}. False y None eligen la misma rama. Sin inspección de locales."
    check(rule == "NAME_FALLBACK", rule)
    call = one(
        tree, ast.Call, lambda n: n.lineno == line and ast.unparse(n.func) == "getattr"
    )
    check(
        ast.unparse(call)
        == "getattr(fn, '__name__', " + ("None)" if changed else "'')"),
        line,
    )
    guard = one(tree, ast.If, lambda n: n.lineno == line + 1)
    check(
        ast.unparse(guard.test)
        == "not isinstance(selected, str) or not selected.strip()"
        and ast.unparse(guard.body[0]) == "raise ValueError('Tool name is required')",
        line,
    )
    call.args[2] = ast.Constant(None)
    return (
        "getattr estándar conserva todo atributo presente. Si falta, None falla el tipo y la cadena vacía "
        "falla strip antes del mismo ValueError. Sin introspección de locales ni trazas internas."
    )


def owner(old, new, line, number, i):
    for tree, changed in [(old, False), (new, True)]:
        if number < 40:
            call = one(
                tree,
                ast.Call,
                lambda x: x.lineno == line and ast.unparse(x.func) == "cast",
            )
            check(
                len(call.args) == 2
                and not call.keywords
                and ast.unparse(call.args[1]) == "guard",
                i,
            )
            typ = ast.literal_eval(call.args[0])
            check(typ is None or type(typ) is str, i)
            call.args[0] = ast.Constant(None)
            rule = "CAST_LITERAL"
        elif number == 77:
            tail = tree
            for _ in range(3):
                tail = tail.body[-1]
                check(isinstance(tail, ast.AsyncWith), i)
            loop = tail.body[-1]
            check(
                isinstance(loop, ast.While)
                and not loop.orelse
                and ast.literal_eval(loop.test) is True,
                i,
            )
            (stop,) = [
                n
                for n in loop.body
                if isinstance(n, ast.If) and ast.unparse(n.test) == "entry is None"
            ]
            check(
                len(stop.body) == 1
                and stop.body[0].lineno == line
                and ast.unparse(stop.body[0]) == ("return" if changed else "break"),
                i,
            )
            stop.body[0] = ast.Return()
            rule = "TAIL_BREAK"
        else:
            clause = one(
                tree,
                ast.ExceptHandler,
                lambda n: (
                    n.lineno <= line <= n.end_lineno and n.body[0].lineno == line - 1
                ),
            )
            assign, test = clause.body[:2]
            check(
                ast.unparse(assign).startswith(
                    "receipt = next((dict(r) for r in guard.records[before:]"
                )
                and ast.unparse(assign).endswith(", None)")
                and isinstance(test, ast.If),
                i,
            )
            call = one(test, ast.Call, lambda n: ast.unparse(n.func) == "receipt.get")
            check(
                isinstance(test.test, ast.BoolOp)
                and isinstance(test.test.op, ast.And)
                and len(test.test.values) == 2
                and ast.unparse(test.test.values[0]) == "receipt is not None"
                and isinstance(test.test.values[1], ast.UnaryOp)
                and isinstance(test.test.values[1].op, ast.Not)
                and test.test.values[1].operand is call
                and ast.literal_eval(call.args[0]) == "completed"
                and not call.keywords,
                i,
            )
            if changed:
                check(
                    len(call.args) == 1
                    or (len(call.args) == 2 and ast.literal_eval(call.args[1]) is None),
                    i,
                )
            else:
                check(
                    len(call.args) == 2 and ast.literal_eval(call.args[1]) is False, i
                )
            call.args = call.args[:1]
            rule = "NEGATED_DICT_DEFAULT"
    check(digest(old) == digest(new), i)
    return rule


def verify(files, rows):
    raw = (ROOT / "release/equivalents-2.4.0.json").read_bytes()
    check(sha(raw) == PIN, "Equivalence policy drift")
    approved = json.loads(raw)["equivalents"]
    check(
        len(approved) == len({x["id"] for x in approved}) == 29, "Equivalence inventory"
    )
    by_id = {r["id"]: r for r in rows}
    catalogue = {
        r["id"]: r for r in json.loads(files["catalogue/catalogue.json"])["rows"]
    }
    for proof in approved:
        i = proof["id"]
        row = by_id[i]
        check(
            row["module"] == proof["source"]
            and all(row[k] == proof[k] for k in ("diff_sha256", "mutant_ast")),
            "Equivalence identity",
        )
        src = (ROOT / row["module"]).read_text(encoding="utf8")
        old, new, line = recover(row, catalogue[i], src)
        check(line == proof["line"], "Equivalence site")
        rule = proof["rule"]
        if rule in ("CAST_LITERAL", "NEGATED_DICT_DEFAULT", "TAIL_BREAK"):
            check(
                row["decision"] == "REVIEW_SINGLE_TEST_PASS"
                and i.startswith("agentic_systems._mcp.xǁ_Clientǁ_owner__mutmut_"),
                "Owner candidate",
            )
            check(
                owner(old, new, line, int(i.rsplit("_", 1)[1]), i) == rule, "Owner rule"
            )
        else:
            check(row["decision"] == "REVIEW_EQUIVALENCE", "Domain candidate")
            semantic(old, line, rule, False)
            semantic(new, line, rule, True)
        check(
            digest(old) == digest(new) == proof["normal_ast"],
            "Different observable expression",
        )
    return {r["id"]: r["rule"] for r in approved}
