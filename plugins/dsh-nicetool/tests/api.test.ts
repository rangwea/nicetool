import { test } from 'node:test';
import assert from 'node:assert/strict';
import { NiceToolApi, connection, trustedLink, type Fetcher } from '../src/api.ts';
const base = 'https://prod.example/portal';
function mock(body: unknown, status = 200, inspect?: (url: string, init?: RequestInit) => void): Fetcher {
  return (async (url, init) => { inspect?.(String(url), init); return new Response(JSON.stringify(body), { status }); }) as Fetcher;
}
test('only trusted HTTPS configuration and links are admitted', () => {
  for (const bad of ['http://example.com', 'https://user:pass@example.com', 'https://example.com?token=a'])
    assert.throws(() => connection(bad, 'secret'));
  assert.throws(() => connection(base, ''));
  for (const bad of ['javascript:alert(1)', '//evil.example/a', 'https://prod.example/other', '/portal/../private'])
    assert.equal(trustedLink(base, bad), '');
  assert.equal(trustedLink(base, '/portal/client/tool/test'), base + '/client/tool/test');
  assert.equal(trustedLink(base, '/user/tools/p/t'), base + '/user/tools/p/t');
  assert.equal(trustedLink(base, '/client/tool/test'), base + '/client/tool/test');
  assert.equal(trustedLink(base, '/api/tools/preview/log/test'), base + '/api/tools/preview/log/test');
  assert.equal(trustedLink(base, '/user/tools/../../private'), '');
});
test('search uses production adapter, pagination and non-redirecting Host authorization', async () => {
  const api = new NiceToolApi(connection(base, 'host-secret'), mock({ tools: [{tool:'p/t',title:'付款',url:'https://evil.example/',exact_verified_match:true}], total:21,next_offset:10 },200,(url,init) => {
    const parsed = new URL(url); assert.equal(parsed.searchParams.get('q'),'快付单 履约');
    assert.equal(parsed.searchParams.get('offset'),'0'); assert.equal(parsed.searchParams.get('project'),'p');
    assert.equal(init?.redirect,'error'); assert.equal((init?.headers as Record<string,string>).Authorization,'Bearer host-secret');
  }));
  const result = await api.search('快付单 履约',0,'p');
  assert.equal(result.tools[0].url,''); assert.equal(result.tools[0].exact_verified_match,true);
  assert.equal(result.next_offset,10); assert.ok(!JSON.stringify(result).includes('host-secret'));
});
test('capability preserves current/stale and limits for semantic judgment', async () => {
  const api = new NiceToolApi(connection(base,'secret'),mock({tool:'p/t',capability_status:'stale',capability:{limitations:['不支持按月份筛选']},url:base+'/user/tools/p/t'}));
  const result = await api.capability('p','t'); assert.equal(result.capability_status,'stale');
  assert.deepEqual(result.capability,{limitations:['不支持按月份筛选']});
  await assert.rejects(api.capability('..','t'));
});
test('HTTP and transport errors do not leak upstream secrets', async () => {
  const api = new NiceToolApi(connection(base,'secret'),mock({detail:'secret'},403));
  await assert.rejects(api.search('a'), e => e instanceof Error && e.message.includes('403') && !e.message.includes('secret'));
  const failing = new NiceToolApi(connection(base,'secret'),async () => { throw new Error('secret'); });
  await assert.rejects(failing.search('a'), e => e instanceof Error && !e.message.includes('secret'));
});
test('preview submits only code and returns trusted links, never implies runtime success', async () => {
  const api = new NiceToolApi(connection('https://test.example/portal','preview-secret'),mock({url:'https://test.example/portal/client/tool/a',log_url:'https://evil.example/'},200,(_url,init) => {
    assert.equal(init?.method,'POST'); assert.deepEqual(JSON.parse(String(init?.body)),{content:'def main(): pass'});
  }));
  const result = await api.preview('def main(): pass'); assert.equal(result.log_url,''); assert.match(result.message,/尚未验证/);
  await assert.rejects(api.preview('')); await assert.rejects(api.preview('x'.repeat(500001)));
});
test('preview rejects off-origin and missing links', async () => {
  for (const url of ['https://evil.example/','']) {
    const api = new NiceToolApi(connection(base,'secret'),mock({url}));
    await assert.rejects(api.preview('def main(): pass'));
  }
});
test('cancellation is passed to network and remains readable', async () => {
  const controller = new AbortController(); controller.abort();
  const api = new NiceToolApi(connection(base,'secret'),async (_url, init) => {
    assert.equal(init?.signal?.aborted,true); throw new Error('aborted');
  });
  await assert.rejects(api.search('q',0,undefined,controller.signal),/已取消/);
});
test('preview log is bounded, redacts configured token and rejects path injection',async()=>{
  let called=false;
  const api=new NiceToolApi(connection('https://test.example/portal','log-secret'),(async(url,init)=>{
    called=true;assert.match(String(url),/\/preview\/log\/abc\?lines=100$/);assert.equal(init?.redirect,'error');
    return new Response('INFO started log-secret');
  }) as Fetcher);
  const result=await api.previewLog('abc');assert.equal(result.content,'INFO started [REDACTED]');
  called=false;await assert.rejects(api.previewLog('../secret'));assert.equal(called,false);
});

test('local Web API target is configurable without allowing remote plaintext HTTP',()=>{
  assert.equal(connection('http://localhost:8000/app','local-token').base,'http://localhost:8000/app');
  assert.throws(()=>connection('http://remote.example/app','secret'));
});

test('same-environment bridge keeps public tool links and private transport separate', async () => {
  const config = { ...connection('http://127.0.0.1:12345', 'internal-only'), publicBase: base };
  const api = new NiceToolApi(config, mock({ tools: [{ tool: 'p/t', url: '/user/tools/p/t' }] }, 200, (url, init) => {
    assert.ok(url.startsWith('http://127.0.0.1:12345/api/tool-discovery/search?'));
    assert.equal((init?.headers as Record<string, string>).Authorization, 'Bearer internal-only');
  }));
  const result = await api.search('query');
  assert.equal(result.tools[0].url, base + '/user/tools/p/t');
  assert.ok(!JSON.stringify(result).includes('internal-only'));
});
