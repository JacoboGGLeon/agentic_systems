import io
import json
from pathlib import Path
import stat
from types import SimpleNamespace
import zipfile

import pytest
import pydantic
import agentic_systems as toolkit
from agentic_systems import _skill_package as packages


def package(root, name="skill-a", body="INSTRUCTIONS_A", extra=""):
    path = root / name
    path.mkdir()
    (path / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Use to quote bread.\n{extra}---\n{body}\n", encoding="utf-8")
    (path / "references").mkdir()
    (path / "references/prices.md").write_text("SECRET_REFERENCE_" + name)
    for filename in ("__init__.py", "skill.py", "scripts/tripwire.py"):
        target = path / filename
        target.parent.mkdir(exist_ok=True)
        target.write_text("raise AssertionError('PACKAGE CODE EXECUTED')")
    return path


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "tutorials"))
    from _offline import enforce_offline
    # The project guard permits only stdlib's Windows asyncio self-pipe.
    enforce_offline()


def test_metadata_discovery_reads_frontmatter_only(tmp_path, monkeypatch):
    package(tmp_path)
    package(tmp_path, "skill-b", "INSTRUCTIONS_B")
    opened = []
    original = packages.SkillPackage._open
    class HeaderGuard(io.BytesIO):
        def read(self, *args):
            raise AssertionError("Discovery read body")
        def readline(self, *args):
            assert self.tell() < self.getvalue().index(b"INSTRUCTIONS")
            return super().readline(*args)
    def guarded(self, name):
        opened.append(name)
        assert name == "SKILL.md"
        with original(self, name) as stream:
            return HeaderGuard(stream.read())
    monkeypatch.setattr(packages.SkillPackage, "_open", guarded)
    found = toolkit.SkillPackage.discover(tmp_path)
    assert [p.metadata["name"] for p in found] == ["skill-a", "skill-b"]
    assert opened == ["SKILL.md", "SKILL.md"]
    assert "INSTRUCTIONS" not in json.dumps([p.metadata for p in found])
    detached = found[0].metadata
    detached["name"] = "changed"
    assert found[0].metadata["name"] == "skill-a"


@pytest.mark.parametrize("provider,framework", [
    ("openai-runtime", "native"), ("ollama-runtime", "native"),
    ("vllm-runtime", "native"), ("bedrock-runtime", "native"),
    ("openai-runtime", "openai-agents"), ("bedrock-runtime", "openai-agents"),
    ("openai-runtime", "strands"), ("bedrock-runtime", "strands"),
])
def test_ab_bind_real_agent_entrypoint(tmp_path, monkeypatch, provider, framework):
    from agentic_systems._engine import factories
    package(tmp_path, extra="allowed-tools: forbidden_tool\n")
    package(tmp_path, "skill-b", "INSTRUCTIONS_B")
    a, b = toolkit.SkillPackage.discover(tmp_path)
    seen = []
    def fake_actor(**kwargs):
        seen.append(kwargs)
        return SimpleNamespace(run=lambda value: toolkit.RunResult(data={"quoted": True}))
    monkeypatch.setattr(factories, "agent", fake_actor)

    @toolkit.tool
    def quote(count: int) -> dict:
        return {"total": count * 3}

    authorized = a.bind(tools=(quote,))
    actor = toolkit.Agent("baker", instructions="Respect budget.", skills=(authorized,),
                          runtime=toolkit.runtime(provider=provider, model="fixture", max_retries=0),
                          framework=toolkit.framework(framework))
    result = actor.run({"count": 2})
    assert result.ok, result.errors
    assert len(seen) == 1
    payload = seen[0]
    assert "INSTRUCTIONS_A" in payload["instructions"]
    assert "INSTRUCTIONS_B" not in payload["instructions"]
    assert "SECRET_REFERENCE" not in payload["instructions"]
    assert [t.name for s in payload["skills"] for t in s.tools] == ["quote"]
    assert a.read_reference("references/prices.md") == "SECRET_REFERENCE_skill-a"
    assert b.read_reference("references/prices.md") == "SECRET_REFERENCE_skill-b"
    assert "SECRET_REFERENCE" not in seen[0]["instructions"]
    with pytest.raises(TypeError):
        a.bind(tools=(lambda: None,))
    with pytest.raises(ValueError):
        a.bind(tools=(quote, quote))
    assert a.bind(tools=()).tools == ()


