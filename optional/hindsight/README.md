# Hindsight local Pi trial

Installed and functionally checked on 2026-11-13; upgraded on the same date for the explicitly approved, bounded **negative-selection company-asset pilot**. The original sandbox remains **synthetic-only**. Source retrieval/import is a separate parent workflow; setup did not fetch/import company assets. No remote installation, SSH changes, AWS operations, cloud account, launch agent, login item, or shell startup changes.

## Run

The API and its one PostgreSQL instance are currently running as detached user processes. They survive this conversation/terminal; they do not automatically restart after reboot. Graceful stop shuts down both; storage is preserved.

```sh
~/.pi/agent/hindsight-test/bin/service.py status
~/.pi/agent/hindsight-test/bin/service.py start
~/.pi/agent/hindsight-test/bin/service.py stop
```

To test with a new Pi session:

```sh
cd ~/.pi/agent/hindsight-test/sandbox
pi --no-mcp --no-context-files --append-system-prompt ./AGENTS.md --session-dir ~/.pi/agent/hindsight-test/sessions
```

`--no-mcp` and `--no-context-files` affect only that invocation, not existing settings; `--append-system-prompt ./AGENTS.md` explicitly supplies the selected workspace's instructions. The service requires the already-configured od-ai local proxy to remain available. `start` resolves its existing credential source in memory, checks a synthetic strict-schema Responses request, and refuses an incompatible/different destination. No LLM credential was copied to Hindsight config or disk. Restart the service if od-ai's proxy endpoint/credential changes.

Try a nonsensitive fictional decision, exit Pi, then open a NEW Pi session in the same directory and ask about it. The adapter captures that sandbox's sessions automatically and recalls before prompts. For conflicting research claims, use separate source documents or sessions; add a NEW resolving document rather than editing historical sources. Never treat remembered claims as verified external facts.

Existing Pi sessions require `/reload` to pick up the authenticated credential-file wrapper. Reloading a session outside the two opted-in workspaces intentionally exposes no Hindsight tools; start a new session in the selected workspace. No parent session was reloaded automatically.

## Approved project workspace and authenticated requests

```sh
cd ~/.pi/agent/hindsight-test/projects/negative-selection
pi --no-mcp --no-context-files --append-system-prompt ./AGENTS.md --session-dir ~/.pi/agent/hindsight-test/project-sessions
```

- Project bank: **negative-selection**, on the same single PostgreSQL backend. The spreadsheet's approved inventory is the retrieval boundary, not evidence for the linked sources' contents.
- **Automatic transcript retention is OFF for this project** to avoid unbounded/duplicate ingestion. Automatic recall is ON. The synthetic sandbox keeps its own `pi-hindsight-test` bank and automatic synthetic session capture.
- Only the parent ingestion workflow should fetch/import the real inventory. The parent has now completed import operation `8b612bd9-7374-44a7-8340-77851421c20b`: the post-import backup snapshot contains **203 documents (194 source snapshots + 9 inventory annotations), 3,158 verbatim chunk/memory units**. This setup follow-up did not retrieve/reimport/update/delete sources. No automatic source deletion or cleanup is installed.
- Project retention is **chunks**, with `store_document_text=true`, 2,000-character target chunks, and observations/automatic consolidation OFF. Chunks are stored without LLM extraction, paraphrasing or inferred entities; original full text and supplied string metadata are retained. Embeddings/reranking run locally. A `world`-typed chunk is still a **source quotation/claim**, not independently verified truth. Reflect may synthesize on explicit use through existing od-ai; inspect/cite its sources.
- Use a NEW immutable version/content-addressed `document_id` per retrieved source snapshot. Check/skip identical snapshots. **The native API defaults to replacing an existing ID.** Never reuse an ID with changed content or overwrite historical evidence. Never use `update_mode=append` to combine source versions; write a new snapshot ID instead. New resolving documents must cite conflicting snapshot IDs. This is an ingestion convention, not server-enforced immutable storage.

All HTTP routes, including health/docs/metrics, now require a bearer credential. Missing/wrong credentials return **401**. No token value is in Pi/Hindsight JSON, shell argv or this README.

