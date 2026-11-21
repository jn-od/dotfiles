#!/usr/bin/env python3
"""Operational staging API client; does not modify od-project or manage credentials.

GET examples:
  python3 hosted_projects_request.py GET /whoami
  python3 hosted_projects_request.py GET '/projects/autoval2-shadow-reconciliation/file?path=index.html'

Successful stdout is the exact response body, including for binary/empty files;
no presentation newline is added. HTTP status and errors go to stderr.

Private create (only the caller should execute this write):
  python3 hosted_projects_request.py POST /projects --directory /path/to/site \
    --form-string name=autoval2-shadow-reconciliation \
    --form-string 'accessControl={"enabled":true,"allowedEmails":["jonathan.norton@opendoor.com"],"allowedDomains":[],"editors":[]}'

Only native curl is used for HTTP. The same cached cloudflared token provider as
od-project is read into memory and passed to curl through stdin, not argv or disk.
No login, redirects, retries, credential minting, updates, or promotion are performed.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

BASE = "https://projects.simplersell.com/api/v1"
APP = "https://projects.simplersell.com"
VIEWER = "jonathan.norton@opendoor.com"
TOKEN_TIMEOUT = 10
CONNECT_TIMEOUT = 10
FIELDS = {"name", "title", "description", "tags", "series", "filePermissions", "accessControl"}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("method", choices=("GET", "POST"))
    parser.add_argument("path", help="API-v1-relative path; raw-file GET accepts ?path=<URL-encoded relative path>")
    parser.add_argument("--form-string", action="append", default=[], metavar="KEY=VALUE")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--directory", type=Path, help="Upload every regular file below this directory")
    source.add_argument("--file", action="append", default=[], metavar="RELATIVE_PATH=LOCAL_FILE")
    parser.add_argument("--max-time", type=int, help="curl total timeout; defaults: GET 30s, POST 180s (max 600s)")
    args = parser.parse_args(argv)
    args.max_time = args.max_time if args.max_time is not None else (30 if args.method == "GET" else 180)
    if not 1 <= args.max_time <= 600:
        raise ValueError("--max-time must be between 1 and 600 seconds")
    parsed = urlsplit(args.path)
    if (parsed.scheme or parsed.netloc or "#" in args.path
            or any(ord(c) < 32 or ord(c) == 127 for c in args.path)
            or not re.fullmatch(r"/(?:whoami|projects(?:/[a-zA-Z0-9._/-]+)?)", parsed.path)):
        raise ValueError("Only staging /whoami and /projects API paths are supported")
    if any(part in (".", "..", "") for part in parsed.path[1:].split("/")):
        raise ValueError("Invalid API path")
    args.raw_file = False
    if "?" in args.path:
        if (args.method != "GET"
                or not re.fullmatch(r"/projects/[a-z0-9][a-z0-9-]{0,48}[a-z0-9]/file", parsed.path)):
            raise ValueError("Query strings are supported only for GET /projects/<slug>/file?path=...")
        if re.search(r"%(?![0-9a-fA-F]{2})", parsed.query):
            raise ValueError("Invalid percent encoding in raw-file query")
        query = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True,
                          encoding="utf-8", errors="strict", max_num_fields=2)
        if len(query) != 1 or query[0][0] != "path":
            raise ValueError("Raw-file GET requires exactly one path query parameter")
        relative = query[0][1]
        if (not relative or relative.startswith("/") or "\\" in relative
                or any(ord(c) < 32 or ord(c) == 127 for c in relative)
                or any(part in (".", "..", "") for part in relative.split("/"))):
            raise ValueError("Raw-file path must be a safe relative path from project metadata")
        args.raw_file = True
    return args


def private_acl(value):
    try:
        acl = json.loads(value)
    except (ValueError, TypeError):
        raise ValueError("accessControl must be valid JSON") from None
    if (not isinstance(acl, dict)
            or set(acl) - {"enabled", "allowedEmails", "allowedDomains", "editors"}
            or acl.get("enabled") is not True
            or acl.get("allowedEmails") != [VIEWER]
            or acl.get("allowedDomains", []) != []
            or acl.get("editors", []) != []):
        raise ValueError("Creation requires enabled accessControl with Jonathan as the sole allowed email, no domains/editors")
    return json.dumps(acl, separators=(",", ":"))


def upload_parts(args):
    has_upload = bool(args.form_string or args.directory or args.file)
    if args.method == "GET":
        if has_upload:
            raise ValueError("GET cannot carry upload fields or files")
        return []
    if args.path != "/projects":
        raise ValueError("The only supported write is POST /projects (create)")
    fields = {}
    for pair in args.form_string:
        key, separator, value = pair.partition("=")
        if not separator or key not in FIELDS or key in fields:
            raise ValueError("Invalid, duplicate, or unsupported multipart field: " + key)
        fields[key] = value
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,48}[a-z0-9]", fields.get("name", "")):
        raise ValueError("A 2-50-character lowercase project name is required")
    if "accessControl" not in fields:
        raise ValueError("Creation-time accessControl is required; refusing a temporarily company-visible project")
    fields["accessControl"] = private_acl(fields["accessControl"])
    if "filePermissions" in fields:
        try:
            permissions = json.loads(fields["filePermissions"])
        except ValueError:
            raise ValueError("filePermissions must be valid JSON") from None
        if not isinstance(permissions, dict):
            raise ValueError("filePermissions must be a JSON object")

    files = []
    if args.directory:
        directory = args.directory.expanduser().resolve(strict=True)
        if not directory.is_dir():
            raise ValueError("--directory must identify a directory")
        for local in sorted(directory.rglob("*")):
            if local.is_symlink():
                raise ValueError("Symlinks inside an upload directory are refused: " + str(local))
            if local.is_file():
                files.append((local.relative_to(directory).as_posix(), local))
    else:
        for pair in args.file:
            relative, separator, local = pair.partition("=")
            if not separator:
                raise ValueError("--file requires RELATIVE_PATH=LOCAL_FILE")
            files.append((relative, Path(local).expanduser().resolve(strict=True)))
    if not 1 <= len(files) <= 500:
        raise ValueError("Creation requires 1-500 files")
    total = 0
    seen = set()
    parts = []
    for key, value in fields.items():
        parts.extend(["--form-string", key + "=" + value])
    for relative, local in files:
        if (relative.startswith("/") or "\\" in relative or any(ord(c) < 32 for c in relative)
                or any(part in (".", "..", "") for part in relative.split("/")) or relative in seen):
            raise ValueError("Invalid or duplicate relative upload path: " + relative)
        seen.add(relative)
        if not local.is_file():
            raise ValueError("Not a regular file: " + str(local))
        size = local.stat().st_size
        if size > 10 * 1024 * 1024:
            raise ValueError("File exceeds the 10 MB service limit: " + relative)
        total += size
        # Quote local paths for curl's multipart parser (no shell is involved).
        quoted = str(local).replace("\\", "\\\\").replace('"', '\\"')
        if "\r" in quoted or "\n" in quoted:
            raise ValueError("Newlines in local file paths are refused")
        parts.extend(["--form-string", "paths=" + relative, "--form", 'files=@"' + quoted + '"'])
    if total > 50 * 1024 * 1024:
        raise ValueError("Files exceed the 50 MB project limit")
    return parts


def cached_token():
    executable = shutil.which("cloudflared")
    if not executable:
        raise ValueError("cloudflared is not installed")
    try:
        result = subprocess.run([executable, "access", "token", "-app=" + APP],
                                capture_output=True, timeout=TOKEN_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        raise ValueError("Cached credential lookup timed out; no API request sent. Resume mcp-manager; do not start duplicate login") from None
    token = result.stdout.strip()
    if result.returncode or not re.fullmatch(rb"[A-Za-z0-9_.=-]+", token):
        raise ValueError("No usable cached Cloudflare Access token; no API request sent. Resume mcp-manager for authentication")
    return token


def main(argv=None):
    args = parse_args(argv)
    parts = upload_parts(args)  # Validate private creation before reading credentials or making requests.
    token = cached_token()
    accept = "application/octet-stream" if args.raw_file else "application/json"
    command = ["/usr/bin/curl", "--disable", "--config", "-", "--silent", "--show-error",
               "--globoff", "--proto", "=https", "--max-redirs", "0", "--retry", "0",
               "--connect-timeout", str(CONNECT_TIMEOUT), "--max-time", str(args.max_time),
               "--request", args.method, "--header", "Accept: " + accept,
               "--write-out", "\n%{http_code}", *parts, "--url", BASE + args.path]
    config = b'header = "cf-access-token: ' + token + b'"\n'
    try:
        result = subprocess.run(command, input=config, capture_output=True,
                                timeout=args.max_time + 5, check=False)
    except subprocess.TimeoutExpired:
        print("Request exceeded curl's deadline. Outcome unconfirmed; do not retry POST automatically. Read project metadata first.", file=sys.stderr)
        return 1
    body, separator, code = result.stdout.rpartition(b"\n")
    if not separator or not re.fullmatch(rb"[0-9]{3}", code):
        print("curl did not return an HTTP status; outcome unconfirmed. No automatic retry.", file=sys.stderr)
        return 1
    status = int(code)
    print("HTTP " + code.decode(), file=sys.stderr)
    if result.returncode or not 200 <= status < 300:
        # Avoid forwarding authentication pages, callback URLs, or debug/header output.
        print("Request failed (curl exit " + str(result.returncode) + "). No login, redirect, or retry performed.", file=sys.stderr)
        if args.method == "POST":
            print("Check project metadata before considering a retry; the write outcome may be unconfirmed.", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(body)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print("error: " + str(error), file=sys.stderr)
        sys.exit(2)
