// Detached owner for one turn of a persistent Pi subagent session.
import { spawn } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import { StringDecoder } from "node:string_decoder";
import { readJSON, saveJSON } from "./runtime.mjs";

process.umask(0o077);
const requestFile = process.argv[2];
const dir = path.dirname(requestFile);
const request = readJSON(requestFile);
const stateFile = path.join(dir, "state.json");
const initial = readJSON(stateFile);
if (initial.revision !== request.revision) {
  fs.rmSync(requestFile, { force: true });
  process.exit(0); // A superseded delayed worker must never launch another turn.
}
fs.writeFileSync(path.join(dir, "worker.pid"), String(process.pid), { mode: 0o600 });
let lastAssistant;
let settled = false;
let aborted = false;
let buffer = "";
const decoder = new StringDecoder("utf8");
const finish = (changes) => {
  if (readJSON(stateFile).revision !== request.revision) return;
  saveJSON(stateFile, { ...initial, ...changes, finishedAt: new Date().toISOString() });
  fs.rmSync(requestFile, { force: true }); // Callback-bearing task is already in the private session.
};
const processLine = (line) => {
  if (!line.trim()) return;
  const event = JSON.parse(line);
  if (event.type === "message_end" && event.message?.role === "assistant") lastAssistant = event.message;
  if (event.type === "agent_settled") { settled = true; aborted = event.aborted === true; }
};
try {
  const child = spawn(request.invocation.command, request.invocation.args, {
    cwd: request.cwd, shell: false, stdio: ["pipe", "pipe", "inherit"],
    env: { ...process.env, PI_AUTH_SUBAGENT: "1" },
  });
  // Task/callback is never a process argument and is never shell-interpolated.
  child.stdin.on("error", () => {});
  child.stdin.end(request.task);
  let protocolError = false;
  child.stdout.on("data", (chunk) => {
    buffer += decoder.write(chunk);
    let end;
    while ((end = buffer.indexOf("\n")) !== -1) {
      const line = buffer.slice(0, end);
      buffer = buffer.slice(end + 1);
      try { processLine(line); } catch { protocolError = true; }
    }
    if (buffer.length > 16 * 1024 * 1024) { protocolError = true; buffer = ""; child.kill("SIGTERM"); }
  });
  child.on("error", () => finish({ state: "failed", reason: "Pi could not be launched. Inspect the private worker log." }));
  child.on("close", (code, signal) => {
    buffer += decoder.end();
    if (buffer.trim()) { try { processLine(buffer); } catch { protocolError = true; } }
    const stop = lastAssistant?.stopReason;
    if (code !== 0 || signal || protocolError || !settled || aborted || stop !== "stop") {
      finish({ state: "failed", reason: `Pi turn did not complete (exit=${code}, signal=${signal ?? "none"}, stop=${stop ?? "none"}). Inspect the private session/log; do not assume the requested operation succeeded.` });
      return;
    }
    // No thinking, tool calls/results, stderr, or intermediate auth mechanics cross the boundary.
    const output = (lastAssistant.content ?? []).filter((part) => part.type === "text").map((part) => part.text).join("\n");
    if (!output.trim()) { finish({ state: "failed", reason: "Subagent returned no final report." }); return; }
    const bytes = Buffer.from(output, "utf8");
    const truncated = bytes.length > 16 * 1024;
    const result = truncated ? bytes.subarray(0, 16 * 1024).toString("utf8") + "\n[Report truncated; request a compact report through the same handle.]" : output;
    finish({ state: "completed", result, resultTruncated: truncated });
  });
} catch {
  finish({ state: "failed", reason: "Subagent worker failed. Inspect its private log." });
}
