"""Authenticated requests to the existing local Hindsight API. No implicit mutations.

Import this module using the pilot's bin directory on sys.path. Default method is GET;
POST/PATCH/PUT/DELETE occur only when explicitly requested by the caller. Never print
read_token() or request headers. No credentials are placed in URLs or process argv.
"""
import json
import os
from pathlib import Path
import stat
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8888"
TOKEN_FILE = ROOT / ".secrets/api-token"


def read_token():
    fd = os.open(TOKEN_FILE, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "r") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
            raise PermissionError("Hindsight token must be an owned regular file with mode 0600")
        token = stream.read(4096).strip()
    if len(token) < 64 or not token.isascii() or any(c.isspace() for c in token):
        raise ValueError("Invalid local Hindsight token file")
    return token


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "Redirect refused to protect Authorization", headers, fp)


def request(method="GET", path="/health", payload=None, timeout=180):
    """Return decoded JSON; raise HTTPError on failure. Paths stay on this loopback service."""
    if not path.startswith("/") or path.startswith("//") or any(c in path for c in ("\r", "\n", "\\", "#")):
        raise ValueError("Expected an absolute API path, not a URL")
    if method not in {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"}:
        raise ValueError("Unsupported HTTP method")
    headers = {"Authorization": "Bearer " + read_token(), "Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    with opener.open(req, timeout=timeout) as response:
        body = response.read()
    return json.loads(body) if body else None
