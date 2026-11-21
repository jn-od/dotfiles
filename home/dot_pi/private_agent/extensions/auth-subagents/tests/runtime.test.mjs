import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { AuthThreads, saveJSON } from "../runtime.mjs";

const fixture = fileURLToPath(new URL("./fake-pi.mjs", import.meta.url));
function setup(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "pi-auth-test-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const invocation = (args) => ({ command: process.execPath, args: [fixture, ...args] });
  const threads = new AuthThreads(root, "parent-session", invocation);
  const start = (task = "first", options = {}) => threads.start({
    agent: "aws_auth", task, cwd: root, key: "local-opendoor", prompt: "Only the auth workflow.",
    model: "provider/test-model", thinking: "high", trusted: false, ...options,
  });
  return { root, threads, start, invocation };
}

async function completed(threads, handle) {
  const state = await threads.wait(handle, 5);
  assert.notEqual(state.state, "running");
  return state;
}

test("fresh context, private files, explicit model/tools, only final report", async (t) => {
  const { root, threads, start } = setup(t);
  const initial = start();
  const final = await completed(threads, initial.handle);
  assert.equal(final.state, "completed");
  assert.equal(JSON.parse(final.result).unicode, "漢字\u2028safe");
  assert.doesNotMatch(JSON.stringify(final), /PRIVATE_/);
  const dir = threads.directory(initial.handle);
  const args = JSON.parse(fs.readFileSync(path.join(dir, "session.jsonl.args"), "utf8"));
  for (const flag of ["--no-skills", "--no-prompt-templates", "--no-extensions", "--no-approve"]) assert.ok(args.includes(flag));
  for (const builtin of ["builtin:codemode", "builtin:tool-search", "builtin:mcp"]) assert.ok(args.includes(builtin));
  assert.equal(args[args.indexOf("--model") + 1], "provider/test-model");
  assert.equal(args[args.indexOf("--thinking") + 1], "high");
  assert.ok(!args.includes("first"));
  assert.equal(fs.statSync(dir).mode & 0o777, 0o700);
  assert.equal(fs.statSync(path.join(dir, "session.jsonl")).mode & 0o777, 0o600);
  assert.equal(fs.existsSync(path.join(dir, "request-1.json")), false);
  assert.ok(fs.readFileSync(path.join(dir, "worker-1.log"), "utf8").includes("PRIVATE_STDERR"));
  assert.equal(fs.statSync(path.dirname(threads.root)).mode & 0o777, 0o700);
});

test("same key idempotent; reload and follow-up preserve conversation, callback via stdin", async (t) => {
  const { root, threads, start, invocation } = setup(t);
  const one = start();
  await completed(threads, one.handle);
  const duplicate = start("must not be sent");
  assert.equal(duplicate.handle, one.handle);
  assert.equal(duplicate.existing, true);
  const reloaded = new AuthThreads(root, "parent-session", invocation);
  const callback = "http://127.0.0.1:1234/callback?code=PRIVATE_CALLBACK";
  reloaded.resume(one.handle, callback);
  const two = await completed(reloaded, one.handle);
  assert.equal(two.revision, 2);
  assert.equal(JSON.parse(two.result).turn, 2);
  const file = path.join(threads.directory(one.handle), "session.jsonl");
  assert.deepEqual(JSON.parse(fs.readFileSync(file, "utf8")), ["first", callback]);
  assert.ok(!fs.readFileSync(file + ".args", "utf8").includes(callback));
  const other = start("other", { key: "other-machine" });
  assert.notEqual(other.handle, one.handle);
  assert.equal(JSON.parse((await completed(threads, other.handle)).result).turn, 1);
});

test("timeout, cancelled observation, duplicate/busy dispatch leave same worker alive", async (t) => {
  const { threads, start } = setup(t);
  const one = start("SLOW");
  assert.equal((await threads.wait(one.handle, 0)).state, "running");
  const controller = new AbortController();
  const pending = threads.wait(one.handle, 5, controller.signal);
  setTimeout(() => controller.abort(), 30);
  assert.equal((await pending).state, "running");
  assert.throws(() => threads.resume(one.handle, "duplicate"), /running/);
  assert.equal(start("ignored").handle, one.handle);
  assert.equal((await completed(threads, one.handle)).revision, 1);
});

for (const task of ["CRASH", "MODEL_ERROR", "ABORTED", "BAD_JSON"]) {
  test(`fail closed: ${task}`, async (t) => {
    const { threads, start } = setup(t);
    const final = await completed(threads, start(task).handle);
    assert.equal(final.state, "failed");
    assert.equal(final.result, undefined);
    assert.doesNotMatch(JSON.stringify(final), /PRIVATE_/);
  });
}

test("output is bounded; dead owner is not treated as successful; safe handles and parent scope", async (t) => {
  const { root, threads, start, invocation } = setup(t);
  const one = start("HUGE");
  const final = await completed(threads, one.handle);
  assert.equal(final.resultTruncated, true);
  assert.ok(Buffer.byteLength(final.result) < 17 * 1024);
  const dir = threads.directory(one.handle);
  saveJSON(path.join(dir, "state.json"), { ...final, state: "running", startedAt: "2000-01-01T00:00:00Z" });
  fs.rmSync(path.join(dir, "worker.pid"));
  assert.equal(threads.inspect(one.handle).state, "interrupted");
  assert.throws(() => threads.inspect("../escape"), /Invalid/);
  const isolated = new AuthThreads(root, "another-parent", invocation);
  assert.deepEqual(isolated.list(), []);
  assert.throws(() => isolated.inspect(one.handle), /ENOENT/);
  await assert.rejects(threads.wait(one.handle, 51), /0–50/);
});
