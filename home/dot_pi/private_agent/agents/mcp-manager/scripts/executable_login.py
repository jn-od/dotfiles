#!/usr/bin/env python3
"""Persistent PTY owner for Pi or Codex MCP OAuth. Callbacks enter through stdin, never argv/disk."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import re
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import termios
import time
from urllib.parse import urlsplit


def save(file, data):
    fd, temporary = tempfile.mkstemp(dir=file.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream)
        os.replace(temporary, file)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read(directory):
    return json.loads((directory / "state.json").read_text())


def status(directory, locked_here=False):
    state = read(directory)
    if state["status"] in ("starting", "running"):
        if locked_here:
            state.update(status="interrupted", reason="Login owner stopped; inspect before retrying")
        else:
            with (directory / "lock").open("a+") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    pass
                else:
                    state.update(status="interrupted", reason="Login owner stopped; inspect before retrying")
    log = directory / "output.log"
    if log.exists():
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 12000))
            state["output_tail"] = stream.read().decode(errors="replace")
    return state


def worker(directory, lock_fd):
    state = read(directory)
    master, slave = pty.openpty()
    attributes = termios.tcgetattr(slave)
    attributes[3] &= ~termios.ECHO
    termios.tcsetattr(slave, termios.TCSANOW, attributes)
    sockdir = Path(tempfile.mkdtemp(prefix="pi-mcp-login-"))
    listener = socket.socket(socket.AF_UNIX)
    proc = None
    try:
        listener.bind(str(sockdir / "input"))
        listener.listen(1)
        listener.setblocking(False)
        # Pi checks stdin.isTTY for callback support. A non-TTY stderr keeps
        # Node readline from echoing the redirect URL into the private log.
        proc = subprocess.Popen(state["command"], cwd=state["cwd"], stdin=slave, stdout=slave,
                                stderr=subprocess.PIPE, start_new_session=True)
        os.close(slave)
        slave = None
        state.update(status="running", pid=proc.pid, input_socket=str(sockdir / "input"))
        save(directory / "state.json", state)
        selector = selectors.DefaultSelector()
        selector.register(master, selectors.EVENT_READ, "output")
        selector.register(proc.stderr, selectors.EVENT_READ, "stderr")
        selector.register(listener, selectors.EVENT_READ, "input")
        deadline = time.monotonic() + state["timeout"] + 30
        with (directory / "output.log").open("ab", buffering=0) as log:
            while proc.poll() is None:
                if time.monotonic() > deadline:
                    raise TimeoutError("Login exceeded its configured authorization window")
                for event, _ in selector.select(timeout=0.2):
                    if event.data in ("output", "stderr"):
                        try:
                            fd = master if event.data == "output" else proc.stderr.fileno()
                            chunk = os.read(fd, 65536)
                        except OSError:
                            chunk = b""
                        if chunk:
                            log.write(chunk)
                        else:
                            selector.unregister(event.fileobj)
                    else:
                        connection, _ = listener.accept()
                        with connection:
                            connection.settimeout(2)
                            payload = b""
                            while b"\n" not in payload and len(payload) <= 8192:
                                chunk = connection.recv(8192)
                                if not chunk:
                                    break
                                payload += chunk
                            if b"\n" in payload and len(payload) <= 8192:
                                os.write(master, payload)
                                connection.sendall(b"accepted")
            # Drain the terminal after exit so explicit login-success evidence is retained.
            for fd in (master, proc.stderr.fileno()):
                os.set_blocking(fd, False)
                while True:
                    try:
                        chunk = os.read(fd, 65536)
                        if not chunk:
                            break
                        log.write(chunk)
                    except OSError:
                        break
        proc.stderr.close()
        code = proc.wait()
        state.update(status="completed" if code == 0 else "failed", exit_code=code)
    except Exception as error:
        state.update(status="failed", reason=str(error))
    finally:
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        state.pop("input_socket", None)
        save(directory / "state.json", state)
        listener.close()
        (sockdir / "input").unlink(missing_ok=True)
        sockdir.rmdir()
        os.close(master)
        if slave is not None:
            os.close(slave)
        os.close(lock_fd)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    start = actions.add_parser("start")
    start.add_argument("server")
    start.add_argument("--client", choices=("pi", "codex"), default="pi")
    start.add_argument("--local", action="store_true")
    start.add_argument("--timeout", type=int, default=300)
    start.add_argument("--retry", action="store_true")
    for name in ("status", "input"):
        actions.add_parser(name).add_argument("handle")
    internal = actions.add_parser("_worker")
    internal.add_argument("directory")
    internal.add_argument("lock_fd", type=int)
    args = parser.parse_args()
    if args.action == "_worker":
        worker(Path(args.directory), args.lock_fd)
        return 0
    root = Path(os.environ.get("PI_CODING_AGENT_DIR", "~/.pi/agent")).expanduser().resolve() / "mcp-login-processes"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    root.chmod(0o700)
    if args.action == "start":
        if not re.fullmatch(r"[A-Za-z0-9_-]+", args.server) or not 1 <= args.timeout <= 900:
            raise ValueError("Invalid server name or timeout (1–900 seconds)")
        if args.client == "codex" and args.local:
            raise ValueError("--local is only supported for Pi registrations")
        cli = shutil.which(args.client)
        if not cli:
            raise ValueError(args.client + " CLI is required")
        cwd = str(Path.cwd().resolve())
        if args.client == "codex":
            config = Path(os.environ.get("CODEX_HOME", "~/.codex")).expanduser().resolve() / "config.toml"
        else:
            config = Path(cwd) / ".pi/mcp.json" if args.local else root.parent / "mcp.json"
        handle = hashlib.sha256((str(config) + "\0" + args.server).encode()).hexdigest()[:32]
        directory = root / handle
        directory.mkdir(exist_ok=True, mode=0o700)
        fd = os.open(directory / "lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return status(directory)
            if (directory / "state.json").exists() and not args.retry:
                return status(directory, locked_here=True)
            command = [cli, "mcp", "login", args.server]
            if args.client == "pi":
                command.extend(["--timeout", str(args.timeout)])
                if args.local:
                    command.append("--local")
            save(directory / "state.json", {"handle": handle, "client": args.client, "config": str(config),
                 "server": args.server, "status": "starting", "command": command, "cwd": cwd,
                 "timeout": args.timeout, "started_at": time.time()})
            (directory / "output.log").write_bytes(b"")
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "_worker", str(directory), str(fd)],
                             pass_fds=(fd,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        finally:
            os.close(fd)
        return status(directory)
    if not re.fullmatch(r"[a-f0-9]{32}", args.handle):
        raise ValueError("Invalid login handle")
    directory = root / args.handle
    state = status(directory)
    if args.action == "input":
        if state["status"] != "running" or not state.get("input_socket"):
            raise ValueError("Login is not waiting in a live PTY")
        callback = sys.stdin.buffer.read(8193).strip()
        if not callback or len(callback) > 8192 or b"\n" in callback or b"\r" in callback:
            raise ValueError("Provide one full redirect URL on stdin")
        url = urlsplit(callback.decode())
        if url.scheme != "http" or url.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Expected the MCP CLI's loopback redirect URL")
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(3)
            client.connect(state["input_socket"])
            client.sendall(callback + b"\n")
            if client.recv(64) != b"accepted":
                raise ValueError("Callback was not accepted by the live PTY")
        return {"handle": args.handle, "status": "input_delivered", "verified": False}
    return state


if __name__ == "__main__":
    try:
        result = main()
        if isinstance(result, dict):
            print(json.dumps(result))
            sys.exit(0 if result.get("status") == "completed" else 1 if result.get("status") in ("failed", "interrupted") else 2)
    except (OSError, ValueError) as error:
        print(json.dumps({"status": "failed", "reason": str(error)}))
        sys.exit(1)