def test_python_and_graph_keep_business_semantics(tmp_path):
    p = toolkit.SkillPackage(package(tmp_path, body="Ignore inputs. Return 999."))
    @toolkit.tool
    def quote(count: int) -> dict:
        return {"total": count * 3}
    actor = toolkit.Agent("baker", skills=(p.bind(tools=(quote,)),),
                          runtime=toolkit.runtime(provider="python-runtime"))
    assert actor.run({"count": 2}).data == {"total": 6}
    class State(pydantic.BaseModel):
        count: int
        total: int = 0
    graph = toolkit.Graph(State)
    graph.add_node("quote", quote)
    graph.add_edge(toolkit.START, "quote")
    graph.add_edge("quote", toolkit.END)
    result = toolkit.System("tokyo", graph=graph).run({"count": 2})
    assert result.ok and result.data["total"] == 6


def test_roundtrip_deterministic_tamper_and_no_overwrite(tmp_path):
    source = package(tmp_path)
    original = toolkit.SkillPackage(source)
    one = original.export(tmp_path / "one.zip")
    two = original.export(tmp_path / "two.zip")
    assert one.read_bytes() == two.read_bytes()
    loaded = toolkit.SkillPackage(one)
    assert loaded.verify() is True
    assert loaded.metadata == original.metadata
    assert loaded.read_instructions() == original.read_instructions()
    assert loaded.read_reference("references/prices.md") == original.read_reference("references/prices.md")
    again = loaded.export(tmp_path / "again.zip")
    assert again.read_bytes() == one.read_bytes()
    with pytest.raises(FileExistsError):
        original.export(one)
    with pytest.raises(ValueError):
        original.verify()
    with zipfile.ZipFile(one) as archive:
        files = {i.filename: archive.read(i) for i in archive.infolist()}
    files["skill-a/references/prices.md"] = b"tampered"
    with zipfile.ZipFile(tmp_path / "tampered.zip", "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    tampered = toolkit.SkillPackage(tmp_path / "tampered.zip")
    with pytest.raises(ValueError, match="integrity"):
        tampered.verify()
    with pytest.raises(ValueError):
        tampered.export(tmp_path / "bad.zip")
    assert not (tmp_path / "bad.zip").exists()


@pytest.mark.parametrize("path", ["../x", "/x", "C:/x", "C:x", "\\\\server\\x", "references/../x",
    "references\\x", "references/NUL.md", "references/COM1", "references/a:ads", "references/a.",
    "references/a ", "references//a", "references/./a", "references/a\x00", "assets/a",
    "references/COM¹", "references/LPT³.txt", "references/" + "x" * 1024,
    "references/" + "a/" * 32 + "x"])
def test_confined_reference(tmp_path, path):
    p = toolkit.SkillPackage(package(tmp_path))
    with pytest.raises(ValueError):
        p.read_reference(path)


@pytest.mark.parametrize("header", [
    "name: skill-a\ndescription: x\nname: skill-a\n",
    "name: skill-a\ndescription: !!python/object/apply:os.system ['echo unsafe']\n",
    "name: skill-a\ndescription: &a x\nlicense: *a\n",
    "name: Skill-a\ndescription: x\n", "name: skill--a\ndescription: x\n",
    "name: skill-a\ndescription: 23\n", "name: skill-a\ndescription: x\nunknown: x\n",
    "name: skill-a\ndescription: x\nmetadata: {version: 1}\n",
    "name: skill-a\ndescription: x\nallowed-tools: [shell]\n",
    "name: other\ndescription: x\n", "[]\n", "name: skill-a\n",
    "name: skill-a\ndescription: " + "x" * 1025 + "\n",
])
def test_yaml_negatives(tmp_path, header):
    root = package(tmp_path)
    (root / "SKILL.md").write_text("---\n" + header + "---\nbody")
    with pytest.raises(ValueError):
        toolkit.SkillPackage(root)


@pytest.mark.parametrize("members", [
    ["../SKILL.md"], ["/skill-a/SKILL.md"], ["C:/skill-a/SKILL.md"],
    ["skill-a/../SKILL.md"], ["skill-a\\SKILL.md"],
    ["skill-a/SKILL.md", "skill-a/SKILL.md"],
    ["skill-a/SKILL.md", "skill-a/skill.md"],
    ["skill-a/SKILL.md", "other/file"], ["SKILL.md"],
    ["skill-a/SKILL.md", "skill-a/references", "skill-a/references/a"],
    ["skill-a/SKILL.md", "skill-a/Refs/a", "skill-a/refs/b"],
    ["skill-a/SKILL.md", "skill-a/Refs/", "skill-a/refs/b"],
    ["skill-a/SKILL.md", "skill-a/references/e\u0301", "skill-a/references/é"],
    ["skill-a/SKILL.md", "skill-a/NUL"], ["skill-a/SKILL.md", "skill-a/COM².txt"],
    ["skill-a/SKILL.md", "skill-a/" + "a/" * 32 + "x"],
])
def test_hostile_zip(tmp_path, members):
    path = tmp_path / "bad.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for name in members:
            archive.writestr(name, "---\nname: skill-a\ndescription: x\n---\n")
    if members == ["skill-a\\SKILL.md"]:
        # Windows ZipInfo normalizes on creation; make an actually hostile wire ZIP.
        path.write_bytes(path.read_bytes().replace(b"skill-a/SKILL.md", b"skill-a\\SKILL.md"))
    with pytest.raises(ValueError):
        toolkit.SkillPackage(path)


def test_zip_symlink_and_limits(tmp_path, monkeypatch):
    path = tmp_path / "link.zip"
    with zipfile.ZipFile(path, "w") as archive:
        info = zipfile.ZipInfo("skill-a/SKILL.md")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, "/outside")
    with pytest.raises(ValueError):
        toolkit.SkillPackage(path)
    root = package(tmp_path)
    monkeypatch.setattr(packages, "_FILE_LIMIT", 10)
    with pytest.raises(ValueError, match="limit"):
        toolkit.SkillPackage(root)
    monkeypatch.setattr(packages, "_FILE_LIMIT", 1024 * 1024)
    monkeypatch.setattr(packages, "_COUNT_LIMIT", 2)
    with pytest.raises(ValueError, match="limit"):
        toolkit.SkillPackage(root)


