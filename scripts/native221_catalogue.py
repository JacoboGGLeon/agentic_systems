"""Pure, conservative historical-diff selection. Never imports SDK or mutmut.

Only line endings and unified-diff coordinates are normalized.
Every changed line and every supplied context line remains part of the key.
Unmatched/ambiguous historical rows remain unresolved, never numeric fallbacks.
"""

import hashlib
import json
import re


_ID = re.compile(
    r"agentic_systems\.(?:_tools|_context|_doctor)\."
    r"(?P<function>x[^\s.]+)__mutmut_[1-9][0-9]*\Z"
)
_HUNK = re.compile(r"@@ -[0-9]+(?:,[0-9]+)? \+[0-9]+(?:,[0-9]+)? @@(?:.*)\Z")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def family(identity):
    """Return complete module/function identity, excluding only variant number."""
    if not isinstance(identity, str) or not _ID.fullmatch(identity):
        raise ValueError("unsupported catalogue identity")
    return identity.rsplit("__mutmut_", 1)[0]


def signature(diff):
    """Normalize the complete unified diff; reject incomplete/unexpected syntax."""
    if not isinstance(diff, str) or len(diff.encode("utf-8")) > 1048576:
        raise ValueError("diff type/size")
    lines = diff.splitlines()
    if (
        len(lines) < 4
        or not lines[0].startswith("--- ")
        or not lines[1].startswith("+++ ")
    ):
        raise ValueError("unified diff headers required")
    hunks, current, removed, added = [], None, 0, 0
    old_left = new_left = 0
    for line in lines[2:]:
        if _HUNK.fullmatch(line):
            if current is not None and (old_left or new_left):
                raise ValueError("hunk length mismatch")
            counts = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            old_left = int(counts[2] or 1)
            new_left = int(counts[4] or 1)
            current = []
            hunks.append(current)
        elif current is not None and line[:1] in (" ", "-", "+"):
            marker, content = line[0], line[1:]
            current.append([marker, _sha(content.encode("utf-8"))])
            old_left -= marker != "+"
            new_left -= marker != "-"
            removed += marker == "-"
            added += marker == "+"
            if min(old_left, new_left) < 0:
                raise ValueError("hunk length mismatch")
        elif line == "\\ No newline at end of file" and current:
            current.append(["\\", "No newline at end of file"])
        else:
            raise ValueError("unsupported diff syntax")
    if not hunks or old_left or new_left or not (removed or added):
        raise ValueError("incomplete/empty diff")
    encoded = json.dumps(hunks, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    return {"hunks": hunks, "sha256": _sha(encoded)}


def match(rows, reference):
    """Return all 222 reference outcomes; ambiguity never selects a current ID.

    rows: list of {id: full official identity, diff: unified diff text}.
    reference: native221-reference/1 JSON object, including exactly 222 rows.
    A context mismatch in remember/report is deliberately NOT inferred/remapped.
    """
    if (
        not isinstance(reference, dict)
        or reference.get("format") != "native221-reference/1"
    ):
        raise ValueError("reference format")
    refs = reference.get("rows")
    if not isinstance(rows, list) or not isinstance(refs, list) or len(refs) != 222:
        raise ValueError("catalogue/reference shape")
    index, seen = {}, set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("row shape")
        identity = row.get("id")
        target = family(identity)
        if identity in seen:
            raise ValueError("duplicate current identity")
        seen.add(identity)
        normalized = signature(row.get("diff"))
        key = (target, normalized["sha256"])
        index.setdefault(key, []).append((identity, _sha(row["diff"].encode("utf-8"))))
    results, seen_refs = [], set()
    for ref in refs:
        identity = ref["historical_id"]
        target = family(identity)
        if identity in seen_refs or ref["function"] != target:
            raise ValueError("duplicate/mismatched reference identity")
        seen_refs.add(identity)
        normalized = ref["signature"]
        calculated = _sha(
            json.dumps(
                normalized["hunks"], ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
        )
        if calculated != normalized["sha256"]:
            raise ValueError("reference signature drift")
        found = index.get((target, calculated), [])
        results.append(
            {
                "historical_id": identity,
                "current_id": found[0][0] if len(found) == 1 else None,
                "status": "UNIQUE_DIFF_MATCH_NOT_VERDICT"
                if len(found) == 1
                else "AMBIGUOUS"
                if found
                else "NO_MATCH",
                "diff_sha256": found[0][1] if len(found) == 1 else None,
            }
        )
    selected = [row["current_id"] for row in results if row["current_id"] is not None]
    if len(selected) != len(set(selected)):
        raise ValueError("current identity reused by historical references")
    return results
