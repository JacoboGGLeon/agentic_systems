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