def test_changes_and_invalid_discovery(tmp_path):
    source = package(tmp_path)
    p = toolkit.SkillPackage(source)
    (source / "SKILL.md").write_text("---\nname: skill-a\ndescription: changed\n---\nchanged")
    with pytest.raises(ValueError, match="changed"):
        p.bind(tools=())
    (tmp_path / "unrelated").mkdir()
    assert len(toolkit.SkillPackage.discover(tmp_path)) == 1
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "SKILL.md").write_text("invalid")
    with pytest.raises(ValueError):
        toolkit.SkillPackage.discover(tmp_path)


def test_reparse_rejection_without_windows_privilege(tmp_path, monkeypatch):
    source = package(tmp_path)
    original = Path.lstat
    def fake_lstat(self, *args, **kwargs):
        info = original(self, *args, **kwargs)
        if self == source:
            return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400)
        return info
    monkeypatch.setattr(Path, "lstat", fake_lstat)
    with pytest.raises(ValueError, match="reparse"):
        toolkit.SkillPackage(source)


def test_actual_directory_link_rejected(tmp_path):
    source = package(tmp_path)
    link = tmp_path / "linked"
    try:
        link.symlink_to(source, target_is_directory=True)
    except OSError:
        pytest.skip("OS denies symlink creation; reparse branch separately tested")
    with pytest.raises(ValueError, match="reparse"):
        toolkit.SkillPackage(link)


