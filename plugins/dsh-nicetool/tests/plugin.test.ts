import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { Context } from '@deepseek-ai/cordis';
import type { ToolDefinition } from '@deepseek-ai/dsh-tools';
import { apply } from '../src/index.ts';
function load() {
  const tools: ToolDefinition[]=[];
  const ctx={tools:{register:(tool: ToolDefinition) => tools.push(tool)}} as unknown as Context;
  apply(ctx);return tools;
}
test('UI-only Host entry needs no credentials and registers no model tools', () => {
  const ctx={tools:{register:() => assert.fail('UI may not register tools')}} as unknown as Context;
  apply(ctx,{mode:'ui'});
});
test('default preset exposes only read-only discovery, and validates model parameters', async () => {
  const old={...process.env};
  try {
    process.env.NICETOOL_SEARCH_URL='https://nicetool.example.com/portal';process.env.NICETOOL_SEARCH_TOKEN='test-token'; delete process.env.NICETOOL_ENABLE_PREVIEW; delete process.env.NICETOOL_WORKSPACE;
    const tools=load(); assert.deepEqual(tools.map(t=>t.name),['nicetool_search','nicetool_capability']);
    assert.equal(tools[0].isConcurrencySafe?.({query:'x'}),true);
    await assert.rejects(async () => tools[0].execute({query:32},{} as never));
  } finally {process.env=old;}
});
test('preview is opt-in, refuses a production target, and never adds publish/delete', () => {
  const old={...process.env};
  try {
    process.env.NICETOOL_SEARCH_URL='https://nicetool.example.com/portal';process.env.NICETOOL_SEARCH_TOKEN='test-token'; process.env.NICETOOL_ENABLE_PREVIEW='1'; process.env.NICETOOL_WORKSPACE='/tmp';
    process.env.NICETOOL_PREVIEW_URL='https://test.example/portal';process.env.NICETOOL_PREVIEW_TOKEN='preview-token';
    assert.deepEqual(load().map(t=>t.name),['nicetool_search','nicetool_capability','nicetool_reference','nicetool_read_file','nicetool_write_file','nicetool_validate','nicetool_preview','nicetool_preview_log']);
    process.env.NICETOOL_PREVIEW_URL='https://nicetool.example.com/portal';
    assert.throws(load,/正式服/);
  } finally {process.env=old;}
});

test('search mode exposes only discovery even when authoring and preview are configured', () => {
  const old={...process.env};
  try {
    process.env.NICETOOL_SEARCH_URL='https://nicetool.example.com/portal';process.env.NICETOOL_SEARCH_TOKEN='test-token';process.env.NICETOOL_WORKSPACE='/tmp';process.env.NICETOOL_ENABLE_PREVIEW='1';
    delete process.env.NICETOOL_PREVIEW_URL;delete process.env.NICETOOL_PREVIEW_TOKEN;
    const tools:ToolDefinition[]=[];
    apply({tools:{register:(tool:ToolDefinition)=>tools.push(tool)}} as unknown as Context,{mode:'tools',scope:'search'});
    assert.deepEqual(tools.map(t=>t.name),['nicetool_search','nicetool_capability']);
  } finally {process.env=old;}
});
