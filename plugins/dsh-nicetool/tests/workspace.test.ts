import {test} from 'node:test';
import assert from 'node:assert/strict';
import {promises as fs} from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {AuthoringWorkspace,bundledSkill} from '../src/workspace.ts';
import {registerPreview} from '../src/authoring.ts';
import {NiceToolApi,connection,type Fetcher} from '../src/api.ts';
import type {Context} from '@deepseek-ai/cordis';
import type {ToolDefinition} from '@deepseek-ai/dsh-tools';
const source=`"""
project: demo
name: hello
description: 本地预览示例
creator: test
created_at: 2026-11-24
updated_at: 2026-11-24
tags: 示例, 验证
"""
from nicegui import ui
def main():
    ui.label("你好 NiceTool")
if __name__ == "__main__":
    main()
    ui.run()
`;
async function fixture(run:(w:AuthoringWorkspace,root:string)=>Promise<void>) {
  const root=await fs.mkdtemp(path.join(os.tmpdir(),'nicetool-workspace-test-'));
  try {await run(new AuthoringWorkspace(root,bundledSkill),root);} finally {await fs.rm(root,{recursive:true,force:true});}
}
test('writes and reads drafts with optimistic revision protection',async()=>fixture(async w=>{
  const first=await w.write('tools/demo/hello.py',source);
  assert.equal((await w.read(first.path)).content,source);
  await assert.rejects(w.write(first.path,source+'\n'),/先读取/);
  const second=await w.write(first.path,source+'\n',first.sha256);
  assert.notEqual(second.sha256,first.sha256);
  await assert.rejects(w.write(first.path,source,first.sha256),/版本已变化/);
}));
test('workspace rejects traversal, host files and symlink escape',async()=>fixture(async(w,root)=>{
  for(const p of ['/etc/passwd','../escape.py','tools/demo/../../escape.py','tools/demo/.env','tools/demo/hello.py/child'])
    await assert.rejects(w.write(p,source));
  await fs.mkdir(path.join(root,'tools'));await fs.symlink(os.tmpdir(),path.join(root,'tools','linked'));
  await assert.rejects(w.write('tools/linked/escape.py',source),/符号链接/);
}));
test('packaged references expose real templates but not arbitrary scripts/files',async()=>fixture(async w=>{
  assert.match((await w.reference('references/simple-tool.py')).content,/def main/);
  assert.match((await w.reference('references/quality-gate.md')).content,/Metadata/);
  assert.match((await w.reference()).content,/NiceTool/);
  for(const p of ['../package.json','scripts/tool-cli.py','/etc/passwd']) await assert.rejects(w.reference(p));
}));
test('validator compiles only; invalid source yields diagnostics, no module execution',async()=>fixture(async(w,root)=>{
  const marker=path.join(root,'must-not-execute');
  await w.write('tools/demo/hello.py',source+`\nopen(${JSON.stringify(marker)},'w').write('bad')\n`);
  const result=await w.validate('tools/demo/hello.py');assert.equal(result.valid,true);
  await assert.rejects(fs.stat(marker));
  await w.write('tools/demo/bad.py','def main(:');
  assert.equal((await w.validate('tools/demo/bad.py')).valid,false);
}));
test('preview enforces validation and uploads exactly the saved snapshot',async()=>fixture(async w=>{
  const calls:RequestInit[]=[];
  const api=new NiceToolApi(connection('https://test.example/portal','secret'),(async(_url,init)=>{
    calls.push(init!);return new Response(JSON.stringify({url:'/client/tool/key',key:'key',log_url:'/api/tools/preview/log/key'}));
  }) as Fetcher);
  const tools:ToolDefinition[]=[];registerPreview({tools:{register:(t:ToolDefinition)=>tools.push(t)}} as unknown as Context,w,api);
  await w.write('tools/demo/bad.py','def main(:');
  const invalid=await tools[0].execute({path:'tools/demo/bad.py'},{signal:new AbortController().signal} as never) as {valid:boolean};
  assert.equal(invalid.valid,false);assert.equal(calls.length,0);
  await w.write('tools/demo/hello.py',source);
  const result=await tools[0].execute({path:'tools/demo/hello.py'},{signal:new AbortController().signal} as never) as {url:string};
  assert.equal(JSON.parse(String(calls[0].body)).content,source);
  assert.equal(result.url,'https://test.example/portal/client/tool/key');
}));
test('missing interpreter is unverified, never success',async()=>fixture(async(w,root)=>{
  await w.write('tools/demo/hello.py',source);
  await assert.rejects(new AuthoringWorkspace(root,bundledSkill,'/not-a-real-python').validate('tools/demo/hello.py'),/未完成/);
}));