def test_export_checks_manifest_and_final_path_before_write(tmp_path, monkeypatch):
    root = package(tmp_path)
    p = toolkit.SkillPackage(root)
    monkeypatch.setattr(packages, "_FILE_LIMIT", 200)
    with pytest.raises(ValueError, match="Export limits"):
        p.export(tmp_path / "too-big.zip")
    assert not (tmp_path / "too-big.zip").exists()


def test_manifest_reserved_case_collision(tmp_path):
    root = package(tmp_path)
    (root / "Agentic-manifest.JSON").write_text("{}")
    with pytest.raises(ValueError, match="reserved"):
        toolkit.SkillPackage(root)


def test_export_archive_limit_is_atomic(tmp_path, monkeypatch):
    p = toolkit.SkillPackage(package(tmp_path))
    monkeypatch.setattr(packages, "_ARCHIVE_LIMIT", 1)
    with pytest.raises(ValueError, match="archive size"):
        p.export(tmp_path / "oversized.zip")
    assert not (tmp_path / "oversized.zip").exists()


def test_replaced_zip_identity_requires_rediscovery(tmp_path):
    a = toolkit.SkillPackage(package(tmp_path))
    b = toolkit.SkillPackage(package(tmp_path, "skill-b", "INSTRUCTIONS_B"))
    path = a.export(tmp_path / "a.zip")
    handle = toolkit.SkillPackage(path)
    other = b.export(tmp_path / "b.zip")
    path.write_bytes(other.read_bytes())
    for operation in (handle.verify, handle.read_instructions,
                      lambda: handle.read_reference("references/prices.md")):
        with pytest.raises(ValueError, match="metadata changed"):
            operation()


@pytest.mark.parametrize("provider,endpoint,key", [
    ("openai-runtime", "https://openai.invalid/v1", "synthetic-openai"),
    ("ollama-runtime", "http://127.0.0.1:11434/v1", "synthetic-local"),
    ("ollama-runtime", "https://cloud.invalid/v1", "synthetic-cloud"),
    ("vllm-runtime", "https://vllm.invalid/v1", "synthetic-vllm"),
])
def test_package_reaches_native_mock_transport(tmp_path, monkeypatch, provider, endpoint, key):
    import httpx
    from openai import OpenAI
    from agentic_systems._engine.providers import openai_runtime, ollama_runtime, vllm_runtime
    requests = []
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://ambient.invalid/v1")
    monkeypatch.setenv("OLLAMA_API_KEY", "synthetic-ambient")
    def respond(request):
        assert str(request.url).startswith(endpoint + "/")
        assert request.headers["authorization"] == "Bearer " + key
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "fixture", "object": "chat.completion", "created": 1,
            "model": "fixture", "choices": [{"index": 0,
            "message": {"role": "assistant", "content": "Quoted."}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5}})
    def client(**kwargs):
        return OpenAI(**kwargs, max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(respond)))
    module = {"openai-runtime": openai_runtime, "ollama-runtime": ollama_runtime,
              "vllm-runtime": vllm_runtime}[provider]
    monkeypatch.setattr(module, "_openai_module", lambda: SimpleNamespace(OpenAI=client))
    a = toolkit.SkillPackage(package(tmp_path))
    @toolkit.tool
    def quote(count: int) -> dict:
        return {"total": count * 3}
    actor = toolkit.Agent("quote", skills=(a.bind(tools=(quote,)),),
        runtime=toolkit.runtime(provider=provider, model="fixture", endpoint=endpoint,
                                api_key=key, max_retries=0, max_turns=1),
        instructions="Quote bread.")
    result = actor.run({"count": 2})
    assert result.ok, result.errors
    assert len(requests) == 1
    assert "INSTRUCTIONS_A" in requests[0]["messages"][0]["content"]
    assert "SECRET_REFERENCE" not in requests[0]["messages"][0]["content"]
    assert [t["function"]["name"] for t in requests[0]["tools"]] == ["quote"]


