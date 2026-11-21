// Credential-file adapter around the unmodified official Hindsight Pi 0.8.7 extension.
// No secret is stored in Pi/Hindsight JSON or passed in process arguments.
import { readFileSync, lstatSync, realpathSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, sep } from 'node:path';
import { pathToFileURL } from 'node:url';

export default async function localHindsight(pi) {
  const root = join(homedir(), '.pi/agent/hindsight-test');
  const allowed = [join(root, 'sandbox'), join(root, 'projects/negative-selection')];
  const cwd = realpathSync(process.cwd());
  if (!allowed.some(path => cwd === path || cwd.startsWith(path + sep))) return;
  const config = JSON.parse(readFileSync(join(homedir(), '.hindsight/coding-agent.json'), 'utf8'));
  if (config.serverMode !== 'self-hosted' || config.apiUrl !== 'http://127.0.0.1:8888' || config.apiToken) {
    throw new Error('Local Hindsight connection changed; refusing to expose the API credential');
  }
  for (const section of [...Object.values(config.paths || {}), ...Object.values(config.banks || {})]) {
    if (section && typeof section === 'object' && ['apiUrl', 'apiToken', 'serverMode', 'apiPort'].some(k => k in section)) {
      throw new Error('Per-path/bank connection overrides require review before credential use');
    }
  }
  const tokenPath = join(root, '.secrets/api-token');
  const info = lstatSync(tokenPath);
  if (!info.isFile() || info.isSymbolicLink() || (info.mode & 0o777) !== 0o600 || info.uid !== process.getuid()) {
    throw new Error('Local Hindsight token must be an owned regular file with mode 0600');
  }
  const token = readFileSync(tokenPath, 'utf8').trim();
  if (!/^[A-Za-z0-9_-]{64,}$/.test(token)) throw new Error('Invalid local Hindsight token file');
  process.env.HINDSIGHT_API_TOKEN = token;
  const official = await import(pathToFileURL(join(homedir(), '.hindsight/coding-agents/dist/pi.js')).href);
  await official.default(pi);
}
