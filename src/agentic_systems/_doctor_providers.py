"""Provider diagnostics. Never put configuration values or exception text in reports."""
import http.client
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, urlsplit

FIELDS = {
    "python": (),
    "openai": ("OPENAI_API_KEY", "OPENAI_MODEL"),
    "bedrock": ("AWS_BEARER_TOKEN_BEDROCK", "AWS_REGION", "BEDROCK_MODEL_ID",
                "AWS_DEFAULT_REGION", "AWS_PROFILE", "AWS_ACCESS_KEY_ID",
                "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"),
    "ollama": ("OLLAMA_BASE_URL", "OLLAMA_MODEL"),
    "vllm": ("VLLM_BASE_URL", "VLLM_MODEL", "VLLM_API_KEY"),
}
MODELS = {p: next(k for k in keys if "MODEL" in k) for p, keys in FIELDS.items() if keys}


def add_options(parser):
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="JSON report (default)")
    output.add_argument("--text", action="store_true", help="Readable summary")
    parser.add_argument("--env-file", help="Explicit UTF-8 configuration file")
    parser.add_argument("--provider", choices=FIELDS, help="Limit provider diagnostics")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-connections", action="store_true", help="Request model lists without inference")
    mode.add_argument("--live", action="store_true", help="One potentially billable request, requires --provider")


def _settings(filename, online, keys):
    values = {}
    path = Path(filename or ".env")
    use_file = bool(filename) or (not online and path.is_file())
    if use_file:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.strip().removeprefix("export ").partition("=")
            key = key.strip()
            if key in keys:
                value = value.strip()
                if value.startswith(("'", '"')):
                    match = re.fullmatch(r"""(['"])(.*?)\1(?:\s+#.*)?""", value)
                    if not match:
                        raise ValueError
                    value = match[2]
                else:
                    value = re.split(r"\s+#", value, maxsplit=1)[0]
                values[key] = value
    if online and "VLLM_BASE_URL" in values and not os.getenv("VLLM_BASE_URL") and os.getenv("VLLM_API_KEY"):
        # Do not send an inherited token to a host chosen by a file.
        raise ValueError
    return {k: os.environ.get(k, values.get(k, "")).strip() for k in keys}, use_file


def _configured(provider, env):
    if provider == "python":
        return True
    if provider == "openai":
        return bool(env["OPENAI_API_KEY"])
    if provider == "bedrock":
        return bool((env["AWS_REGION"] or env["AWS_DEFAULT_REGION"]) and (
            env["AWS_BEARER_TOKEN_BEDROCK"] or env["AWS_PROFILE"] or
            (env["AWS_ACCESS_KEY_ID"] and env["AWS_SECRET_ACCESS_KEY"])))
    return bool(env[provider.upper() + "_BASE_URL"])


def _request(url, token, body):
    # Direct connection, no redirects, proxies, URL credentials or implicit auth.
    parts = urlsplit(url)
    if (not parts.hostname or parts.username is not None or parts.query or parts.fragment
            or parts.scheme not in ("http", "https")
            or (parts.scheme == "http" and token and parts.hostname not in ("localhost", "127.0.0.1", "::1"))):
        raise ValueError
    cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = cls(parts.hostname, parts.port, timeout=5)
    try:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        conn.request("POST" if body else "GET", parts.path, json.dumps(body) if body else None, headers)
        response = conn.getresponse()
        return response.status, response.read(2_000_000)
    finally:
        conn.close()


def _iam(env, region, body):
    import boto3
    from botocore.config import Config
    session = boto3.Session(profile_name=env["AWS_PROFILE"] or None,
                            aws_access_key_id=env["AWS_ACCESS_KEY_ID"] or None,
                            aws_secret_access_key=env["AWS_SECRET_ACCESS_KEY"] or None,
                            aws_session_token=env["AWS_SESSION_TOKEN"] or None)
    client = session.client("bedrock-runtime" if body else "bedrock", region_name=region,
                            config=Config(connect_timeout=5, read_timeout=5, retries={"max_attempts": 0}))
    if body:
        return client.converse(modelId=env["BEDROCK_MODEL_ID"], **body)
    return client.list_foundation_models()


