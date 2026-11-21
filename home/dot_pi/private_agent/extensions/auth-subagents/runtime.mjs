import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import * as fs from "node:fs";
import * as path from "node:path";
import { fileURLToPath } from "node:url";

const hash = (value) => createHash("sha256").update(value).digest("hex").slice(0, 32);
export const readJSON = (file) => JSON.parse(fs.readFileSync(file, "utf8"));
export function saveJSON(file, value) {
  const temporary = `${file}.${process.pid}.tmp`;
  fs.writeFileSync(temporary, JSON.stringify(value), { mode: 0o600 });
  fs.renameSync(temporary, file);
}
export function alive(pid) {
  if (!Number.isInteger(pid) || pid < 1) return false;
  try { process.kill(pid, 0); return true; }
  catch (error) { return error.code === "EPERM"; }
}

// Match Pi's installed CLI, including managed installs; never invoke a shell.
export function piInvocation(args) {
  const script = process.argv[1];
  if (script && !script.startsWith("/$bunfs/") && !/^[A-Za-z]:[\\/]~BUN[\\/]/.test(script) && fs.existsSync(script)) {
    return { command: process.execPath, args: [script, ...args] };
  }
  return /^(node|bun)(\.exe)?$/i.test(path.basename(process.execPath))
    ? { command: "pi", args }
    : { command: process.execPath, args };
}

export class AuthThreads {
  constructor(agentDir, parentId, invocation = piInvocation, namespace = "auth-subagents") {
    if (!["auth-subagents", "rdi-subagents"].includes(namespace)) throw new Error("Invalid subagent namespace");
    this.root = path.join(agentDir, namespace, hash(parentId));
    this.invocation = invocation;
  }
  directory(handle) {
    if (!/^[a-f0-9]{32}$/.test(handle)) throw new Error("Invalid subagent handle");
    return path.join(this.root, handle);
  }
  inspect(handle) {
    const dir = this.directory(handle);
    const state = readJSON(path.join(dir, "state.json"));
    if (state.state !== "running") return state;
    let pid;
    try { pid = Number(fs.readFileSync(path.join(dir, "worker.pid"), "utf8")); }
    catch (error) { if (error.code !== "ENOENT") throw error; }
    // The worker writes its PID before starting Pi. Allow only its startup race.
    if (!alive(pid) && (pid || Date.now() - Date.parse(state.startedAt) > 10_000)) {
      return { ...state, state: "interrupted", reason: "Worker stopped. Resume this handle; inspect existing work before repeating any operation." };
    }
    return state;
  }
  list() {
    if (!fs.existsSync(this.root)) return [];
    return fs.readdirSync(this.root).filter((name) => /^[a-f0-9]{32}$/.test(name)).map((handle) => this.inspect(handle));
  }
  start({ agent, task, cwd, key = "default", prompt, model, thinking, trusted }) {
    const handle = hash(JSON.stringify([agent, cwd, key]));
    const dir = this.directory(handle);
    fs.mkdirSync(this.root, { recursive: true, mode: 0o700 });
    fs.chmodSync(this.root, 0o700);
    try { fs.mkdirSync(dir, { mode: 0o700 }); }
    catch (error) {
      if (error.code !== "EEXIST") throw error;
      return { ...this.inspect(handle), existing: true, note: "Start is idempotent; this task was not resubmitted. Use resume for follow-ups." };
    }
    fs.writeFileSync(path.join(dir, "system.md"), prompt, { mode: 0o600 });
    saveJSON(path.join(dir, "thread.json"), { handle, agent, cwd, key, model, thinking, trusted });
    return this.dispatch(handle, task);
  }
  resume(handle, task) {
    const previous = this.inspect(handle);
    if (previous.state === "running") throw new Error("Subagent is running. Wait for this handle before sending a follow-up; no new process was started.");
    return this.dispatch(handle, task);
  }
  dispatch(handle, task) {
    if (typeof task !== "string" || !task.trim()) throw new Error("A nonempty task is required");
    const dir = this.directory(handle);
    const lock = path.join(dir, "dispatch.lock");
    fs.mkdirSync(lock); // Cross-runtime guard; held only during synchronous dispatch.
    try {
      const thread = readJSON(path.join(dir, "thread.json"));
      let revision = 1;
      if (fs.existsSync(path.join(dir, "state.json"))) {
        const prior = this.inspect(handle);
        if (prior.state === "running") throw new Error("Subagent is already running");
        revision = prior.revision + 1;
      }
      const args = ["--mode", "json", "-p", "--session", path.join(dir, "session.jsonl"),
        "--append-system-prompt", path.join(dir, "system.md"), "--no-skills", "--no-prompt-templates",
        "--no-extensions", "-e", "builtin:codemode", "-e", "builtin:tool-search", "-e", "builtin:mcp",
        "--tools", "read,bash,edit,write,codemode,tool_search", thread.trusted ? "--approve" : "--no-approve"];
      if (thread.model) args.push("--model", thread.model);
      if (thread.thinking) args.push("--thinking", thread.thinking);
      const requestFile = path.join(dir, `request-${revision}.json`);
      saveJSON(requestFile, { ...thread, revision, task, invocation: this.invocation(args) });
      const state = { handle, agent: thread.agent, cwd: thread.cwd, key: thread.key, revision,
        state: "running", startedAt: new Date().toISOString() };
      fs.rmSync(path.join(dir, "worker.pid"), { force: true });
      saveJSON(path.join(dir, "state.json"), state);
      const fd = fs.openSync(path.join(dir, `worker-${revision}.log`), "a", 0o600);
      try {
        const child = spawn(process.execPath, [fileURLToPath(new URL("./worker.mjs", import.meta.url)), requestFile], {
          cwd: thread.cwd, detached: true, stdio: ["ignore", fd, fd],
          env: { ...process.env, PI_AUTH_SUBAGENT: "1" },
        });
        child.on("error", () => saveJSON(path.join(dir, "state.json"), {
          ...state, state: "failed", reason: "Unable to launch subagent worker; inspect its private log.",
        }));
        child.unref();
      } finally { fs.closeSync(fd); }
      return state;
    } finally { fs.rmdirSync(lock); }
  }
  async wait(handle, seconds = 10, signal) {
    if (!Number.isFinite(seconds) || seconds < 0 || seconds > 50) throw new Error("Wait must be 0–50 seconds");
    const until = Date.now() + seconds * 1000;
    for (;;) {
      const state = this.inspect(handle);
      if (state.state !== "running" || Date.now() >= until || signal?.aborted) return state;
      await new Promise((resolve) => {
        const done = () => { clearTimeout(timer); signal?.removeEventListener("abort", done); resolve(); };
        const timer = setTimeout(done, Math.min(200, until - Date.now()));
        signal?.addEventListener("abort", done, { once: true });
      });
    }
  }
}

// This runner is also used by lifecycle agents; it performs no authentication.
export { AuthThreads as SubagentThreads };
