"""Check current learning navigation and target-version metadata, preserving history."""
import ast
import csv
import json
from pathlib import Path
import re
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
SDK_PIN = re.compile(r'agentic-systems(?:\[[^\]]*\])?\s*==\s*([0-9.]+(?:dev[0-9]+)?)')


def project_version(root):
    module = ast.parse((root / "src/agentic_systems/__init__.py").read_text())
    return next(ast.literal_eval(node.value) for node in module.body
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets))


def current_pages(root):
    """Keep the audit as a baseline. Include new guides without editing the inventory."""
    with (root / "docs/inventory/markdown.csv").open(encoding="utf-8", newline="") as stream:
        status = {root / row["path"]: row["status"] for row in csv.DictReader(stream)}
    pages = {path for path, label in status.items() if label == "current"}
    for folder in ("docs", "examples", "tutorials", "skills", "integrations", "quality", "tests"):
        for path in (root / folder).rglob("*.md"):
            if {"history", "dist", "build", ".venv", ".ipynb_checkpoints"} & set(path.relative_to(root).parts):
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
             'docs/MIGRATION_218_TO_219.md', 'docs/RELEASE_NOTES_2111.md',
             'docs/VALIDATION_2111.md', 'docs/NARRATIVE_CONTRACT.md', 'ROADMAP.md')]
    for entry in catalog['entries']:
        assert entry['target_sdk_version'] == version, entry['id']
        path = entry.get('entrypoint')
        if path and (root / path).is_file():
            pages.append((root / path).parent / 'README.md')
    current = current_pages(root)
    pages = sorted(set(pages) | current)
    for page in pages:
        assert page.is_file(), page
        text = page.read_text(encoding='utf-8')
        if page in current:
            pins = SDK_PIN.findall(text)
            assert all(pin == version for pin in pins), (page, pins, version)
        heading = next((line for line in text.splitlines() if line.startswith('# ')), '')
        if not page.name.startswith('MIGRATION_'):
            versions = re.findall(r'2\.1\.\d+(?:\.dev\d+)?', heading)
            expected = version
            if page.with_suffix(".ipynb").is_file():
                notebook = json.loads(page.with_suffix(".ipynb").read_text(encoding="utf-8"))
                expected = notebook["metadata"]["agentic_systems"].get("recorded_sdk_version", version)
            assert all(item == expected for item in versions), (page, heading, expected)
        assert not re.search(r'The current SDK(?: release)? is 2\.1\.(?!' + re.escape(version.split('.')[-1]) + r'\b)\d+', text), page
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
            pins = re.findall(r"__version__\s*==\s*['\"]([^'\"]+)['\"]", source)
            assert all(pin == version for pin in pins), (path, pins, version)
    return {'pages_checked': len(pages), 'current_pages': len(current), 'notebooks_checked': len(notebooks),
            'inference_executed': False}


if __name__ == '__main__':
    print(json.dumps(check()))
