import {test} from 'node:test';
import assert from 'node:assert/strict';
import {promises as fs} from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {AuthoringWorkspace,bundledSkill} from '../src/workspace.ts';
import {registerAuthoring,registerPreview} from '../src/authoring.ts';
import {NiceToolApi,connection,type Fetcher} from '../src/api.ts';
import type {Context} from '@deepseek-ai/cordis';
import type {ToolDefinition} from '@deepseek-ai/dsh-tools';
const source='from fastapi import FastAPI\napp = FastAPI()';
const html='<html><head></head></html>';
async function fixture(run:(w:AuthoringWorkspace,root:string)=>Promise<void>) {
  const root=await fs.mkdtemp(path.join(os.tmpdir(),'nicetool-workspace-test-'));
  const workspace=new AuthoringWorkspace(root,bundledSkill);
  try {
    for(const n of ['hello','bad'])await workspace.write('tools/demo/'+n+'/index.html',html);
    await run(workspace,root);
  } finally {await fs.rm(root,{recursive:true,force:true});}
}
test('writes and reads drafts with optimistic revision protection',async()=>fixture(async w=>{
  const first=await w.write('tools/demo/hello/server.py',source);
  assert.equal((await w.read(first.path)).content,source);
  await assert.rejects(w.write(first.path,source+'\n'),/先读取/);
  const second=await w.write(first.path,source+'\n',first.sha256);
  assert.notEqual(second.sha256,first.sha256);
  await assert.rejects(w.write(first.path,source,first.sha256),/版本已变化/);
}));
test('workspace rejects traversal, host files and symlink escape',async()=>fixture(async(w,root)=>{
  for(const p of ['/etc/passwd','../escape.py','tools/demo/../../escape.py','tools/demo/.env','tools/demo/hello/server.py/child'])
    await assert.rejects(w.write(p,source));
  await fs.symlink(os.tmpdir(),path.join(root,'tools','linked'));
  await assert.rejects(w.write('tools/linked/escape/server.py',source),/符号链接/);
}));
test('packaged references expose real templates but not arbitrary scripts/files',async()=>fixture(async w=>{
  assert.match((await w.reference('references/web/server.py')).content,/app = FastAPI/);
  assert.match((await w.reference('references/quality-gate.md')).content,/Metadata/);
  assert.match((await w.reference()).content,/NiceTool/);
  for(const p of ['../package.json','scripts/tool-cli.py','/etc/passwd']) await assert.rejects(w.reference(p));
}));
test('validator compiles only; invalid source yields diagnostics, no module execution',async()=>fixture(async(w,root)=>{
  const marker=path.join(root,'must-not-execute');
  await w.write('tools/demo/hello/server.py',source+`\nopen(${JSON.stringify(marker)},'w').write('bad')\n`);
  const result=await w.validate('tools/demo/hello/server.py');assert.equal(result.valid,true);
  await assert.rejects(fs.stat(marker));
  await w.write('tools/demo/bad/server.py','def main(:');
  assert.equal((await w.validate('tools/demo/bad/server.py')).valid,false);
}));
test('preview enforces validation and uploads exactly the saved snapshot',async()=>fixture(async w=>{
  const calls:RequestInit[]=[];
  const api=new NiceToolApi(connection('https://test.example/portal','secret'),(async(_url,init)=>{
    calls.push(init!);return new Response(JSON.stringify({url:'/client/tool/key',key:'key',log_url:'/api/tools/preview/log/key'}));
  }) as Fetcher);
  const tools:ToolDefinition[]=[];registerPreview({tools:{register:(t:ToolDefinition)=>tools.push(t)}} as unknown as Context,w,api);
  await w.write('tools/demo/bad/server.py','def main(:');
  const invalid=await tools[0].execute({path:'tools/demo/bad/server.py'},{signal:new AbortController().signal} as never) as {valid:boolean};
  assert.equal(invalid.valid,false);assert.equal(calls.length,0);
  await w.write('tools/demo/hello/server.py',source);
  const result=await tools[0].execute({path:'tools/demo/hello/server.py'},{signal:new AbortController().signal} as never) as {url:string};
  assert.deepEqual(JSON.parse(JSON.parse(String(calls[0].body)).content),{'server.py':source,'index.html':html});
  assert.equal(result.url,'https://test.example/portal/client/tool/key');
}));
test('missing interpreter is unverified, never success',async()=>fixture(async(w,root)=>{
  await w.write('tools/demo/hello/server.py',source);
  await assert.rejects(new AuthoringWorkspace(root,bundledSkill,'/not-a-real-python').validate('tools/demo/hello/server.py'),/未完成/);
}));
test('only completed valid edits upload one snapshot, including later single-file fixes',async()=>fixture(async w=>{
  const calls:string[]=[];
  const api=new NiceToolApi(connection('https://test.example','secret'),(async(_url,init)=>{
    calls.push(JSON.parse(String(init?.body)).content);
    return new Response(JSON.stringify({url:'/client/tool/key',key:'key'}));
  }) as Fetcher);
  const tools:ToolDefinition[]=[];
  registerAuthoring({tools:{register:(t:ToolDefinition)=>tools.push(t)}} as unknown as Context,w,api);
  const tool=tools.find(t=>t.name==='nicetool_write_file')!;
  const write=(args:Record<string,unknown>)=>tool.execute(args,{signal:new AbortController().signal} as never) as Promise<any>;
  const path='tools/demo/hello/server.py';
  const incomplete=await write({path:'tools/demo/new/index.html',content:html});
  assert.equal(incomplete.valid,false);
  const first=await write({path,content:source,more_changes:true});
  assert.equal(calls.length,0);
  const page=await w.read('tools/demo/hello/index.html');
  const updated=html+'\n';
  assert.equal((await write({path:page.path,content:updated,expected_sha256:page.sha256})).kind,'nicetool.preview');
  assert.deepEqual(calls.map(c=>JSON.parse(c)),[{'index.html':updated,'server.py':source}]);
  const bad=await write({path,content:'def (',expected_sha256:first.sha256});
  assert.equal(bad.valid,false);
  const local=await write({path,content:source,expected_sha256:bad.file_sha256,local_only:true});
  assert.equal(local.valid,true);
  assert.equal(calls.length,1);
  await write({path,content:source+'\n',expected_sha256:local.file_sha256});
  assert.equal(calls.length,2);
}));
