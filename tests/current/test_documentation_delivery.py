"""Published descriptions and notebook views remain usable outside GitHub previews."""
import json
import ast
import hashlib
from pathlib import Path
import re
import nbformat
import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_package_readme_uses_absolute_links():
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    for target in re.findall(r'\]\(([^)]+)\)', readme):
        assert target.startswith(('https://', 'http://', '#', 'mailto:')), target


def test_cli_quick_reference(tmp_path, monkeypatch, capsys):
    import agentic_systems as sdk
    from agentic_systems.cli import main

    text = (ROOT / "docs/CLI.md").read_text(encoding="utf-8")
    block = re.search(r"```bash\n(.*?)\n```", text, re.S).group(1)
    commands = block.splitlines()
    assert commands == [
        "agentic-systems version", "agentic-systems api", "agentic-systems doctor",
        "agentic-systems skill info", "agentic-systems skill install",
        "agentic-systems skill export skill.zip",
    ]
    monkeypatch.chdir(tmp_path)
    for line in commands:
        _, *args = line.split()
        assert main(args) == 0
        output = capsys.readouterr()
        assert not output.err
        if args == ["api"]:
            assert json.loads(output.out)["public_api"] == sdk.__all__
        if args == ["doctor"]:
            diagnostic = json.loads(output.out)
            assert diagnostic["version"] == sdk.__version__
            assert {"dependencies", "requirements_source", "sdk_path"} <= diagnostic.keys()
    assert (tmp_path / ".agents/skills/agentic-systems/SKILL.md").is_file()
    assert (tmp_path / "skill.zip").is_file()


@pytest.mark.parametrize("guide,blocks", [
    ("docs/EVALUATION.md", 4),
    ("skills/agentic-systems/references/execution-results.md", 2),
])
def test_tool_and_skill_evaluation_examples(guide, blocks):
    source = (ROOT / guide).read_text(encoding="utf-8")
    examples = re.findall(r"```python\n(.*?)\n```", source, re.S)
    assert len(examples) == blocks
    namespace = {}
    for example in examples:
        exec(compile(example, guide, "exec"), namespace)


def test_viewer_reads_original_version():
    directory = ROOT / "examples/time_series_discovery_219"
    notebook = json.loads((directory / "Recorded_Outputs.ipynb").read_text(encoding="utf-8"))
    recorded = notebook["metadata"]["agentic_systems"]["recorded_sdk_version"]
    for profile in ("native", "openai_agents"):
        bundle = json.loads((directory / f"outputs/{profile}.json").read_text(encoding="utf-8"))
        manifest = bundle["manifest"]
        assert manifest["versions"]["agentic-systems"] == manifest["sdk_target"] == recorded == "2.1.8"
        assert bundle["results"]


def test_notebook_markdown_is_portable_without_removing_hard_breaks():
    from scripts.render_notebook_docs import canonical_markdown

    windows = '    saved output\r\n    \r\n\t\r\nparagraph hard break  \r\nnext\r\n'
    linux = '    saved output\n\n\nparagraph hard break  \nnext\n'
    assert canonical_markdown(windows) == canonical_markdown(linux) == linux


@pytest.mark.parametrize('existing', ['absent', 'valid', 'corrupted'])
def test_standalone_snapshot_keeps_exact_bytes_on_windows(tmp_path, monkeypatch, existing):
    notebook = nbformat.read(ROOT / 'examples/time_series_discovery_219/ADA_Time_Series_Discovery_219_Core.ipynb', as_version=4)
    cell = next(cell.source for cell in notebook.cells if cell.cell_type == 'code' and 'SNAPSHOT_TEXT =' in cell.source)
    module = ast.parse(cell)
    end = next(index for index, statement in enumerate(module.body)
               if isinstance(statement, ast.Assign) and any(isinstance(target, ast.Name) and target.id == 'snapshot' for target in statement.targets))
    prefix = ast.Module(body=module.body[:end], type_ignores=[])
    expected = (ROOT / 'examples/time_series_discovery_219/data/series.json').read_bytes()
    path = tmp_path / 'data/series.json'
    if existing != 'absent':
        path.parent.mkdir()
        path.write_bytes(expected if existing == 'valid' else expected.replace(b'\n', b'\r\n'))
    before = path.read_bytes() if path.exists() else None
    original = Path.write_text

    def windows_text_write(path, data, *args, **kwargs):
        if kwargs.get('newline') is None:
            kwargs['newline'] = '\r\n'
        return original(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, 'write_text', windows_text_write)
    namespace = {'ROOT': tmp_path, 'hashlib': hashlib}
    if existing == 'corrupted':
        with pytest.raises(AssertionError, match='Snapshot changed'):
            exec(compile(prefix, '<standalone snapshot>', 'exec'), namespace)
        assert path.read_bytes() == before
    else:
        exec(compile(prefix, '<standalone snapshot>', 'exec'), namespace)
        assert path.read_bytes() == expected


def test_current_notebooks_have_english_reading_views():
    paths = [*(ROOT / 'tutorials').rglob('*.ipynb'), *(p for p in (ROOT / 'examples').rglob('*.ipynb') if 'history' not in p.parts)]
    for path in paths:
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
        assert path.with_suffix('.md').is_file(), path
        prose = '\n'.join(c.source for c in notebook.cells)
        prose += '\n' + '\n'.join(o.get('text', '') for c in notebook.cells for o in c.get('outputs', []) if o.get('output_type') == 'stream')
        assert not re.search(r'\b(ejecución|resultados|comisión|contratos|recompensa|aprendizaje|proveedores|capacidad|episodios|linaje)\b', prose, re.I), path
        assert json.loads(path.read_text(encoding='utf-8'))['nbformat'] == 4
