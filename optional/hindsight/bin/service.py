#!/usr/bin/env python3
"""Local-only Hindsight trial. No launch agents, tunnels, cloud defaults, or stored LLM keys."""
import fcntl
import json
import logging
import os
from pathlib import Path
import shlex
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urlencode, urlparse
from local_api import read_token, request as api_request

ROOT = Path(__file__).resolve().parents[1]
OWNER = ROOT / "run/service.json"
PORT = 8888
MODEL = "opendoor/gpt-6.1-sol"
PI_DIR = ROOT.parent


def health():
    try:
        return api_request("GET", "/health", timeout=2).get("status") == "healthy"
    except Exception:
        return False


def owned_pid():
    try:
        pid = int(json.loads(OWNER.read_text())["pid"])
        command = subprocess.check_output(["/bin/ps", "-p", str(pid), "-o", "command="], text=True)
        return pid if str(Path(__file__).resolve()) + " serve" in command else None
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        return None


def provider():
    config = json.loads((PI_DIR / "models.json").read_text())["providers"]["od-ai"]
    endpoint = config["baseUrl"].rstrip("/")
    parsed = urlparse(endpoint)
    if config.get("api") != "openai-responses" or parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.path != "/v1":
        raise RuntimeError("od-ai must remain the approved local Responses proxy; refusing another destination")
    source = config.get("apiKey", "")
    if not source.startswith("!"):
        raise RuntimeError("Expected existing od-ai credential indirection")
    argv = shlex.split(source[1:])
    if argv[0] != "/usr/local/opendoor/libexec/od-ai/od-ai-key":
        raise RuntimeError("Credential source changed; review required")
    result = subprocess.run(argv, capture_output=True, text=True, timeout=15)
    key = result.stdout.strip()
    if result.returncode or not key or "\n" in key:
        raise RuntimeError("Existing od-ai credential source unavailable; no authentication attempted")
    return endpoint, key


def preflight(endpoint, key):
    body = {
        "model": MODEL, "store": False, "reasoning": {"effort": "low"}, "max_output_tokens": 256,
        "input": [{"role": "user", "content": "Synthetic local Hindsight startup probe. Return JSON with status equal to ok."}],
        "text": {"format": {"type": "json_schema", "name": "local_hindsight_probe", "strict": True,
                            "schema": {"type": "object", "properties": {"status": {"type": "string"}},
                                       "required": ["status"], "additionalProperties": False}}}
    }
    request = urllib.request.Request(endpoint + "/responses", data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=90) as response:
        data = json.load(response)
    texts = [part["text"] for item in data.get("output", []) if item.get("type") == "message"
             for part in item.get("content", []) if part.get("type") == "output_text"]
    if json.loads("".join(texts)) != {"status": "ok"}:
        raise RuntimeError("Approved proxy failed the synthetic structured-output probe")


