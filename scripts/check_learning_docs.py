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
SDK_PIN = re.compile(r'agentic-systems(?:\[[^\]]*\])?\s*==\s*([0-9.]+(?:dev[0-9]+)?)')


def project_version(root):
    module = ast.parse((root / "src/agentic_systems/__init__.py").read_text())
    return next(ast.literal_eval(node.value) for node in module.body
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets))


VERSION = r'\d+\.\d+\.\d+(?:\.dev\d+)?'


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


def learning_profile(root):
    """Only reviewed baseline files may target the previous teaching release."""
    manifest = (root / "quality/learning-220.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(manifest).hexdigest() != "1e97f201a6c730dcfdb2b887f1afa191cc23c91f4d68c42837d7fa892f016843":
        raise ValueError("Learning manifest changed")
    profile = json.loads(manifest)
    if (profile["reference"] != "84c8ad9211e12d13234f8476ac7b0ee2592927a4"
            or profile["target"] != "2.2.0" or len(profile["files"]) != 808):
        raise ValueError("Unexpected learning baseline")
    frozen = set()
    for name, digest in profile["files"].items():
        path = root / name
        if (not path.resolve().is_relative_to(root.resolve()) or path.is_symlink()
                or not path.is_file()):
            raise ValueError(f"Missing or unsafe learning file: {name}")
        data = path.read_bytes()
        if name == "README.md" and (root / "src/agentic_systems/__init__.py").is_file():
            marker = b"\n## Optional native MCP"
            original, separator, appendix = data.partition(marker)
            if not separator or hashlib.sha256(appendix).hexdigest() != (
                    "f63383c22e4231de065f71ade5ec9485fc35a286e671f9c0412fac107298e3a1"):
                raise ValueError("Missing or changed MCP appendix")
            data = original
        # ADA alone uses Git's automatic line endings on Windows.
        if hashlib.sha256(data).hexdigest() != digest and not (
            name.startswith("integrations/ada/") and b"\0" not in data
            and hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() == digest
        ):
            raise ValueError(f"Learning baseline changed: {name}")
        frozen.add(path)
    return profile["target"], frozen


def check(root=ROOT):
    sdk = project_version(root)
    learning, frozen = learning_profile(root)

    def target(path):
        return learning if path in frozen else sdk

    for folder in ('', 'examples/agentic_systems_studio', 'integrations/ada', 'examples/order_fulfillment'):
        project = root / folder / 'pyproject.toml'
        assert tomllib.loads(project.read_text(encoding='utf-8'))['project']['version'] == target(project), project
    manifests = [root / 'pyproject.toml']
    for directory in ('examples', 'integrations', 'tutorials'):
        manifests.extend(path for pattern in ('pyproject.toml', 'requirements*.txt')
                         for path in (root / directory).rglob(pattern)
                         if not {'history', 'build', 'dist'} & set(path.relative_to(root).parts))
    for manifest in manifests:
        version = target(manifest)
        pins = SDK_PIN.findall(manifest.read_text(encoding='utf-8'))
        assert all(pin == version for pin in pins), (manifest, pins, version)
    version = target(root / 'examples/catalog.json')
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
    current = current_pages(root) | release_pages(root, sdk)
    pages = sorted(set(pages) | current)
    for page in pages:
        version = target(page)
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
        version = target(path)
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
    return {'sdk': sdk, 'learning': learning, 'frozen': len(frozen),
            'pages_checked': len(pages), 'current_pages': len(current), 'notebooks_checked': len(notebooks),
            'inference_executed': False}


if __name__ == '__main__':
    print(json.dumps(check()))
