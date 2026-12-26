"""Check current learning navigation and target-version metadata, preserving history."""
import ast
import csv
import json
import hashlib
from pathlib import Path
import re
from urllib.parse import unquote

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
SDK_PIN = re.compile(r'agentic-systems(?:\[[^\]]*\])?\s*==\s*([0-9.]+(?:dev[0-9]+)?)')


def project_version(root):
    module = ast.parse((root / "src/agentic_systems/__init__.py").read_text())
    return next(ast.literal_eval(node.value) for node in module.body
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets))


VERSION = r'\d+\.\d+\.\d+(?:\.dev\d+)?'


def learning_profiles(root):
    """Explicit historical artifacts, not a regex waiver or compatibility claim."""
    path = root / 'quality/learning-profiles.json'
    if not path.is_file():
        return {}
    profile = json.loads(path.read_text(encoding='utf-8'))
    assert profile['format_version'] == 1, 'Unsupported learning profile'
    assert profile['sdk_version'] == project_version(root), 'Stale learning profile SDK'
    assert profile['baseline_commit'] == '84c8ad9211e12d13234f8476ac7b0ee2592927a4'
    assert profile['compatibility_claim'] is False
    for relative, record in profile['historical'].items():
        member = Path(relative)
        assert not member.is_absolute() and '..' not in member.parts and '\\' not in relative
        data = (root / member).read_bytes().replace(b'\r\n', b'\n')
        if 'prefix_bytes' in record:
            assert relative in {'README.md', 'README.pypi.txt'}, 'Only approved READMEs have an additive appendix'
            appendix = data[record['prefix_bytes']:].decode('utf-8')
            assert '## Optional native MCP · local 2.4 candidate' in appendix
            assert profile['sdk_version'] in appendix
            assert set(re.findall(VERSION, appendix)) <= {record['version'], profile['sdk_version']}
            data = data[:record['prefix_bytes']]
        assert hashlib.sha256(data).hexdigest() == record['sha256'], ('Historical artifact changed', relative)
        assert record['version'] == '2.2.0', ('Unsupported historical profile', relative)
    return profile['historical']


def release_pages(root, version):
    suffix = version.replace('.', '')
    return {root / 'docs' / f'{prefix}_{suffix}.md' for prefix in ('RELEASE_NOTES', 'VALIDATION')}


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
    pages = {path for path, label in status.items() if label == "current"}
    for folder in ("docs", "examples", "tutorials", "skills", "integrations", "quality", "tests"):
        for path in (root / folder).rglob("*.md"):
            if {"history", "dist", "build", ".venv", ".ipynb_checkpoints"} & set(path.relative_to(root).parts):
                continue
            # Only the active release's records are checked against today's version.
            if re.fullmatch(r'(?:RELEASE_NOTES|VALIDATION)_\d+\.md', path.name):
                continue
            if path not in status:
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


def check(root=ROOT):
    version = project_version(root)
    historical = learning_profiles(root)
    def target(path):
        return historical.get(path.relative_to(root).as_posix(), {}).get('version', version)
    for folder in ('', 'examples/agentic_systems_studio', 'integrations/ada', 'examples/order_fulfillment'):
        project = root / folder / 'pyproject.toml'
        assert tomllib.loads(project.read_text(encoding='utf-8'))['project']['version'] == target(project), project
    manifests = [root / 'pyproject.toml']
    for directory in ('examples', 'integrations', 'tutorials'):
        manifests.extend(path for pattern in ('pyproject.toml', 'requirements*.txt')
                         for path in (root / directory).rglob(pattern)
                         if not {'history', 'build', 'dist'} & set(path.relative_to(root).parts))
    for manifest in manifests:
        pins = SDK_PIN.findall(manifest.read_text(encoding='utf-8'))
        assert all(pin == target(manifest) for pin in pins), (manifest, pins, target(manifest))
    catalog_path = root / 'examples/catalog.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    catalog_version = target(catalog_path)
    assert catalog['current_api_version'] == catalog_version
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
        assert entry['api_version'] == catalog_version, entry['id']
        assert entry['target_sdk_version'] == catalog_version, entry['id']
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
            assert all(pin == target(page) for pin in pins), (page, pins, target(page))
        check_page_version(page, text, target(page))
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
        assert metadata['target_sdk_version'] == target(path), path
        for cell in notebook['cells']:
            if cell['cell_type'] != 'code':
                continue
            source = ''.join(cell['source'])
            compile(source, str(path), 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            pins = re.findall(r"__version__\s*==\s*['\"]([^'\"]+)['\"]", source)
            assert all(pin == target(path) for pin in pins), (path, pins, target(path))
    return {'pages_checked': len(pages), 'current_pages': len(current), 'notebooks_checked': len(notebooks),
            'inference_executed': False, 'historical_artifacts_verified': len(historical),
            'historical_compatibility_claim': False}


if __name__ == '__main__':
    print(json.dumps(check()))