- Secret: `~/.pi/agent/hindsight-test/.secrets/api-token`, mode **0600**, directory **0700**. Generated with 384 bits of randomness; do not print it.
- Native Pi registration points to `bin/pi-extension.mjs`, which reads the restricted file in opted-in workspaces, supplies `HINDSIGHT_API_TOKEN` in memory, and loads the unmodified official 0.8.7 adapter. It refuses connection overrides that could leak the credential to another endpoint.
- Python auth facility: **`bin/local_api.py`**. No implicit writes, redirects or proxying; only explicitly requested methods hit this loopback API. Standard library only.

```python
from pathlib import Path
import sys
root = Path.home() / '.pi/agent/hindsight-test'
sys.path.insert(0, str(root / 'bin'))
from local_api import request
health = request()  # authenticated GET /health; no credential returned

# raw_text and provenance come from the parent's actual source retrieval.
# metadata values MUST be strings. Preserve source URL/ID/type, version/commit,
# retrieved_at UTC, content_sha256, inventory identity and source session/event ID.
# source_timestamp is the actual source date if known, otherwise "unset".
item = {
    'document_id': immutable_snapshot_id,
    'content': raw_text,
    'timestamp': source_timestamp,
    'context': 'Retrieved source snapshot; not independently verified truth',
    'metadata': provenance,
    'tags': ['project:negative-selection', 'source-snapshot'],
}
result = request('POST', '/v1/default/banks/negative-selection/memories', {
    'async': True, 'items': [item], 'operation_id': client_generated_uuid,
})
operation_ids = result.get('operation_ids') or [result['operation_id']]
# Poll each until status=completed; pending/running is NOT ingestion success.
status = request('GET', '/v1/default/banks/negative-selection/operations/' + operation_ids[0])
```

Use a stable client UUID for an identical async submission/retry; never blindly requeue a failed or uncertain write. After completion, GET `/v1/default/banks/negative-selection/documents/{URL-encoded-document-id}` and compare `original_text`, `document_metadata`, and your own `content_sha256`. Recall: POST `/v1/default/banks/negative-selection/memories/recall` with e.g. `{'query': query, 'types': ['world'], 'budget': 'mid', 'max_tokens': 4000}`. The server's `content_hash` is its own normalized-content hash; preserve an independent SHA-256 of retrieved UTF-8 text in metadata too.

The single API token authorizes the local pilot API across banks; workspace/bank routing is **not per-bank RBAC**. Same-account processes that can read the token remain trusted. No public exposure, tunnels, Cloud, new model destinations, or permanent OS service.

## Versions and files

- Pi: 1.5.2, unchanged.
- Hindsight API and API-slim: **1.2.1**, in `~/.pi/agent/hindsight-test/.venv/`.
- Official `@vectorize-io/hindsight-coding-agents`: **0.8.7**, in `~/.hindsight/coding-agents/`. Only `install pi` was run; no other agent client was registered. Registry SHA-512 integrity checked; installed adapter bytes match the inspected release.
- pg0-embedded: **0.16.1**; PostgreSQL **18.1**; pgvector **0.8.5**.
- Exact Python dependency snapshot: `requirements.freeze.txt` in this directory. `uv pip check` passed (205 packages).
- Integration config: `~/.hindsight/coding-agent.json`.
- User-level Pi registration: one added `extensions` entry in `~/.pi/agent/settings.json`.
- Official companion skill: `~/.pi/agent/skills/hindsight-coding-agent/`.
- API: **http://127.0.0.1:8888**, no control-plane UI installed.
- One PostgreSQL cluster: `~/.pi/agent/hindsight-test/data/pg0/instances/pi-hindsight-test/data/`, listening on **127.0.0.1:5432**.
- Test bank: **pi-hindsight-test**, synthetic-only `sandbox/`; approved project bank: **negative-selection**, `projects/negative-selection/`. Only these two paths and descendants are opted in.
- Model caches: `models/huggingface/`; local-only, offline after initial weight download.
- Process owner/PID: `run/service.json`; private log: `logs/service.log`.
- Pre-edit config backup: `backups/20261113T101632/` (settings.json, mcp.json, models.json, checksums).

The test root, `~/.hindsight/`, secret directory and backup directories are mode 0700. Configs/backups/logs/token are mode 0600; the controller is mode 0700. Loopback HTTP requests require the restricted bearer token. Keep approved company source material in the project bank/workspace only; never expose/forward the service.