def _call(provider, env, live):
    if provider == "bedrock":
        region = env["AWS_REGION"] or env["AWS_DEFAULT_REGION"]
        if not re.fullmatch(r"[a-z]{2}-[a-z]+-\d+", region):
            raise ValueError
        token = env["AWS_BEARER_TOKEN_BEDROCK"]
        body = {"messages": [{"role": "user", "content": [{"text": "Say OK"}]}],
                "inferenceConfig": {"maxTokens": 8}} if live else None
        if not token:
            return 200, json.dumps(_iam(env, region, body)).encode()
        service = "bedrock-runtime" if live else "bedrock"
        path = "/model/" + quote(env["BEDROCK_MODEL_ID"], safe="") + "/converse" if live else "/foundation-models"
        return _request(f"https://{service}.{region}.amazonaws.com{path}", token, body)
    base = "https://api.openai.com/v1" if provider == "openai" else env[provider.upper() + "_BASE_URL"]
    token = env.get(provider.upper() + "_API_KEY", "")
    base = base.rstrip("/")
    if not base.endswith("/v1"):
        base += "/v1"
    if not live:
        return _request(base + "/models", token, None)
    limit = "max_completion_tokens" if provider == "openai" else "max_tokens"
    return _request(base + "/chat/completions", token, {
        "model": env[MODELS[provider]], "messages": [{"role": "user", "content": "Say OK"}], limit: 8})


def _probe(provider, env, live, row):
    row["attempted"] = True
    try:
        status, raw = _call(provider, env, live)
        row["reachable"] = True
        if status != 200:
            row["error"] = f"http_{status}"
            if status == 401:
                row["authenticated"] = False
            return
        data = json.loads(raw)
        if live:
            result = data["output"]["message"]["content"] if provider == "bedrock" else data["choices"][0]["message"]
            if not result:
                raise ValueError
            row["verified"] = True
        elif not isinstance(data["modelSummaries" if provider == "bedrock" else "data"], list):
            raise ValueError
        if provider in ("openai", "bedrock"):
            row["authenticated"] = True
    except Exception as exc:
        # Provider, transport and parsing errors can all contain sensitive text.
        response = getattr(exc, "response", None)
        code = response.get("ResponseMetadata", {}).get("HTTPStatusCode") if isinstance(response, dict) else None
        if isinstance(code, int):
            row.update(reachable=True, error=f"http_{code}")
        elif row["reachable"]:
            row["error"] = "invalid_response"
        else:
            row.update(reachable=False, error="request_failed")


def diagnose(args, report, parser):
    online = args.live or args.check_connections
    if args.live and args.provider not in MODELS:
        parser.error("--live requires one remote --provider")
    selected = [args.provider] if args.provider else list(FIELDS)
    keys = [key for provider in selected for key in FIELDS[provider]]
    try:
        env, loaded = _settings(args.env_file, online, keys)
    except (OSError, ValueError):
        parser.error("Cannot read configuration. Check the file and quoting.")
    providers = {}
    for name in selected:
        configured = _configured(name, env)
        row = providers[name] = dict(configured=configured, attempted=False, reachable=None,
                                     authenticated=None, verified=None)
        if args.live and (not configured or not env[MODELS[name]]):
            parser.error("--live requires provider configuration and a model")
        if online and configured and name != "python":
            _probe(name, env, args.live, row)
    dependencies = report["dependencies"]
    core = report["requirements_source"] != "unavailable" and all(
        dep["status"] == "ok" for dep in dependencies.values() if dep["required"])
    frameworks = {"native": core, "openai-agents": dependencies.get("openai-agents", {}).get("status") == "ok",
                  "strands": dependencies.get("strands-agents", {}).get("status") == "ok"}
    report.update(providers=providers, env_file_loaded=loaded, frameworks=frameworks, core_ready=core,
                  configuration_scope="presence-only",
                  configuration={k: bool(v) for k, v in env.items()},
                  services_checked=any(r["attempted"] for r in providers.values()),
                  inference_requested=args.live,
                  inference_executed=any(r["verified"] for r in providers.values()))
    if online:
        report["scope"] = "live" if args.live else "connections"
    return report


def render(report):
    lines = [f"Agentic Systems {report['version']}", "Environment file: " +
             ("loaded" if report["env_file_loaded"] else "not loaded"), "Dependencies"]
    for name, item in report["dependencies"].items():
        lines.append(f"  {name}: {item['status']}")
    lines.append("Frameworks")
    for name, available in report["frameworks"].items():
        lines.append(f"  {name}: " + ("available" if available else "unavailable"))
    lines.append("Providers")
    for name, row in report["providers"].items():
        flags = " ".join(f"{key}={value}" for key, value in row.items() if value is not None)
        lines.append(f"  {name}: {flags}")
    lines.append("Configuration")
    for key, present in report["configuration"].items():
        lines.append(f"  {key}: " + ("set" if present else "unset"))
    lines.append("Core ready: " + str(report["core_ready"]))
    lines.append("Live inference requested: " + str(report["inference_requested"]))
    return "\n".join(lines)
