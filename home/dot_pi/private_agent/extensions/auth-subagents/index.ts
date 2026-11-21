import * as fs from "node:fs";
import * as path from "node:path";
import { getAgentDir, parseFrontmatter, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { StringEnum } from "@earendil-works/pi-ai";
import { Type } from "typebox";
import { AuthThreads } from "./runtime.mjs";

const definitions = { aws_auth: "aws-auth.md", "mcp-manager": "mcp-manager.md" } as const;

export default function (pi: ExtensionAPI) {
  // Defense in depth; children explicitly load built-in extensions only.
  if (process.env.PI_AUTH_SUBAGENT === "1") return;
  pi.registerTool({
    name: "auth_subagent",
    label: "Auth subagent",
    description: "Delegate AWS or MCP setup/auth to isolated, resumable Pi sessions. start returns immediately and reuses an existing key without resubmitting. Poll/wait the handle; resume after completion for follow-ups/callbacks. Only final reports reach the parent (16 KiB cap). A completed turn is NOT verified authentication. Wait/abort/reload never kill a provider login.",
    promptSnippet: "Start, poll, or resume the aws_auth and mcp-manager subagents",
    promptGuidelines: [
      "Use auth_subagent with the aws-agent-auth or mcp-agent-auth routing skill; do not perform delegated authentication in the parent.",
      "Use auth_subagent list/status/wait before resume; retain the same handle while approval is pending. Only an explicit verified ready report permits dependent AWS work.",
    ],
    executionMode: "sequential",
    parameters: Type.Object({
      action: StringEnum(["start", "resume", "status", "wait", "list"] as const),
      agent: Type.Optional(StringEnum(["aws_auth", "mcp-manager"] as const)),
      task: Type.Optional(Type.String({ minLength: 1, description: "Verbatim request, authorized scope, machine/environment, errors, browser context, or follow-up. Never pass credentials." })),
      handle: Type.Optional(Type.String({ pattern: "^[a-f0-9]{32}$" })),
      key: Type.Optional(Type.String({ description: "Stable scope within this parent session, e.g. local-opendoor or remote-host-opendoor. Default: default, per agent/cwd." })),
      cwd: Type.Optional(Type.String({ description: "Working directory, resolved relative to the parent cwd. Only used on start." })),
      waitSeconds: Type.Optional(Type.Integer({ minimum: 0, maximum: 50, description: "Observation only; timeout leaves the subagent running. Default 10." })),
    }),
    async execute(_id, params, signal, _onUpdate, ctx) {
      const agentDir = getAgentDir();
      const threads = new AuthThreads(agentDir, ctx.sessionManager.getSessionId());
      let result;
      if (params.action === "list") {
        // Do not repeat old reports/approval links when merely listing handles.
        result = threads.list().map(({ result: _report, ...state }) => state);
      } else if (params.action === "start") {
        if (!params.agent || !params.task?.trim()) throw new Error("start requires agent and task");
        if (signal?.aborted) throw new Error("Cancelled before dispatch");
        const file = path.join(agentDir, "agents", definitions[params.agent]);
        const { body } = parseFrontmatter(fs.readFileSync(file, "utf8"));
        const cwd = fs.realpathSync(path.resolve(ctx.cwd, params.cwd ?? "."));
        const sameCwd = cwd === fs.realpathSync(ctx.cwd);
        result = threads.start({
          agent: params.agent, task: params.task, cwd, key: params.key,
          prompt: `Pi resource root for this run: ${agentDir}\nAgent definition: ${file}\n\n${body}\n\nReturn only a compact parent-facing report/questions, not tool output. Your Pi conversation is persistent. When awaiting human input, leave the detached login alive and return its request/process handle. The parent will resume this same conversation. Never delegate recursively.`,
          model: ctx.model ? `${ctx.model.provider}/${ctx.model.id}` : undefined,
          thinking: ctx.thinkingLevel,
          trusted: sameCwd && ctx.isProjectTrusted(),
        });
      } else {
        if (!params.handle) throw new Error(`${params.action} requires handle`);
        if (params.action === "resume") {
          if (!params.task?.trim()) throw new Error("resume requires a follow-up task");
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