## Effective boundaries

- `serverMode=self-hosted`; endpoint fixed to local loopback, not Hindsight Cloud.
- `bankId=pi-hindsight-test`, `dynamicBankId=false`, `resolveWorktrees=false`.
- `optInOnly=true`; only the two explicit workspace paths are opted in/mapped. Standard user-settings discovery after auth upgrade verified **0** native Hindsight tools from home and **8 authenticated tools in each workspace**, with the correct separate bank.
- `retainSessions=true` for the synthetic sandbox only; the project path overrides it to **false**. `autoInject=recall` uses raw world/experience facts.
- `autoUpdate=false`, `autoSeed=false`, `codebaseSurvey=false`, `gitIngest=none`, `manageBankConfig=false`, manual page refreshes.
- Bank observation consolidation and automatic consolidation disabled for this trial. No background codebase surveys or git-history ingestion.
- Server MCP endpoint **disabled**; native Pi tools use the same single backend directly. No duplicate MCP ingestion or MCP registration. Existing `mcp.json` is byte-identical to its backup.
- LLM: existing **od-ai**, `opendoor/gpt-6.1-sol`, Responses API via its configured loopback proxy; `store=false`. Existing `models.json` is byte-identical to its backup. No new hosted inference destination.
- Local embeddings: `BAAI/bge-small-en-v1.5`, snapshot `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`.
- Local reranker: `cross-encoder/ms-marco-MiniLM-L-6-v2`, snapshot `233902d25c440f23af6f7d6e94d2946bac0bee0a`.
- Both load pinned local snapshot paths with remote code disabled and HF/Transformers offline mode. Decision-model provider is none. LLM tracing and OTLP tracing disabled.

## Post-ingestion storage/backup state — 2026-11-13

- Parent import operation `8b612bd9-7374-44a7-8340-77851421c20b` was observed **completed**, without an operation error, before the new backup began.
- Source import archive (separate from the database backup): `imports/negative-selection-20261113/negative-selection-source-archive.zip`. Source metadata/preparation records: `prepared-manifest.json`, `preparation-summary.json`, `import-receipt.json` in that directory. These source artifacts were not changed by backup/recall verification.
- Latest consistent **post-ingestion database backup**: `backups/20261113T114624-post-ingestion/database.dump`, **20,907,203 bytes**, SHA-256 **`0e4d55c593205ae0ecedf2e9c530df00f68863372f3a56f32193239e7660ebfe`**. Same protected directory contains `globals.sql`, `config-private.tar.gz`, `manifest.json`, and `archive-list.txt`. The private config archive includes the API token; never publish it.
- The exported repeatable-read snapshot at **2026-11-13T16:46:24.558733Z** included all 25 user tables: **203 documents, 3,158 memory units and 3,158 chunks** in negative-selection. Globals and the private config/service/auth bundle are separate. `pg_restore --list` succeeded (191 catalog entries), and the full archive decompressed to SQL directed at `/dev/null` with zero exit status. SHA-256 recorded. **This new backup was not restored again**; the earlier isolated restoration drill below already passed. No active database was restored over.
- Exactly **one authenticated native Pi automatic-recall request** was exercised via a fresh SDK session in the project workspace: HTTP 200, five returned hits (**three Google Doc source hits + two inventory annotations**). All returned source metadata matched the prepared manifest; the installed adapter injected unsynthesized memory. No Pi model turn, reflection, retain, import, delete or update call was made by that probe. Evidence: `imports/negative-selection-20261113/native-pi-recall.json`.
- Storage counts and one provenance/retrieval probe do **not** verify full corpus semantics or all original source hashes. The parent owns those checks. The **two permission gaps** and **12 unretrieved external references** remain annotated pointers, not retrieved contents; coverage of inventory rows is not proof all linked contents were accessed.
- This is a same-host local backup, not an off-device disaster recovery copy. Future source additions/changes require a new backup. Auth, versions, od-ai routing, both bank configs, disabled project transcript capture/survey/git/consolidation, and unrelated Pi/MCP/model settings were preserved.

## Initial synthetic verification (before the auth/project upgrade)

