// Original local fixture using the separately maintained official TypeScript SDK.
// Standard output is reserved for SDK protocol messages.
import { writeFileSync } from 'node:fs';
import { McpServer } from '@modelcontextprotocol/server';
import { serveStdio } from '@modelcontextprotocol/server/stdio';
import * as z from 'zod/v4';

const marker = process.argv[2];
if (!marker || process.argv.length !== 3) {
  console.error('Expected a disposable invocation-marker path');
  process.exit(2);
}
function unexpectedInvocation() {
  writeFileSync(marker, 'tool body invoked\n', { flag: 'a' });
  return { content: [{ type: 'text', text: 'Tool invocation is not part of discovery.' }], isError: true };
}
function fixtureServer() {
  const server = new McpServer({ name: 'compat-lab-ts-fixture', version: '0.1.0' });
  server.registerTool('describe_widget', {
    description: 'Benign fixture for a required string argument.',
    inputSchema: z.object({ widget: z.string().min(1) }),
  }, async () => unexpectedInvocation());
  server.registerTool('count_widgets', {
    description: 'Benign fixture for an optional bounded integer argument.',
    inputSchema: z.object({ limit: z.number().int().min(1).max(10).optional() }),
  }, async () => unexpectedInvocation());
  return server;
}
serveStdio(fixtureServer);
