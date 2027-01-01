"""Pure semantic selection; no SDK/tool execution or numeric ID transplantation."""

import ast
import copy
import hashlib


def digest(node):
    return hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()


def delta_key(diff, expression=False):
    lines = diff.splitlines()
    old = [
        line[1:].strip()
        for line in lines
        if line.startswith("-") and not line.startswith("---")
    ]
    new = [
        line[1:].strip()
        for line in lines
        if line.startswith("+") and not line.startswith("+++")
    ]
    if len(old) != 1 or len(new) != 1:
        return None
    if expression:
        import re

        pattern = r"payload\.model_dump\(mode=[^)]*\)"
        a, b = re.search(pattern, old[0]), re.search(pattern, new[0])
        if not a or not b:
            return None
        # Reconstruct the complete changed statement; reject any other edit on
        # the same line rather than accepting a matching embedded expression.
        tail = []
        added_index = next(
            i
            for i, line in enumerate(lines)
            if line.startswith("+") and not line.startswith("+++")
        )
        old_statement, new_statement = None, None
        for line in [""] + lines[added_index + 1 :]:
            if line and not line.startswith(" "):
                break
            if line:
                tail.append(line[1:].strip())
            try:
                old_statement = ast.parse("\n".join(old + tail))
                new_statement = ast.parse("\n".join(new + tail))
                break
            except SyntaxError:
                continue
        if old_statement is None or new_statement is None:
            return None
        clone = copy.deepcopy(new_statement)
        before_calls = [
            n
            for n in ast.walk(old_statement)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "model_dump"
        ]
        after_calls = [
            n
            for n in ast.walk(clone)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "model_dump"
        ]
        if len(before_calls) != 1 or len(after_calls) != 1:
            return None
        if len(before_calls[0].keywords) != 1 or len(after_calls[0].keywords) != 1:
            return None
        if (
            before_calls[0].keywords[0].arg != "mode"
            or after_calls[0].keywords[0].arg != "mode"
        ):
            return None
        after_calls[0].keywords[0].value = copy.deepcopy(
            before_calls[0].keywords[0].value
        )
        if digest(clone) != digest(old_statement):
            return None
        old, new = [a.group()], [b.group()]
    try:
        return digest(ast.parse(old[0])), digest(ast.parse(new[0]))
    except SyntaxError:
        return None


def match_four(current_rows, references, current_source_sha):
    if (
        len(references["rows"]) != 4
        or references["source_mcp_sha256"] != current_source_sha
    ):
        raise ValueError("reference/current source binding mismatch")
    matches = []
    for ref in references["rows"]:
        expected = ref["removed_AST_sha256"], ref["added_AST_sha256"]
        found = [
            row
            for row in current_rows
            if row["original_function_AST_sha256"] == ref["current_function_AST_sha256"]
            and delta_key(
                row["diff"], ref["semantic_match_scope"] == "model_dump expression"
            )
            == expected
        ]
        if len(found) != 1:
            raise ValueError("current semantic delta absent or ambiguous")
        matches.append(
            {
                "current_id": found[0]["id"],
                "diff_sha256": hashlib.sha256(found[0]["diff"].encode()).hexdigest(),
                "historical_reference_only": ref["historical_reference_only"],
            }
        )
    if len({row["current_id"] for row in matches}) != 4:
        raise ValueError("four unique current variants required")
    return matches


PILOT_IDS = ('agentic_systems._mcp.xǁ_Clientǁtool__mutmut_87', 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_88', 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_89')
EXPECTED_FOUR = [{'current_id': 'agentic_systems._mcp.x__validate__mutmut_21', 'historical_reference_only': 'agentic_systems._mcp.x__validate__mutmut_21', 'diff_sha256': '4b62b5ef982d361e87f0d2168db9c48128151493e6f91cf873b3e87c2ec4b43e'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_87', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_87', 'diff_sha256': 'eb5007abe0f5d22d7bc53884933c618b2871fd3697e87fc141e76fceca95bd4f'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_88', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_88', 'diff_sha256': '42889e5457ac6ea8dc43e2ddf43bd60d8bfe1d6ec4ec12cd5e82a68e478510c6'}, {'current_id': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_89', 'historical_reference_only': 'agentic_systems._mcp.xǁ_Clientǁtool__mutmut_89', 'diff_sha256': 'a528bc27bc40a358a0643d40154559cdc2c0999d4522b9a5945923aec8651244'}]


def json_rows(selected):
    if selected != EXPECTED_FOUR:
        raise RuntimeError("four-case identity or delta drift")
    rows = selected[1:]
    if tuple(row["current_id"] for row in rows) != PILOT_IDS:
        raise RuntimeError("JSON selection mismatch")
    return rows