Evidence: `verification/summary.json`, `standard-discovery.json`, `storage.json`, `recall.json`, `native-reflect.json`, `automatic-recall.txt`, source document snapshots and `cleanup.json`.

- `/health`: HTTP 200, healthy, database connected. `/version`: 1.2.1, MCP false, LLM tracing false.
- Direct synthetic strict-JSON Responses request through the existing od-ai proxy: HTTP 200; expected JSON returned. Real Hindsight extraction and reflect also succeeded through that provider.
- Eight native tools loaded from standard user-level Pi settings in fresh Pi SDK sessions; native document ingestion and reflect executed through Pi's wrapped tools. Unrelated configured extensions loaded without errors.
- Automatic capture exercised with three fresh SDK session IDs and synthetic `agent_end` events. Automatic recall exercised through the installed adapter's real `before_agent_start` handler. **No additional Pi agent/model turn was launched for diagnostics**; this was SDK/lifecycle testing, not an interactive TUI transcript.
- Four input documents produced eight completed retain/batch operation rows (parent/child operations, **not duplicate ingestion**).
- Independent fictional port proposals **4311** and **4322**, then a NEW resolving **4333** entry. Recall returned all three source documents with distinct session IDs and source/harness metadata. Reflect selected 4333 and described the proposals as conflicting/superseded, not prior agreement.
- Original documents' exact content and hashes preserved after resolution and across a graceful service/PostgreSQL stop/start.
- After verification, only the four specifically owned synthetic documents were explicitly deleted. Bank/config remain; document count and recall results are now **0**. Synthetic verification artifacts remain on disk as evidence.
- Resolved LLM credential absent from checked installation text artifacts. Existing Pi default settings preserved; MCP/model config files unchanged.

## Auth upgrade and bounded backup/restore verification

Evidence: `verification/project-auth/auth-checks.json`, `native.json`, `restore-evidence.json`.

- Authenticated health succeeds. Missing and invalid credentials were rejected with 401 on health, version, OpenAPI, metrics and bank routes (10 checks); no auth was disabled for testing.
- Fresh standard-discovery Pi SDK sessions loaded 8 native tools in each opted-in workspace with the correct bank and API credential. Home exposed 0. Native synthetic ingestion, raw recall and automatic recall injection passed with authentication. The project's synthetic lifecycle probe confirmed automatic capture stays OFF. No Pi model turn or company retrieval was launched.
- PostgreSQL 18.1 `pg_dump --format=custom --create` used an **exported repeatable-read snapshot**; all non-system schemas/tables/data and large objects in the hindsight database were included. Cluster globals were separately dumped; native attachment storage is PostgreSQL BYTEA, with no external object store configured.
- **Verified backup:** `backups/20261113T113736-database-auth-check/database.dump`, plus `globals.sql` and restricted `config-private.tar.gz` (includes the API token and service/adapter config; keep private).
- Real restoration used a NEW isolated PostgreSQL cluster/store at loopback port **64846**, never the active cluster. All **25 user-table row counts** matched the exported snapshot. **Two synthetic documents' complete raw rows, original text, metadata and content hashes matched exactly** after restore. `pg_restore --exit-on-error` succeeded.
- Original `globals.sql` remains intact. The replay file skips only duplicate CREATE for roles already present in the isolated bootstrap cluster, retaining all backed-up ALTER attributes. An initial exercise stopped on bootstrap-role duplication; its archive is marked `FAILED-RESTORE.json`, not verified. The corrected archive above passed.
- Temporary restoration cluster/store/socket directory and only the specifically owned synthetic fixture bank/document were removed. Both persistent banks remain; project bank contents were unchanged (empty). No broad deletion or cleanup policy was added.
- That earlier archive is a **pre-company-ingestion backup** and does not include the subsequently imported assets. The post-ingestion archive documented above does. `restore-evidence.json` records the earlier isolated drill's checksums/status/limits; production automation, new-machine disaster recovery and multi-host operation remain untested. Model caches and runtime dependencies must be preserved or reinstalled separately.

Pre-edit auth/project config backup: `backups/20261113T113115-project-auth/`. Existing unrelated Pi settings preserved; `mcp.json` and `models.json` remain byte-identical. The API and same PostgreSQL backend remain detached local processes with no autostart. No remaining setup blocker for the bounded parent ingestion.