def serve():
    api_token = read_token()
    endpoint, key = provider()
    preflight(endpoint, key)
    # Do not inherit AWS credentials, other model keys, Hindsight endpoints, tracing exporters,
    # or unrelated per-operation overrides. Public model weights are downloaded for local inference.
    keep = {k: v for k, v in os.environ.items() if k in {
        "HOME", "USER", "LOGNAME", "PATH", "TMPDIR", "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR"
    }}
    os.environ.clear()
    os.environ.update(keep)
    os.environ.update({
        "PG0_HOME": str(ROOT / "data/pg0"),
        "HF_HOME": str(ROOT / "models/huggingface"), "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1", "ANONYMIZED_TELEMETRY": "False",
        "TOKENIZERS_PARALLELISM": "false", "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2",
        "PYTHON_DOTENV_DISABLED": "1",
        "HINDSIGHT_API_DATABASE_URL": "pg0://pi-hindsight-test?" + urlencode({
            "listen_addresses": "127.0.0.1", "unix_socket_directories": str(ROOT / "run"),
            "max_connections": "50", "shared_buffers": "128MB"
        }),
        "HINDSIGHT_API_LLM_PROVIDER": "openai-responses", "HINDSIGHT_API_LLM_BASE_URL": endpoint,
        "HINDSIGHT_API_LLM_API_KEY": key, "HINDSIGHT_API_LLM_MODEL": MODEL,
        "HINDSIGHT_API_LLM_REASONING_EFFORT": "low", "HINDSIGHT_API_LLM_STRICT_SCHEMA": "true",
        "HINDSIGHT_API_LLM_MAX_CONCURRENT": "2", "HINDSIGHT_API_LLM_MAX_RETRIES": "1",
        "HINDSIGHT_API_LLM_TIMEOUT": "120", "HINDSIGHT_API_LLM_HTTP_LOG_LEVEL": "ERROR",
        "HINDSIGHT_API_EMBEDDINGS_PROVIDER": "local",
        "HINDSIGHT_API_EMBEDDINGS_LOCAL_MODEL": str(ROOT / "models/huggingface/hub/models--BAAI--bge-small-en-v1.5/snapshots/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"),
        "HINDSIGHT_API_EMBEDDINGS_LOCAL_TRUST_REMOTE_CODE": "false",
        "HINDSIGHT_API_EMBEDDINGS_LOCAL_FORCE_CPU": "true",
        "HINDSIGHT_API_EMBEDDINGS_LOCAL_MAX_CONCURRENT": "1",
        "HINDSIGHT_API_RERANKER_PROVIDER": "local",
        "HINDSIGHT_API_RERANKER_LOCAL_MODEL": str(ROOT / "models/huggingface/hub/models--cross-encoder--ms-marco-MiniLM-L-6-v2/snapshots/233902d25c440f23af6f7d6e94d2946bac0bee0a"),
        "HINDSIGHT_API_RERANKER_LOCAL_TRUST_REMOTE_CODE": "false",
        "HINDSIGHT_API_RERANKER_LOCAL_FORCE_CPU": "true",
        "HINDSIGHT_API_RERANKER_LOCAL_MAX_CONCURRENT": "1",
        "HINDSIGHT_API_DECISION_MODEL_PROVIDER": "none",
        "HINDSIGHT_API_WORKER_MAX_SLOTS": "2", "HINDSIGHT_API_WORKER_CONSOLIDATION_RESERVED_SLOTS": "0",
        "HINDSIGHT_API_MCP_ENABLED": "false",
        "HINDSIGHT_API_LOG_LEVEL": "warning", "HINDSIGHT_API_LLM_TRACE_ENABLED": "false",
        "HINDSIGHT_API_OTEL_TRACES_ENABLED": "false",
    })
    # Belt-and-suspenders redaction: never write the resolved provider key to logs.
    factory = logging.getLogRecordFactory()
    def redacted(*args, **kwargs):
        record = factory(*args, **kwargs)
        record.msg = record.getMessage().replace(key, "[REDACTED]").replace(api_token, "[REDACTED]")
        record.args = ()
        return record
    logging.setLogRecordFactory(redacted)
    logging.basicConfig(level=logging.WARNING)
    import uvicorn
    from hindsight_api import MemoryEngine
    from hindsight_api.api import create_app
    memory = MemoryEngine(run_migrations=True)
    app = create_app(memory=memory, http_api_enabled=True, mcp_api_enabled=False, initialize_memory=True)
    from local_auth import LocalBearerAuth
    app.add_middleware(LocalBearerAuth, token=api_token)
    (ROOT / "run/runtime.json").write_text(json.dumps({
        "pid": os.getpid(), "llm_provider": os.environ["HINDSIGHT_API_LLM_PROVIDER"],
        "llm_model": MODEL, "llm_base_url": endpoint,
        "embeddings_model_path": os.environ["HINDSIGHT_API_EMBEDDINGS_LOCAL_MODEL"],
        "reranker_model_path": os.environ["HINDSIGHT_API_RERANKER_LOCAL_MODEL"],
        "hf_offline": os.environ.get("HF_HUB_OFFLINE") == "1",
        "transformers_offline": os.environ.get("TRANSFORMERS_OFFLINE") == "1",
        "aws_environment_present": any(name.startswith("AWS_") for name in os.environ),
        "mcp_enabled": False, "api_auth": "bearer-file", "api_auth_file": str(ROOT / ".secrets/api-token"),
    }, indent=2))
    uvicorn.run(app, host="127.0.0.1", port=PORT, workers=1, log_level="warning", access_log=False,
                timeout_graceful_shutdown=30, ws="wsproto")


def main():
    os.umask(0o077)
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    if action == "serve":
        try:
            serve()
        except Exception as exc:
            # HTTP/provider exception strings can contain payloads; expose the class only.
            print("Local Hindsight failed:", type(exc).__name__, file=sys.stderr)
            raise SystemExit(1)
        return
    if action not in {"start", "stop", "status"}:
        raise SystemExit("Usage: service.py start|stop|status")
    with open(ROOT / "run/control.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        pid = owned_pid()
        if action == "status":
            print(json.dumps({"owned_pid": pid, "healthy": bool(pid and health()), "endpoint": f"http://127.0.0.1:{PORT}", "api_auth": "bearer-file"}))
        elif action == "start":
            if pid:
                print(json.dumps({"already_running": True, "pid": pid, "healthy": health(), "api_auth": "bearer-file"}))
                return
            with socket.socket() as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    sock.bind(("127.0.0.1", PORT))
                except OSError:
                    raise SystemExit("Port 8888 occupied by an unowned process; no changes made")
            child_env = {k: v for k, v in os.environ.items() if k in {
                "HOME", "USER", "LOGNAME", "PATH", "TMPDIR", "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR"
            }}
            with open(ROOT / "logs/service.log", "ab", buffering=0) as log:
                process = subprocess.Popen([str(ROOT / ".venv/bin/python"), str(Path(__file__).resolve()), "serve"],
                    cwd=ROOT / "sandbox", env=child_env, stdout=log, stderr=log,
                    stdin=subprocess.DEVNULL, start_new_session=True)
            OWNER.write_text(json.dumps({"pid": process.pid, "started": time.time()}))
            print(json.dumps({"started_pid": process.pid, "endpoint": f"http://127.0.0.1:{PORT}", "log": str(ROOT / "logs/service.log")}))
        elif pid:
            os.kill(pid, signal.SIGTERM)
            for _ in range(90):
                if not owned_pid():
                    OWNER.unlink(missing_ok=True)
                    print("Stopped local Hindsight; persistent data preserved")
                    return
                time.sleep(1)
            raise SystemExit("Shutdown still pending; no forced termination attempted")
        else:
            print("Local Hindsight not running")


if __name__ == "__main__":
    main()
