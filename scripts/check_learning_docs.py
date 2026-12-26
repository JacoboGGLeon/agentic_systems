"""Check current learning navigation and target-version metadata, preserving history."""
import ast
import csv
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
VERSION = r'\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?(?:\.post\d+)?(?:\.dev\d+)?'
SDK_PIN = re.compile(r'agentic-systems(?:\[[^\]]*\])?\s*==\s*(' + VERSION + r')(?![\w.])')


def project_version(root):
    module = ast.parse((root / "src/agentic_systems/__init__.py").read_text())
    return next(ast.literal_eval(node.value) for node in module.body
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets))


def release_pages(root, version):
    assert re.fullmatch(VERSION, version), version
    suffix = re.match(r'\d+\.\d+\.\d+', version)[0].replace('.', '')
    return {root / 'docs' / f'{prefix}_{suffix}.md' for prefix in ('RELEASE_NOTES', 'VALIDATION')}


def frozen_fixture_pages(root):
    """Verify exact historical authoring inputs, not current SDK guidance."""
    manifest = root / 'examples/skill_packages_interop/provenance.json'
    if not manifest.exists():
        return set()
    data = json.loads(manifest.read_text(encoding='utf-8'))
    assert data['role'] == 'frozen-authoring-interoperability-input'
    base = (root / 'examples/skill_packages_interop/agentic-wallet').resolve()
    pages = set()
    for relative, expected in data['sha256'].items():
        path = (base / relative).resolve()
        assert path.is_relative_to(base) and path.is_file(), relative
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, path
        if path.suffix == '.md':
            pages.add(path)
    assert set(data['sha256']) == {
        'SKILL.md', 'agents/openai.yaml', 'assets/agentic-wallet.png', 'references/api-notes.md',
    }
    return pages


def check_page_version(page, text, version):
    heading = next((line for line in text.splitlines() if line.startswith('# ')), '')
    if not page.name.startswith('MIGRATION_'):
        expected = version
        if page.parts[-4:] == ('skills', 'agentic-systems', 'references', 'ada-validation.md'):
            # This bundled campaign record describes the published wheel it tested.
            expected = '2.1.11'
        if page.with_suffix('.ipynb').is_file():
            notebook = json.loads(page.with_suffix('.ipynb').read_text(encoding='utf-8'))
            expected = notebook['metadata']['agentic_systems'].get('recorded_sdk_version', version)
        assert all(v == expected for v in re.findall(VERSION, heading)), (page, heading, expected)
    claims = re.findall(r'The current SDK(?: release)? is (' + VERSION + ')', text)
    assert all(v == version for v in claims), (page, claims, version)


def current_pages(root):
    """Keep the audit as a baseline. Include new guides without editing the inventory."""
    with (root / "docs/inventory/markdown.csv").open(encoding="utf-8", newline="") as stream:
        status = {root / row["path"]: row["status"] for row in csv.DictReader(stream)}
    frozen = frozen_fixture_pages(root)
    pages = {path for path, label in status.items() if label == "current" and path.resolve() not in frozen}
    for folder in ("docs", "examples", "tutorials", "skills", "integrations", "quality", "tests"):
        for path in (root / folder).rglob("*.md"):
            if {"history", "dist", "build", ".venv", ".ipynb_checkpoints"} & set(path.relative_to(root).parts):
                continue
            # Only the active release's records are checked against today's version.
            if re.fullmatch(r'(?:RELEASE_NOTES|VALIDATION)_\d+\.md', path.name):
                continue
            if path not in status and path.resolve() not in frozen:
                pages.add(path)
    return pages


def check_links(root, page, text):
    repository = "https://github.com/JacoboGGLeon/agentic_systems/"
    raw = "https://raw.githubusercontent.com/JacoboGGLeon/agentic_systems/main/"
    for target in re.findall(r'\]\(([^)]+)\)', text):
        location, _, anchor = unquote(target).partition("#")
        for prefix in (repository + "blob/main/", repository + "tree/main/", raw):
            if location.startswith(prefix):
                path = root / location.removeprefix(prefix)
                break
        else:
            if "://" in location or location.startswith("mailto:"):
                continue
            path = page.parent / location if location else page
        assert path.exists(), (page, target)
        if anchor and path.suffix == ".md":
            headings = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
            slugs = {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in headings}
            assert anchor in slugs, (page, target)