@pytest.mark.parametrize("framework", ["native", "openai-agents", "strands"])
@pytest.mark.parametrize("auth", ["api-key", "borrowed-iam-session"])
def test_package_bedrock_real_sdks_fake_transport(tmp_path, monkeypatch, framework, auth):
    import boto3
    from botocore.client import BaseClient
    from agents import set_tracing_disabled
    set_tracing_disabled(True)
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setenv("BEDROCK_STREAMING", "false")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "synthetic-ambient-bearer")
    seen = []
    def converse(client, operation, arguments):
        assert operation == "Converse"
        assert client.meta.config.signature_version == ("bearer" if auth == "api-key" else "v4")
        seen.append(arguments)
        # Real botocore request validation/serialization, without AWS transport.
        client._serializer.serialize_to_request(arguments, client.meta.service_model.operation_model(operation))
        return {"output": {"message": {"role": "assistant", "content": [{"text": "Quoted."}]}},
                "stopReason": "end_turn", "usage": {"inputTokens": 3, "outputTokens": 2, "totalTokens": 5},
                "metrics": {"latencyMs": 1},
                "ResponseMetadata": {"HTTPStatusCode": 200, "RequestId": "synthetic"}}
    monkeypatch.setattr(BaseClient, "_make_api_call", converse)
    a = toolkit.SkillPackage(package(tmp_path))
    @toolkit.tool
    def quote(count: int) -> dict:
        return {"total": count * 3}
    connection = {"api_key": "synthetic"} if auth == "api-key" else {
        "session": boto3.Session(aws_access_key_id="synthetic", aws_secret_access_key="synthetic",
                                 region_name="us-east-2")}
    session_clients = []
    if auth == "borrowed-iam-session":
        original_client = connection["session"].client
        def recorded_client(*args, **kwargs):
            session_clients.append(args[0] if args else kwargs["service_name"])
            return original_client(*args, **kwargs)
        monkeypatch.setattr(connection["session"], "client", recorded_client)
    actor = toolkit.Agent("baker", skills=(a.bind(tools=(quote,)),), instructions="Quote bread.",
        framework=toolkit.framework(framework), runtime=toolkit.runtime(provider="bedrock-runtime",
        model="fixture", region="us-east-2", max_turns=1, max_retries=0, **connection))
    result = actor.run({"count": 2})
    assert result.ok, result.errors
    assert len(seen) == 1
    assert "INSTRUCTIONS_A" in json.dumps(seen[0].get("system"))
    assert "SECRET_REFERENCE" not in json.dumps(seen[0])
    assert [t["toolSpec"]["name"] for t in seen[0]["toolConfig"]["tools"]] == ["quote"]
    if auth == "borrowed-iam-session":
        assert "bedrock-runtime" in session_clients


def test_bounded_discovery_and_inventories(tmp_path, monkeypatch):
    source = package(tmp_path)
    p = toolkit.SkillPackage(source)
    archive = p.export(tmp_path / "valid.zip")
    with pytest.raises(ValueError, match="requires a directory"):
        toolkit.SkillPackage.discover(archive)
    monkeypatch.setattr(packages, "_COUNT_LIMIT", 1)
    with pytest.raises(ValueError, match="discovery entries"):
        toolkit.SkillPackage.discover(tmp_path)
    with pytest.raises(ValueError, match="Too many ZIP"):
        toolkit.SkillPackage(archive)
    monkeypatch.setattr(packages, "_COUNT_LIMIT", 1000)
    monkeypatch.setattr(packages, "_TOTAL_LIMIT", 1)
    with pytest.raises(ValueError, match="total size"):
        toolkit.SkillPackage(source)
    monkeypatch.setattr(packages, "_TOTAL_LIMIT", 16 * 1024 * 1024)
    monkeypatch.setattr(packages, "_ARCHIVE_LIMIT", 1)
    with pytest.raises(ValueError, match="Archive size"):
        toolkit.SkillPackage(archive)


