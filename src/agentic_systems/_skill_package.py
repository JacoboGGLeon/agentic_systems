"""Bounded, declarative Agent Skills. Package content is never executed."""
from __future__ import annotations

import hashlib
import io
from itertools import islice
import json
import os
from pathlib import Path
import re
import stat
import unicodedata
import zipfile

_FILE_LIMIT = 1024 * 1024
_TOTAL_LIMIT = 16 * _FILE_LIMIT
_ARCHIVE_LIMIT = 32 * _FILE_LIMIT
_COUNT_LIMIT = 1000
_HEADER_LIMIT = 16384
_MANIFEST = "agentic-manifest.json"
_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def _relative(value):
    if (not isinstance(value, str) or not value or "\\" in value
            or len(value) > 1024 or value.count("/") >= 32):
        raise ValueError("Expected a portable relative path")
    parts = value.split("/")
    for part in parts:
        if (not part or part in {".", ".."} or part[-1:] in {".", " "}
                or any(ord(c) < 32 or c in ':<>"|?*' for c in part)
                or re.fullmatch(r"(?i:con|conin\$|conout\$|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])",
                                part.split(".")[0].rstrip(" "))):
            raise ValueError(f"Unsafe package path: {value!r}")
    return value


def _key(value):
    return unicodedata.normalize("NFC", value).casefold()


def _local_path(value):
    path = Path(os.path.abspath(Path(value).expanduser()))
    for item in (*reversed(path.parents), path):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"Links/reparse points are not supported: {item}")
    return path


def _frontmatter(stream):
    """Stop at the closing delimiter: discovery never reads the body."""
    if stream.readline(5) not in (b"---\n", b"---\r\n"):
        raise ValueError("SKILL.md requires YAML frontmatter")
    data = bytearray()
    while True:
        line = stream.readline(_HEADER_LIMIT + 1)
        if line in (b"---\n", b"---\r\n", b"---"):
            break
        data.extend(line)
        if not line or len(data) > _HEADER_LIMIT:
            raise ValueError("Missing or oversized frontmatter")
    import yaml

    class StrictLoader(yaml.SafeLoader):
        def compose_node(self, parent, index):
            if self.check_event(yaml.AliasEvent):
                raise ValueError("YAML aliases are not supported")
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            result = {}
            for key_node, value_node in node.value:
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, str) or key in result:
                    raise ValueError("YAML keys must be unique strings")
                result[key] = self.construct_object(value_node, deep=deep)
            return result

    try:
        data = yaml.load(data.decode("utf-8"), Loader=StrictLoader)
    except (yaml.YAMLError, UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid safe YAML frontmatter") from exc
    if not isinstance(data, dict) or set(data) - _FIELDS:
        raise ValueError("Unsupported frontmatter fields")
    for key, limit in (("name", 64), ("description", 1024), ("compatibility", 500)):
        if key not in data and key == "compatibility":
            continue
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"Invalid {key}")
    name = data["name"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError("Invalid skill name")
    for key in ("license", "allowed-tools"):
        if key in data and not isinstance(data[key], str):
            raise ValueError(f"{key} must be a string")
    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict) or any(not isinstance(k, str) or not isinstance(v, str)
                                             for k, v in metadata.items()):
        raise ValueError("metadata must map strings to strings")
    return data