def check_notebook_sdk_assertions(path, source, version):
    """Inspect executable SDK version assertions without rewriting recorded outputs."""
    def sdk_version(node):
        if isinstance(node, ast.Attribute):
            return node.attr == '__version__'
        return (isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
                and (node.func.id if isinstance(node.func, ast.Name) else node.func.attr) == 'version'
                and len(node.args) == 1 and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == 'agentic-systems')

    tree = compile(source, str(path), 'exec', ast.PyCF_ONLY_AST | ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
            values = [node.test.left, *node.test.comparators]
            for left, operator, right in zip(values, node.test.ops, values[1:]):
                if isinstance(operator, ast.Eq):
                    for expression, literal in ((left, right), (right, left)):
                        if sdk_version(expression) and isinstance(literal, ast.Constant):
                            assert literal.value == version, (path, literal.value, version)


def check(root=ROOT):
    version = project_version(root)
    for folder in ('', 'examples/agentic_systems_studio', 'integrations/ada', 'examples/order_fulfillment'):
        project = root / folder / 'pyproject.toml'
        assert tomllib.loads(project.read_text(encoding='utf-8'))['project']['version'] == version, project
    manifests = [root / 'pyproject.toml']
    for directory in ('examples', 'integrations', 'tutorials'):
        manifests.extend(path for pattern in ('pyproject.toml', 'requirements*.txt')
                         for path in (root / directory).rglob(pattern)
                         if not {'history', 'build', 'dist'} & set(path.relative_to(root).parts))
    for manifest in manifests:
        pins = SDK_PIN.findall(manifest.read_text(encoding='utf-8'))
        assert all(pin == version for pin in pins), (manifest, pins, version)
    catalog = json.loads((root / 'examples/catalog.json').read_text(encoding='utf-8'))
    assert catalog['current_api_version'] == version
    pages = [root / p for p in ('README.md', 'INSTALL.md', 'docs/README.md',
             'docs/API.md', 'docs/API_214.md', 'docs/API_214_SURFACE.md',
             'docs/CLI.md', 'docs/ACTOR_CONTRACTS.md', 'docs/EXAMPLES_GUIDE.md',
             'docs/ONBOARDING_FIRST_RUN.md', 'examples/README.md', 'tutorials/README.md',
             'docs/CONCEPTS.md', 'docs/GRAPHS.md', 'docs/EXECUTION.md',
             'docs/RESULTS.md', 'docs/EVALUATION.md', 'docs/CONTEXT_MEMORY.md',
             'docs/INTEGRATIONS.md', 'docs/MIGRATION_217_TO_218.md',
             'docs/STATUS_214.md', 'docs/RUNRESULT_CONTRACT.md',
             'docs/MIGRATION_218_TO_219.md', 'docs/NARRATIVE_CONTRACT.md', 'ROADMAP.md')]
    for entry in catalog['entries']:
        assert entry['api_version'] == version, entry['id']
        assert entry['target_sdk_version'] == version, entry['id']
        path = entry.get('entrypoint')
        if path and (root / path).is_file():
            pages.append((root / path).parent / 'README.md')
    current = current_pages(root) | release_pages(root, version)
    pages = sorted(set(pages) | current)
    for page in pages:
        assert page.is_file(), page
        text = page.read_text(encoding='utf-8')
        if page in current:
            pins = SDK_PIN.findall(text)
            assert all(pin == version for pin in pins), (page, pins, version)
        check_page_version(page, text, version)
        assert 'Generate a complete offline project' not in text, page
        check_links(root, page, text)
    notebooks = sorted((root / 'tutorials').rglob('*.ipynb')) + sorted(
        p for p in (root / 'examples').rglob('*.ipynb') if 'history' not in p.parts)
    guide = (root / "docs/NOTEBOOKS.md").read_text(encoding="utf-8")
    for path in notebooks:
        relative = path.relative_to(root).as_posix()
        assert guide.count(f"[Run](../{relative})") == 1, path
        assert guide.count(f"[Read](../{relative.removesuffix('.ipynb')}.md)") == 1, path
        notebook = json.loads(path.read_text(encoding='utf-8'))
        metadata = notebook['metadata']['agentic_systems']
        assert metadata['target_sdk_version'] == version, path
        for cell in notebook['cells']:
            if cell['cell_type'] != 'code':
                continue
            source = ''.join(cell['source'])
            compile(source, str(path), 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            check_notebook_sdk_assertions(path, source, version)
    frozen = frozen_fixture_pages(root)
    for page in frozen:
        check_links(root, page, page.read_text(encoding='utf-8'))
    return {'pages_checked': len(pages), 'current_pages': len(current), 'notebooks_checked': len(notebooks),
            'historical_fixture_pages_hash_verified': len(frozen),
            'inference_executed': False}


if __name__ == '__main__':
    print(json.dumps(check()))
