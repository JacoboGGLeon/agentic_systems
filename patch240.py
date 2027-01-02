"""Rebuild a single catalogued function. No imports from the product."""
import ast
import hashlib
import re


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reconstruct(case, raw):
    path = case['module']
    require(sha(raw) == case['source'] and sha(case['diff'].encode()) == case['diff_sha256'], 'input digest')
    lines = raw.decode().splitlines()
    diff = case['diff'].splitlines()
    require(diff[:2] == ['--- ' + path, '+++ ' + path], 'path')
    match = re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', diff[2])
    require(match and match[1] == match[3] and all(x.startswith((' ', '-', '+')) for x in diff[3:]), 'hunk')
    old = [x[1:] for x in diff[3:] if not x.startswith('+')]
    new = [x[1:] for x in diff[3:] if not x.startswith('-')]
    require(len(old) == int(match[2] or 1) and len(new) == int(match[4] or 1), 'counts')
    offset = next(i for i, x in enumerate(diff[3:]) if x.startswith('-'))
    start = case['lines'][0] - 1 - offset
    first = start + 2 - int(match[1])
    line = start + 1
    removed = []
    for x in diff[3:]:
        if x.startswith('-'):
            removed.append(line)
        if not x.startswith('+'):
            line += 1
    require(removed == case['lines'] and first > 0, 'changed lines')
    indent = len(lines[first-1]) - len(lines[first-1].lstrip())
    def align(items):
        return [(' ' * indent + x if x else '') for x in items]

    require(lines[start:start+len(old)] == align(old), 'context')
    changed = '\n'.join(lines[:start] + align(new) + lines[start+len(old):]) + '\n'
    for text, key in ((raw, 'original'), (changed, 'mutant_ast')):
        tree = ast.parse(text)
        fn, = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and min([n.lineno] + [d.lineno for d in n.decorator_list]) == first]
        require(sha(ast.dump(fn).encode()) == case[key], 'function identity')
    require(case['original'] != case['mutant_ast'], 'empty change')
    return changed, first, fn.name