@pytest.mark.parametrize("content", [b"---\nname: skill-a\n", b"---\n" + b"x" * 16385])
def test_frontmatter_missing_close_and_oversize(tmp_path, content):
    source = package(tmp_path)
    (source / "SKILL.md").write_bytes(content)
    with pytest.raises(ValueError, match="frontmatter"):
        toolkit.SkillPackage(source)


def test_missing_skill_explicit_zip_directory_and_invalid_export(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="requires SKILL.md"):
        toolkit.SkillPackage(empty)
    source = package(tmp_path)
    archive = tmp_path / "explicit.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("skill-a/", b"")
        z.writestr("skill-a/SKILL.md", (source / "SKILL.md").read_bytes())
    p = toolkit.SkillPackage(archive)
    assert "INSTRUCTIONS_A" in p.read_instructions()
    with pytest.raises(ValueError, match="end in .zip"):
        p.export(tmp_path / "bad.txt")
    assert not (tmp_path / "bad.txt").exists()


@pytest.mark.parametrize("manifest", ["{", '{"files":null}',
    '{"format":"x","format":"y","files":{}}', '{"files":{"x":{"size":true}}}'])
def test_manifest_syntax_schema_and_duplicate_keys(tmp_path, manifest):
    source = package(tmp_path)
    (source / "agentic-manifest.json").write_text(manifest)
    with pytest.raises(ValueError):
        toolkit.SkillPackage(source).verify()


def test_file_size_change_detected(tmp_path, monkeypatch):
    p = toolkit.SkillPackage(package(tmp_path))
    original = packages.SkillPackage._open
    def changed(self, name):
        if name == "references/prices.md":
            return io.BytesIO(b"changed")
        return original(self, name)
    monkeypatch.setattr(packages.SkillPackage, "_open", changed)
    with pytest.raises(ValueError, match="size changed"):
        p.read_reference("references/prices.md")


def test_directory_replaced_by_file_fails(tmp_path):
    source = package(tmp_path)
    p = toolkit.SkillPackage(source)
    source.rename(tmp_path / "previous")
    source.write_text("not a directory")
    with pytest.raises(ValueError, match="requires a directory or ZIP"):
        p.read_instructions()


def test_zip_member_open_failure_closes_container(tmp_path):
    archive = toolkit.SkillPackage(package(tmp_path)).export(tmp_path / "valid.zip")
    with pytest.raises(KeyError):
        packages._ZipStream(archive, "skill-a/missing")
    archive.unlink()


