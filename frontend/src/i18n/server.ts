/**
 * Localize messages that the Python API server sends back (HTTP `detail`,
 * `reason`, `message`). The server speaks English so its API stays stable;
 * the UI maps the messages it knows to the active locale here. Anything not
 * listed passes through unchanged, so new server messages still show up,
 * just in English.
 */
import { t } from './index';

/** Server messages that are fixed strings. Each one is a key in ko.json. */
export const SERVER_EXACT_MESSAGES = [
  "'channel' and 'content' are required",
  "'hotwords' must be text",
  "'model' field is required",
  'A token is required',
  'A weather location is required',
  'Action not found',
  'Agent is already running',
  'Agent is archived',
  'Agent not found',
  'Agent tools not available',
  'An OpenWeather API key is required',
  'At least one RSS feed URL is required',
  'Audio not available',
  'Channel bridge not configured',
  'Content is empty',
  'Could not save your analytics choice.',
  'DOCX parsing requires python-docx. Install with: pip install python-docx',
  'Engine not available for streaming',
  'Engine unhealthy',
  'Failed to send message',
  'Invalid SendBlue credentials',
  'Memory is not configured',
  "Missing 'file' field",
  "Missing 'text'",
  'Model deletion requires an unambiguous Ollama host',
  'Model pulling is only supported with the Ollama engine',
  'No digest for today',
  'No text-to-speech backend available',
  'No speech backend configured',
  'No trace database',
  'PDF parsing requires pdfplumber or PyPDF2. Install one with: pip install pdfplumber',
  'Path is outside the allowed workspace directories.',
  'Refusing to index a sensitive file.',
  'Session not found',
  'Speech backend not configured',
  'Speech synthesis failed',
  'Task not found',
  'Trace not found',
  'api_key_id and api_secret_key are required',
  'to_number is required',
  'webhook_url is required',
  'No cloud models available (check API keys)',
  'Cloud engine reloaded',
  'Configured default model',
  'No local chat model available',
  'Only local chat model available',
  'No engine available',
  'Use TOML files in ~/.openjarvis/skills/',
  'Skill removal not yet supported via API',
] as const;

/**
 * Server messages built with f-strings: a regex for the English text and the
 * ko.json key to render, with captures bound to {{a}}, {{b}}, ... in order.
 * More specific patterns come first.
 */
export const SERVER_MESSAGE_PATTERNS: [RegExp, string][] = [
  [/^Connector '(.+)' is not connected$/, "Connector '{{a}}' is not connected"],
  [/^Connector '(.+)' not found$/, "Connector '{{a}}' not found"],
  [/^No OAuth provider configured for '(.+)'$/, "No OAuth provider configured for '{{a}}'"],
  [
    /^Sync for '(.+)' is still stopping; indexed content was not purged$/,
    "Sync for '{{a}}' is still stopping; indexed content was not purged",
  ],
  [
    /^Sync for '(.+)' is still stopping; retry disconnect before reconnecting or syncing$/,
    "Sync for '{{a}}' is still stopping; retry disconnect before reconnecting or syncing",
  ],
  [
    /^Malformed credentials — expected 'CLIENT_ID:CLIENT_SECRET'\. Create an OAuth client at: (.+)$/s,
    "Malformed credentials — expected 'CLIENT_ID:CLIENT_SECRET'. Create an OAuth client at: {{a}}",
  ],
  [/^Disconnected, but indexed-data cleanup failed: (.+)$/s, 'Disconnected, but indexed-data cleanup failed: {{a}}'],
  [/^Failed to reach SendBlue: (.+)$/s, 'Failed to reach SendBlue: {{a}}'],
  [/^Failed to register webhook: (.+)$/s, 'Failed to register webhook: {{a}}'],
  [/^Failed to save config: (.+)$/s, 'Failed to save config: {{a}}'],
  [/^Failed to send test message: (.+)$/s, 'Failed to send test message: {{a}}'],
  [/^SendBlue API error: (.+)$/s, 'SendBlue API error: {{a}}'],
  [/^Ollama error: (.+)$/s, 'Ollama error: {{a}}'],
  [/^Ollama unreachable: (.+)$/s, 'Ollama unreachable: {{a}}'],
  [/^Path not found: (.+)$/s, 'Path not found: {{a}}'],
  [/^Speech transcription failed: (.+)$/s, 'Speech transcription failed: {{a}}'],
  [/^Text exceeds (\d+) characters$/, 'Text exceeds {{a}} characters'],
  [/^Trace '(.+)' not found$/, "Trace '{{a}}' not found"],
  [/^Unsupported file type: (.*)\. Allowed: (.+)$/s, 'Unsupported file type: {{a}}. Allowed: {{b}}'],
  [/^Second-largest local model \((.+)B parameters\)$/, 'Second-largest local model ({{a}}B parameters)'],
];

const EXACT = new Set<string>(SERVER_EXACT_MESSAGES);

/** Translate a message from the API server into the active locale. */
export function translateServerMessage(message: string): string;
export function translateServerMessage(message: string | null | undefined): string | null | undefined;
export function translateServerMessage(message: string | null | undefined) {
  if (!message) return message;
  const msg = message.trim();
  if (EXACT.has(msg)) return t(msg);
  for (const [re, key] of SERVER_MESSAGE_PATTERNS) {
    const m = msg.match(re);
    if (m) {
      const vars: Record<string, string> = {};
      m.slice(1).forEach((v, i) => {
        vars[String.fromCharCode(97 + i)] = v;
      });
      return t(key, vars);
    }
  }
  return message;
}
