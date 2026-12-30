"""Check the published teaching wheel and its installed package before lessons run."""
import argparse
from hashlib import sha256
from importlib.metadata import distribution
from importlib.util import find_spec
from pathlib import Path
from zipfile import ZipFile

WHEEL_SHA256 = "e5182f4338e949ab84b311dd628b3ed383d552a333158ec4303036edd91b1c10"


def verify(wheel):
    if sha256(wheel.read_bytes()).hexdigest() != WHEEL_SHA256:
        raise ValueError("Unexpected teaching wheel digest")
    installed = distribution("agentic-systems")
    package = Path(installed.locate_file("agentic_systems")).resolve()
    spec = find_spec("agentic_systems")
    if (installed.version != "2.2.0" or not spec or not spec.origin
            or Path(spec.origin).resolve() != package / "__init__.py"):
        raise ValueError("Unexpected teaching SDK version or import path")
    with ZipFile(wheel) as archive:
        names = {name for name in archive.namelist()
                 if name.startswith("agentic_systems/") and not name.endswith("/")}
        for name in sorted(names):
            path = package.parent / name
            if path.is_symlink() or not path.is_file() or path.read_bytes() != archive.read(name):
                raise ValueError(f"Teaching SDK file differs from published wheel: {name}")
    actual = {p.relative_to(package.parent).as_posix() for p in package.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts}
    if actual != names:
        raise ValueError("Teaching SDK inventory differs from published wheel")
    return len(names)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    print("Verified teaching SDK files", verify(parser.parse_args().wheel))
