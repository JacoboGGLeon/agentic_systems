"""Audit source origins inside a read-only, network-disabled Linux container.

This hook supplements the kernel boundary and does not replace it.
"""

import hashlib
import importlib.abc
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import socket
import sys


class VerifiedSourceLoader(importlib.machinery.SourceFileLoader):
    def __init__(self, name, root, relative, digest):
        self.root, self.relative, self.digest = root, relative, digest
        super().__init__(name, str(root / relative))

    def get_code(self, fullname):
        source = checked_source(self.root, self.relative, self.digest)
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != self.digest:
            raise PermissionError("source bytes changed")
        return compile(data, str(source), "exec", dont_inherit=True, optimize=0)


def checked_source(root, relative, digest):
    parts = relative.split("/")
    if any(p in ("", ".", "..") for p in parts) or ":" in relative or "\\" in relative:
        raise PermissionError("source member denied")
    path = root.joinpath(*parts)
    if any(p.is_symlink() for p in [path, *path.parents]) or not path.is_file():
        raise PermissionError("source origin denied")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise PermissionError("source hash denied")
    return path


class BoundSDK(importlib.abc.MetaPathFinder):
    def __init__(self, root, sources, generation=False):
        self.root, self.sources, self.generation = root, sources, generation
        self.import_attempts = 0
        self.violations = []

    def find_spec(self, fullname, path=None, target=None):
        if fullname != "agentic_systems" and not fullname.startswith(
            "agentic_systems."
        ):
            return None
        if self.generation:
            self.import_attempts += 1
            raise PermissionError("SDK import denied during generation")
        stem = fullname.replace(".", "/")
        selected = [
            name
            for name in (stem + ".py", stem + "/__init__.py")
            if name in self.sources
        ]
        if len(selected) != 1:
            raise PermissionError("unbound SDK module denied")
        name = selected[0]
        source = checked_source(self.root, name, self.sources[name])
        loader = VerifiedSourceLoader(fullname, self.root, name, self.sources[name])
        return importlib.util.spec_from_file_location(
            fullname,
            source,
            loader=loader,
            submodule_search_locations=[str(source.parent)]
            if name.endswith("/__init__.py")
            else None,
        )


def install(binding_path, *, capture_denial=None):
    if sys.platform != "linux" or os.getuid() == 0:
        raise PermissionError("isolated nonroot Linux required")
    if any(
        name == "agentic_systems" or name.startswith("agentic_systems.")
        for name in sys.modules
    ):
        raise PermissionError("SDK already loaded")
    binding = json.loads(Path(binding_path).read_text())
    root = Path(binding["sdk_root"])
    if not root.is_absolute() or root.is_symlink() or len(binding["sources"]) != 105:
        raise PermissionError("source binding denied")
    for name, digest in binding["sources"].items():
        checked_source(root, name, digest)
    finder = BoundSDK(root, binding["sources"], binding.get("generation", False))
    sys.meta_path.insert(0, finder)
    private = {
        ".aws",
        ".ssh",
        ".azure",
        ".git",
        ".env",
        ".netrc",
        ".pypirc",
        "credentials",
        "credentials.json",
        "token.json",
        "auth.json",
    }

    def deny(reason):
        if len(finder.violations) < 100:
            finder.violations.append(reason)
        try:
            if capture_denial is not None and len(finder.violations) == 1:
                audit_frame = sys._getframe(1)
                finder.denial_event = audit_frame.f_locals["event"]
                finder.denial_frames = capture_denial(audit_frame)
        finally:
            raise PermissionError(reason)

    def sdk_target(value):
        if not isinstance(value, (str, bytes)):
            return False
        candidate = Path(os.fsdecode(value)).resolve()
        return (
            candidate == root
            or candidate.is_relative_to(root)
            or root.is_relative_to(candidate)
        )

    def audit(event, args):
        if event == "exec":
            filename = args[0].co_filename
            if "agentic_systems" in Path(filename).parts:
                if binding.get("generation", False):
                    deny("SDK exec denied during generation")
                candidate = Path(filename).resolve()
                if not candidate.is_relative_to(root):
                    deny("SDK exec fallback denied")
                relative = candidate.relative_to(root).as_posix()
                if relative not in binding["sources"]:
                    deny("SDK exec alias denied")
                checked_source(root, relative, binding["sources"][relative])
        if event in {
            "os.remove",
            "os.rename",
            "os.rmdir",
            "os.mkdir",
            "os.symlink",
            "os.link",
        }:
            if any(sdk_target(value) for value in args[:2]):
                deny("SDK mutation denied")
        if event in {
            "subprocess.Popen",
            "os.system",
            "os.fork",
            "os.posix_spawn",
            "os.exec",
            "ctypes.dlopen",
        }:
            deny("process or native-loader denied")
        if event in {
            "socket.connect",
            "socket.connect_ex",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyaddr",
            "socket.sendto",
            "socket.bind",
        }:
            deny("network/DNS denied")
        if event == "socket.__new__" and args[1] != socket.AF_UNIX:
            deny("network socket denied")
        if event == "open" and isinstance(args[0], (str, bytes)):
            if any(
                p.lower() in private or p.lower().startswith(".env")
                for p in Path(os.fsdecode(args[0])).parts
            ):
                deny("private configuration denied")
            mode, flags = args[1:3]
            if sdk_target(args[0]) and (
                (isinstance(mode, str) and any(c in mode for c in "wax+"))
                or flags
                & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            ):
                deny("SDK write denied")

    sys.addaudithook(audit)
    return finder


def bootstrap(binding_path):
    try:
        return install(binding_path)
    except BaseException:
        os._exit(86)
