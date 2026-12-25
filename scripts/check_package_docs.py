"""Check the public description as packaged, without uploading distributions."""
from email import message_from_bytes
from pathlib import Path
import re
import sys
import tarfile
import zipfile

from markdown_it import MarkdownIt
from readme_renderer.markdown import render


ROOT = Path(__file__).resolve().parents[1]


def check_description(dist, package):
    source = (ROOT / "README.md").read_text(encoding="utf-8")
    import hashlib

    def static_image(match):
        diagram = match[1]
        key = hashlib.sha256(diagram.encode()).hexdigest()[:16]
        file = f"docs/assets/flow-{key}.png"
        assert (ROOT / file).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), file
        title = re.search(r"accTitle: (.+)", diagram)[1]
        return f"![{title}](https://raw.githubusercontent.com/JacoboGGLeon/{package}/main/{file})"

    description, count = re.subn(r"^```mermaid\n(.*?)\n```$", static_image, source, flags=re.M | re.S)
    assert count >= 2
    assert description == (ROOT / "README.pypi.txt").read_text(encoding="utf-8")
    assert render(description).count("/docs/assets/flow-") == count
    print(f"{count} Mermaid diagrams matched to PyPI images")
    wheel, = dist.glob(f"{package}-*.whl")
    sdist, = dist.glob(f"{package}-*.tar.gz")
    with zipfile.ZipFile(wheel) as archive:
        metadata, = (p for p in archive.namelist() if p.endswith(".dist-info/METADATA"))
        wheel_bytes = archive.read(metadata)
    with tarfile.open(sdist) as archive:
        info, = (p for p in archive.getnames() if p.count("/") == 1 and p.endswith("/PKG-INFO"))
        source_bytes = archive.extractfile(info).read()
    for raw in (wheel_bytes, source_bytes):
        message = message_from_bytes(raw)
        assert message["Description-Content-Type"].startswith("text/markdown")
        body = message.get_payload(decode=True).decode("utf-8").replace("\r\n", "\n")
        assert body.rstrip() == description.rstrip(), message["Name"]
    for html in (MarkdownIt("gfm-like").render(source), render(description)):
        assert html and "<h1" in html and "<table>" in html and "<pre" in html
        assert "from zero to hero" in html.lower() and "Installation" in html
    for target in re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"', source):
        link = target[0] or target[1]
        assert link.startswith(("https://", "#")), link
    print(f"{package}: wheel, sdist, GitHub Flavored Markdown and PyPI description checked")


def check_learning_bundle():
    from tempfile import TemporaryDirectory
    from seal_release_214 import bundle

    with TemporaryDirectory() as temp:
        path = Path(temp) / "learning.zip"
        bundle(path, [(ROOT / folder, Path(folder)) for folder in ("tutorials", "examples", "docs")])
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None
            names = archive.namelist()
            assert len(names) == len(set(names))
            guide = archive.read("docs/NOTEBOOKS.md").decode("utf-8")
            for kind in ("Read", "Run"):
                links = re.findall(r"\[" + kind + r"\]\(\.\./([^)]+)\)", guide)
                assert links and len(set(links)) == len(links)
                for name in links:
                    assert archive.read(name) == (ROOT / name).read_bytes(), name
            print(f"Learning ZIP verified with {len(names)} entries and {len(links)} notebooks")


if __name__ == "__main__":
    check_description(Path(sys.argv[1]), "agentic_systems")
    check_learning_bundle()