class SkillPackage:
    """A declarative directory/ZIP handle; binding explicitly reads instructions.

    Supplying ``tools`` to bind authorizes exactly those existing toolkit Tools.
    No package field grants authority. Use stable caller-owned source paths.
    """

    def __init__(self, path):
        self._path = _local_path(path)
        self._zip = self._path.is_file()
        entries = self._inventory()
        if "SKILL.md" not in entries:
            raise ValueError("Package requires SKILL.md")
        with self._open("SKILL.md") as stream:
            self._metadata = _frontmatter(stream)
        if self._metadata["name"] != self._root_name:
            raise ValueError("Skill name must match its directory")

    @property
    def metadata(self):
        """A detached metadata copy, containing no instructions or resources."""
        return json.loads(json.dumps(self._metadata))

    @classmethod
    def discover(cls, root):
        """Discover immediate child directories containing SKILL.md, fail closed."""
        root = _local_path(root)
        if not root.is_dir():
            raise ValueError("Discovery requires a directory")
        children = list(islice(root.iterdir(), _COUNT_LIMIT + 1))
        if len(children) > _COUNT_LIMIT:
            raise ValueError("Too many discovery entries")
        packages = []
        for child in sorted(children):
            child = _local_path(child)
            if child.is_dir() and (child / "SKILL.md").exists():
                packages.append(cls(child))
        return tuple(packages)

    def _inventory(self):
        _local_path(self._path)
        entries = {}
        seen = set()
        spellings = {}
        total = 0

        def add(name, size, directory=False):
            nonlocal total
            _relative(name)
            relative_parts = name.split("/")[1:] if self._zip else name.split("/")
            if (relative_parts and _key(relative_parts[0]) == _key(_MANIFEST)
                    and (directory or len(relative_parts) > 1)):
                raise ValueError("Manifest path is reserved for a file, not a directory")
            identity = _key(name)
            if identity in seen:
                raise ValueError("Duplicate/colliding package path")
            seen.add(identity)
            spellings[identity] = name
            if len(seen) > _COUNT_LIMIT or size > _FILE_LIMIT:
                raise ValueError("Package member limit exceeded")
            total += size
            if total > _TOTAL_LIMIT:
                raise ValueError("Package total size limit exceeded")
            if not directory:
                entries[name] = size

        if self._zip:
            if self._path.stat().st_size > _ARCHIVE_LIMIT:
                raise ValueError("Archive size limit exceeded")
            with zipfile.ZipFile(self._path) as archive:
                infos = archive.infolist()
                if len(infos) > _COUNT_LIMIT:
                    raise ValueError("Too many ZIP members")
                roots = set()
                for info in infos:
                    name = info.filename
                    directory = info.is_dir()
                    clean = name[:-1] if directory else name
                    _relative(clean)
                    mode = info.external_attr >> 16
                    kind = stat.S_IFMT(mode)
                    if (info.flag_bits & 1 or kind not in (0, stat.S_IFREG, stat.S_IFDIR)
                            or info.external_attr & 0x400 or info.orig_filename != info.filename):
                        raise ValueError("Unsafe ZIP member")
                    parts = clean.split("/", 1)
                    roots.add(parts[0])
                    if len(parts) == 1:
                        if not directory:
                            raise ValueError("ZIP requires one named root directory")
                        add(clean, 0, True)
                    else:
                        add(clean, info.file_size, directory)
                if len(roots) != 1:
                    raise ValueError("ZIP requires one named root directory")
                self._root_name = roots.pop()
                prefix = self._root_name + "/"
                entries = {name[len(prefix):]: size for name, size in entries.items()}
        else:
            if not self._path.is_dir():
                raise ValueError("Package requires a directory or ZIP")
            self._root_name = self._path.name
            pending = [self._path]
            while pending:
                folder = pending.pop()
                with os.scandir(folder) as children:
                    for child in children:
                        path = _local_path(child.path)
                        info = path.stat()
                        name = path.relative_to(self._path).as_posix()
                        directory = stat.S_ISDIR(info.st_mode)
                        if not directory and not stat.S_ISREG(info.st_mode):
                            raise ValueError("Special files are not supported")
                        add(name, 0 if directory else info.st_size, directory)
                        if directory:
                            pending.append(path)
        # File/implicit-directory conflicts and case collisions must fail on every OS.
        identities = {_key(name): name for name in entries}
        if identities.get(_key(_MANIFEST), _MANIFEST) != _MANIFEST:
            raise ValueError("Manifest path must use its exact reserved spelling")
        directory_names = {}
        for name in entries:
            parts = name.split("/")
            for i in range(1, len(parts)):
                parent = "/".join(parts[:i])
                key = _key(parent)
                if (key in identities or directory_names.get(key, parent) != parent
                        or spellings.get(_key(self._root_name + '/' + parent) if self._zip else key,
                                         self._root_name + '/' + parent if self._zip else parent)
                        != (self._root_name + '/' + parent if self._zip else parent)):
                    raise ValueError("File/directory collision")
                directory_names[key] = parent
        return entries

    def _open(self, name):
        if self._zip:
            # The wrapper closes both the member and its containing archive.
            return _ZipStream(self._path, self._root_name + "/" + name)
        return _local_path(self._path / name).open("rb")

    def _read(self, name, entries=None):
        _relative(name)
        entries = self._inventory() if entries is None else entries
        if name not in entries:
            raise ValueError(f"Missing package file: {name}")
        with self._open(name) as stream:
            data = stream.read(_FILE_LIMIT + 1)
        if len(data) > _FILE_LIMIT or len(data) != entries[name]:
            raise ValueError("Package file size changed or limit exceeded")
        return data

    def read_instructions(self):
        """Read only SKILL.md body; reject metadata changes since discovery."""
        stream = io.BytesIO(self._read("SKILL.md"))
        if _frontmatter(stream) != self._metadata:
            raise ValueError("Package metadata changed; rediscover explicitly")
        return stream.read().decode("utf-8")

    def read_reference(self, path):
        """Read one explicit UTF-8 reference; never follow Markdown links."""
        _relative(path)
        if not path.startswith("references/"):
            raise ValueError("Reference path must start with references/")
        self._inventory()
        with self._open("SKILL.md") as stream:
            if _frontmatter(stream) != self._metadata:
                raise ValueError("Package metadata changed; rediscover explicitly")
        return self._read(path).decode("utf-8")

    def bind(self, *, tools):
        """Return an existing runtime Skill using caller-authorized Tools only."""
        from ._tools import skill
        return skill(name=self._metadata["name"], description=self._metadata["description"],
                     instructions=self.read_instructions(), tools=tools,
                     metadata={"skill_package": self.metadata})

    def _snapshot(self):
        entries = self._inventory()
        # Inventory bounds the aggregate; each read must match its inventoried size.
        return {name: self._read(name, entries) for name in sorted(entries) if name != _MANIFEST}

    def verify(self):
        """Check exact inventory and SHA256; this does not establish trust."""
        self.read_instructions()
        try:
            manifest = json.loads(self._read(_MANIFEST), object_pairs_hook=_unique_json)
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid package manifest") from exc
        if (not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict)
                or any(not isinstance(entry, dict) or type(entry.get("size")) is not int
                       for entry in manifest["files"].values())):
            raise ValueError("Invalid package manifest schema")
        expected = _manifest(self._snapshot())
        if manifest != expected:
            raise ValueError("Package integrity mismatch")
        return True

    def export(self, destination):
        """Create a new deterministic standard ZIP, without extracting anything."""
        self.read_instructions()
        if _MANIFEST in self._inventory():
            self.verify()
        files = self._snapshot()
        files[_MANIFEST] = (json.dumps(_manifest(files), sort_keys=True, indent=2) + "\n").encode()
        if (len(files) > _COUNT_LIMIT or sum(map(len, files.values())) > _TOTAL_LIMIT
                or any(len(data) > _FILE_LIMIT for data in files.values())):
            raise ValueError("Export limits exceeded")
        for name in files:
            _relative(self._metadata["name"] + "/" + name)
        destination = Path(os.path.abspath(Path(destination).expanduser()))
        if destination.suffix.lower() != ".zip":
            raise ValueError("Export destination must end in .zip")
        _local_path(destination.parent)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in sorted(files.items()):
                entry = zipfile.ZipInfo(self._metadata["name"] + "/" + name)
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(entry, data)
        if buffer.tell() > _ARCHIVE_LIMIT:
            raise ValueError("Export archive size limit exceeded")
        with destination.open("xb") as output:
            output.write(buffer.getvalue())
        return destination


def _unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate manifest key")
        result[key] = value
    return result


def _manifest(files):
    return {"format": "agentic-systems-skill-package/1", "files": {
        name: {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        for name, data in sorted(files.items())}}


class _ZipStream:
    def __init__(self, path, member):
        self._archive = zipfile.ZipFile(path)
        try:
            self._stream = self._archive.open(member)
        except BaseException:
            self._archive.close()
            raise

    def __enter__(self):
        return self._stream

    def __exit__(self, *args):
        self._stream.close()
        self._archive.close()
