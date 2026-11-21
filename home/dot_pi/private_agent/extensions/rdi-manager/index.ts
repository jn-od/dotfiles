import * as fs from "node:fs";
import * as path from "node:path";
import { getAgentDir, parseFrontmatter, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { StringEnum } from "@earendil-works/pi-ai";
import { Type } from "typebox";
import { SubagentThreads } from "../auth-subagents/runtime.mjs";

export default function (pi: ExtensionAPI) {
  if (process.env.PI_AUTH_SUBAGENT === "1") return;
  pi.registerTool({
    name: "rdi_subagent",
    label: "RDI manager",
    description: "Delegate RDI inventory, start/stop, pause/auto-stop controls, reboot, resizing, and scoped lifecycle management to rdi-manager. No AWS login/profile setup: requires_auth must go through the parent to aws_auth. Background work survives observation timeout, Escape, and reload; resume the same handle, never repeat uncertain mutations. Final reports only, capped at 16 KiB.",
    promptSnippet: "Start, poll, or resume the RDI lifecycle manager (no AWS authentication)",
    promptGuidelines: [
      "Use rdi_subagent with the rdi-manager routing skill for RDI lifecycle management; keep AWS authentication in aws_auth via the parent.",
      "Use rdi_subagent status/wait before resume. A completed turn does not prove an instance operation finished; inspect its observed state and verification.",
    ],
    executionMode: "sequential",
    parameters: Type.Object({
      action: StringEnum(["start", "resume", "status", "wait", "list"] as const),
      task: Type.Optional(Type.String({ minLength: 1, description: "Verbatim request, authorized operations/targets, machine, region, and AWS readiness metadata (profile/config path/account/permission set/ARN). No credentials." })),
      handle: Type.Optional(Type.String({ pattern: "^[a-f0-9]{32}$" })),
      key: Type.Optional(Type.String({ description: "Stable scope for the same machine/account/region; reuse for follow-ups. Default: default per cwd." })),
      cwd: Type.Optional(Type.String({ description: "Working directory for start, resolved from the parent's cwd." })),
      waitSeconds: Type.Optional(Type.Integer({ minimum: 0, maximum: 50 })),
    }),
    async execute(_id, params, signal, _onUpdate, ctx) {
      const agentDir = getAgentDir();
      const threads = new SubagentThreads(agentDir, ctx.sessionManager.getSessionId(), undefined, "rdi-subagents");
      let result;
      if (params.action === "list") {
        result = threads.list().map(({ result: _report, ...state }) => state);
      } else if (params.action === "start") {
        if (!params.task?.trim()) throw new Error("start requires task");
        if (signal?.aborted) throw new Error("Cancelled before dispatch");
        const definition = path.join(agentDir, "agents", "rdi-manager.md");
        const { body } = parseFrontmatter(fs.readFileSync(definition, "utf8"));
        const cwd = fs.realpathSync(path.resolve(ctx.cwd, params.cwd ?? "."));
        result = threads.start({
          agent: "rdi-manager", task: params.task, cwd, key: params.key,
          prompt: `Pi resource root: ${agentDir}\nAgent definition: ${definition}\n\n${body}\n\nYour isolated Pi conversation persists across turns. Return only compact reports or questions. Do not delegate recursively. If blocked on AWS credentials, return requires_auth to the parent without attempting login. A timeout is not permission to repeat a lifecycle mutation.`,
          model: ctx.model ? `${ctx.model.provider}/${ctx.model.id}` : undefined,
          thinking: ctx.thinkingLevel,
          trusted: cwd === fs.realpathSync(ctx.cwd) && ctx.isProjectTrusted(),
        });
      } else {
        if (!params.handle) throw new Error(`${params.action} requires handle`);
        if (params.action === "resume") {
          if (!params.task?.trim()) throw new Error("resume requires task");
          if (signal?.aborted) throw new Error("Cancelled before dispatch");
          result = threads.resume(params.handle, params.task);
        } else if (params.action === "wait") {
          result = await threads.wait(params.handle, params.waitSeconds ?? 10, signal);
        } else {
          result = threads.inspect(params.handle);
        }
      }
      return {
        content: [{ type: "text", text: JSON.stringify(result) }],
        details: result,
        isError: !Array.isArray(result) && ["failed", "interrupted"].includes(result.state),
      };
    },
  });
}
