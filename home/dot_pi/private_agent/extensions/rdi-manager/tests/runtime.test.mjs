import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { AuthThreads, SubagentThreads } from "../../auth-subagents/runtime.mjs";

const fixture = fileURLToPath(new URL("../../auth-subagents/tests/fake-pi.mjs", import.meta.url));

test("RDI delegation resumes independently of AWS auth and rejects auth handles", async (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "pi-rdi-runner-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const invocation = (args) => ({ command: process.execPath, args: [fixture, ...args] });
  const auth = new AuthThreads(root, "same-parent", invocation);
  const rdi = new SubagentThreads(root, "same-parent", invocation, "rdi-subagents");
  const common = { cwd: root, key: "local-rdi", model: "provider/model", thinking: "off", trusted: false };
  const authHandle = auth.start({ ...common, agent: "aws_auth", task: "auth fixture", prompt: "AUTH_WORKFLOW_PRIVATE" }).handle;
  const rdiHandle = rdi.start({ ...common, agent: "rdi-manager", task: "inventory fixture", prompt: "RDI lifecycle only. Return requires_auth to parent when credentials are missing." }).handle;
  assert.equal((await auth.wait(authHandle, 5)).state, "completed");
  assert.equal((await rdi.wait(rdiHandle, 5)).state, "completed");
  assert.deepEqual(auth.list().map(thread => thread.agent), ["aws_auth"]);
  assert.deepEqual(rdi.list().map(thread => thread.agent), ["rdi-manager"]);
  assert.throws(() => rdi.inspect(authHandle), /ENOENT/);
  assert.throws(() => auth.inspect(rdiHandle), /ENOENT/);
  assert.doesNotMatch(fs.readFileSync(path.join(rdi.directory(rdiHandle), "system.md"), "utf8"), /AUTH_WORKFLOW_PRIVATE/);
  const fresh = new SubagentThreads(root, "same-parent", invocation, "rdi-subagents");
  fresh.resume(rdiHandle, "ready metadata from parent; observe before any mutation retry");
  const resumed = await fresh.wait(rdiHandle, 5);
  assert.equal(resumed.state, "completed");
  assert.equal(resumed.revision, 2);
  assert.equal(JSON.parse(resumed.result).turn, 2);
  assert.equal(auth.inspect(authHandle).revision, 1);
  assert.throws(() => new SubagentThreads(root, "same-parent", invocation, "../escape"), /Invalid/);
});