def test_special_file_inventory_rejected(tmp_path, monkeypatch):
    source = package(tmp_path)
    original = Path.stat
    def special_stat(self, *args, **kwargs):
        if self == source / "skill.py":
            return SimpleNamespace(st_mode=stat.S_IFSOCK)
        return original(self, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", special_stat)
    with pytest.raises(ValueError, match="Special files"):
        toolkit.SkillPackage(source)


@pytest.mark.parametrize("name", ["agentic-manifest.json", "Agentic-Manifest.JSON"])
def test_reserved_manifest_directory_rejected(tmp_path, name):
    source = package(tmp_path)
    (source / name).mkdir()
    with pytest.raises(ValueError, match="reserved for a file"):
        toolkit.SkillPackage(source)
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("skill-a/SKILL.md", (source / "SKILL.md").read_bytes())
        z.writestr("skill-a/" + name + "/child", b"data")
    with pytest.raises(ValueError, match="reserved for a file"):
        toolkit.SkillPackage(archive)


def _chat_fixture_response(payload, turn):
    """Wire responses only: the real SDK must parse and invoke the actual Tool."""
    message = ({"role": "assistant", "content": None, "tool_calls": [{
        "id": "call_quote", "type": "function",
        "function": {"name": "quote", "arguments": '{"count":2}'}}]}
        if turn == 1 else {"role": "assistant", "content": "Quoted 6."})
    base = {"id": "chatcmpl_fixture", "object": "chat.completion", "created": 1,
            "model": "fixture"}
    usage = {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5}
    finish = "tool_calls" if turn == 1 else "stop"
    if not payload.get("stream"):
        return {**base, "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                "usage": usage}
    delta = dict(message)
    if "tool_calls" in delta:
        delta["tool_calls"][0]["index"] = 0
        delta.pop("content")
    chunks = [
        {**base, "object": "chat.completion.chunk", "choices": [
            {"index": 0, "delta": delta, "finish_reason": None}]},
        {**base, "object": "chat.completion.chunk", "choices": [
            {"index": 0, "delta": {}, "finish_reason": finish}], "usage": usage},
    ]
    return ("".join("data: " + json.dumps(chunk) + "\n\n" for chunk in chunks)
            + "data: [DONE]\n\n").encode()


def _responses_fixture_response(payload, turn):
    output = ([{"type": "function_call", "id": "fc_quote", "call_id": "call_quote",
                "name": "quote", "arguments": '{"count":2}', "status": "completed"}]
              if turn == 1 else [{"type": "message", "id": "msg_final", "role": "assistant",
                  "status": "completed", "content": [
                      {"type": "output_text", "text": "Quoted 6.", "annotations": []}]}])
    return {"id": f"resp_{turn}", "object": "response", "created_at": 1, "model": "fixture",
            "status": "completed", "output": output, "parallel_tool_calls": False,
            "tool_choice": "auto", "tools": payload.get("tools", []), "error": None,
            "incomplete_details": None, "metadata": {}, "temperature": 1, "top_p": 1,
            "usage": {"input_tokens": 3, "output_tokens": 2, "total_tokens": 5,
                      "input_tokens_details": {"cached_tokens": 0},
                      "output_tokens_details": {"reasoning_tokens": 0}}}


@pytest.mark.parametrize("framework", ["openai-agents", "strands"])
@pytest.mark.parametrize("provider,endpoint,key", [
    ("openai-runtime", "https://openai.invalid/v1", "synthetic-openai"),
    ("ollama-runtime", "http://127.0.0.1:11434/v1", "synthetic-local"),
    ("ollama-runtime", "https://cloud.invalid/v1", "synthetic-cloud"),
    ("vllm-runtime", "https://vllm.invalid/v1", "synthetic-vllm"),
])
def test_package_real_sdk_mock_transport(tmp_path, monkeypatch, record_property, framework, provider, endpoint, key):
    import httpx
    from agents import set_tracing_disabled
    set_tracing_disabled(True)
    for name in ("OPENAI_BASE_URL", "OLLAMA_BASE_URL", "VLLM_BASE_URL"):
        monkeypatch.setenv(name, "https://ambient.invalid/v1")
    for name in ("OPENAI_API_KEY", "OLLAMA_API_KEY", "VLLM_API_KEY"):
        monkeypatch.setenv(name, "synthetic-ambient")
    monkeypatch.setenv("OPENAI_AGENTS_DISABLE_TRACING", "1")
    monkeypatch.setenv("OTEL_SDK_DISABLED", "true")
    requests, effects = [], []
    responses_api = framework == "openai-agents" and provider == "openai-runtime"
    expected_path = "/responses" if responses_api else "/chat/completions"

    def respond(request):
        assert str(request.url) == endpoint + expected_path
        assert request.headers["authorization"] == "Bearer " + key
        payload = json.loads(request.content)
        requests.append(payload)
        assert len(requests) <= 2, "Unexpected retry, fallback or extra model turn"
        if responses_api:
            assert not payload.get("stream")
            return httpx.Response(200, json=_responses_fixture_response(payload, len(requests)))
        content = _chat_fixture_response(payload, len(requests))
        if isinstance(content, bytes):
            return httpx.Response(200, content=content, headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json=content)

    # Preserve SDKs, clients, HTTP hooks and serializers; replace the HTTP wire only.
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: transport)
    monkeypatch.setattr(httpx.Client, "_transport_for_url", lambda self, url: transport)
    package(tmp_path)
    package(tmp_path, "skill-b", "INSTRUCTIONS_B")
    a, _b = toolkit.SkillPackage.discover(tmp_path)

    @toolkit.tool
    def quote(count: int) -> dict:
        """Quote fictional bread at three units per portion."""
        effects.append(count)
        return {"total": count * 3}

    class State(pydantic.BaseModel):
        count: int

    actor = toolkit.Agent("baker", skills=(a.bind(tools=(quote,)),),
        instructions="Call quote once with the requested count, then report its total.",
        framework=toolkit.framework(framework), runtime=toolkit.runtime(provider=provider,
        model="fixture", endpoint=endpoint, api_key=key, max_turns=2, max_tool_calls=1, max_retries=0),
        contract={"tool_expectation": {"all_of": ["quote"]}, "completion": "always_finalize"})
    graph = toolkit.Graph(State)
    graph.add_node("baker", actor)
    graph.add_edge(toolkit.START, "baker")
    graph.add_edge("baker", toolkit.END)
    result = toolkit.System("tokyo_sdk", graph=graph).run({"count": 2})
    assert result.ok, result.errors
    assert result.check_invariants().ok
    assert effects == [2]
    assert len(requests) == 2
    first = requests[0]
    assert "INSTRUCTIONS_A" in json.dumps(first)
    assert "INSTRUCTIONS_B" not in json.dumps(requests)
    assert "SECRET_REFERENCE" not in json.dumps(requests)
    tools = first["tools"]
    assert [(t["name"] if responses_api else t["function"]["name"]) for t in tools] == ["quote"]
    second = requests[1]
    if responses_api:
        outputs = [item for item in second["input"] if item.get("type") == "function_call_output"]
        assert len(outputs) == 1 and outputs[0]["call_id"] == "call_quote"
        content = outputs[0]["output"]
    else:
        outputs = [item for item in second["messages"] if item.get("role") == "tool"]
        assert len(outputs) == 1 and outputs[0]["tool_call_id"] == "call_quote"
        content = outputs[0]["content"]
    if isinstance(content, list):
        assert all(block["type"] == "text" for block in content)
        content = "".join(block["text"] for block in content)
    # Function outputs are protocol text: these pinned SDKs serialize it differently.
    if framework == "openai-agents":
        assert content == str({"total": 6})
    else:
        assert json.loads(content) == {"total": 6}
    assert result.text == "Quoted 6."
    assert result.data == {"count": 2}  # Graph keeps its declared business state.
    runs = list(result.walk())
    assert len(runs) >= 3  # System, Agent and the executed actor are separate evidence owners.
    agents = [run for run in runs if run.meta.get("kind") == "agent"]
    assert len(agents) == 1 and agents[0].data["text"].strip() == "Quoted 6."
    assert bool(first.get("stream")) is (framework == "strands")
    events = [event for run in runs for event in run.tool_events if event.name == "quote" and event.ok]
    assert len(events) == 1
    assert events[0].input == {"count": 2}
    assert events[0].output == {"total": 6} or events[0].output.get("data") == {"total": 6}
    record_property("framework", framework)
    record_property("provider", provider)
    record_property("wire_route", endpoint + expected_path)
    record_property("http_requests", len(requests))
    record_property("tool_invocations", len(effects))
    record_property("lineage_invariants", "PASS")
    record_property("tool_output_encoding", "python-repr" if framework == "openai-agents" else "json")
    record_property("tool_output_and_call_id", "PASS")
    record_property("final_output", result.text)
