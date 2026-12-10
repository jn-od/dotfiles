import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const relativeSkill = ".codex/skills/archive-transcribed-calendar-events";
const sourceSkill = path.join(root, "home/private_dot_codex/skills/archive-transcribed-calendar-events");
const files = ["SKILL.md", "references/calendar-event-json.md", "agents/openai.yaml"];

function machine(t, profile, manageCodex = true) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "meeting-archive-skill-"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const home = path.join(dir, "home with spaces");
  fs.mkdirSync(home, { recursive: true });
  const config = path.join(dir, "chezmoi.toml");
  const env = {
    HOME: home, PATH: process.env.PATH,
    XDG_CONFIG_HOME: path.join(dir, "config"),
    XDG_DATA_HOME: path.join(dir, "data"),
    XDG_CACHE_HOME: path.join(dir, "cache"),
    XDG_STATE_HOME: path.join(dir, "state"),
  };
  const run = (...args) => {
    const result = spawnSync(process.env.CHEZMOI || "chezmoi", [
      "--source", root, "--destination", home,
      "--config", config, "--cache", path.join(dir, "chezmoi-cache"),
      "--persistent-state", path.join(dir, "state.boltdb"), "--no-tty",
      "--override-data", JSON.stringify({ chezmoi: {
        homeDir: home, os: profile === "mac" ? "darwin" : "linux",
      }}), ...args,
    ], { env, encoding: "utf8" });
    assert.equal(result.status, 0, result.stderr || result.error?.message);
    return result.stdout;
  };
  run("init", "--promptDefaults", "--promptChoice", "Machine profile=" + profile);
  if (!manageCodex) {
    const original = fs.readFileSync(config, "utf8");
    assert.ok(original.includes("manageCodex = true"));
    fs.writeFileSync(config, original.replace("manageCodex = true", "manageCodex = false"));
  }
  return { home, run };
}

for (const profile of ["mac", "rdi"]) {
  test(profile + ": archive skill deploys exactly, resolves references, is idempotent, preserves local state", t => {
    const { home, run } = machine(t, profile);
    const configFile = path.join(home, ".codex/config.toml");
    fs.mkdirSync(path.dirname(configFile), { recursive: true });
    fs.writeFileSync(configFile, "# unrelated machine-local sentinel\n");
    const target = path.join(home, relativeSkill);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    run("apply", "--force", target);
    for (const file of files) {
      assert.deepEqual(fs.readFileSync(path.join(target, file)), fs.readFileSync(path.join(sourceSkill, file)));
    }
    const skill = fs.readFileSync(path.join(target, "SKILL.md"), "utf8");
    for (const match of skill.matchAll(/\]\((references\/[^)]+)\)/g)) {
      assert.ok(fs.statSync(path.join(target, match[1])).isFile(), "Missing reference: " + match[1]);
    }
    const before = files.map(file => fs.readFileSync(path.join(target, file), "utf8"));
    run("apply", "--force", target);
    assert.deepEqual(files.map(file => fs.readFileSync(path.join(target, file), "utf8")), before);
    assert.equal(run("status", target).trim(), "");
    assert.equal(fs.readFileSync(configFile, "utf8"), "# unrelated machine-local sentinel\n");
  });

  test(profile + ": manageCodex=false excludes the archive skill", t => {
    const { home, run } = machine(t, profile, false);
    const managed = run("managed", "--path-style", "relative").split("\n");
    assert.equal(managed.some(file => file === relativeSkill || file.startsWith(relativeSkill + "/")), false);
    assert.equal(fs.existsSync(path.join(home, relativeSkill)), false);
  });
}
