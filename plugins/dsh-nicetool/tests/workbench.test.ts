import {test} from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {deriveWorkbench,previewCurrent} from '../src/workbench-model.ts';
import {WorkbenchPanel,CurrentToolStatus} from '../src/workbench.tsx';
let seq=0;
function call(id:string,name:string,args:unknown){return {type:'event',event:{type:'tool/call',seq:++seq,data:{callId:id,name,arguments:JSON.stringify(args)}}};}
function result(id:string,value:unknown,isError=false){return {type:'event',event:{type:'tool/result',seq:++seq,data:{message:{source:{callId:id},isError,content:[{type:'text',text:JSON.stringify(value)}]}}}};}
const path='tools/demo/hello.py';
function history(){return [call('write','nicetool_write_file',{path,content:'description: 输入姓名后问好\nui.page_title("问好工具")'}),result('write',{kind:'nicetool.file',path,sha256:'v1',change_summary:'增加姓名输入和问好按钮'}),call('check','nicetool_validate',{path}),result('check',{kind:'nicetool.validation',path,sha256:'v1',valid:true,diagnostics:'checked'}),call('preview','nicetool_preview',{path}),result('preview',{kind:'nicetool.preview',path,sha256:'v1',url:'https://test.example/client/tool/key',key:'key'})];}
test('replay reconstructs current tool, version, status and modification history without API calls',()=>{
  const events=history();const first=deriveWorkbench(events);const replay=deriveWorkbench([...events].reverse());
  assert.deepEqual(first,replay);assert.equal(first.current?.title,'问好工具');assert.equal(first.current?.stage,'ready');assert.equal(previewCurrent(first.current),true);
  assert.equal(first.current?.history[0].summary,'增加姓名输入和问好按钮');
});
test('new modifications invalidate old preview; late previous validation and logs cannot certify new source',()=>{
  const events=history();events.push(call('write2','nicetool_write_file',{path}),result('write2',{kind:'nicetool.file',path,sha256:'v2'}));
  events.push(result('check',{kind:'nicetool.validation',path,sha256:'v1',valid:true}));
  events.push(result('log',{kind:'nicetool.log',key:'key',content:'old logs'}));
  const state=deriveWorkbench(events);assert.equal(previewCurrent(state.current),false);assert.equal(state.current?.validation,undefined);assert.equal(state.current?.log,undefined);
});
test('processing and failures use honest user-facing states',()=>{
  const events=history();events.push(call('check2','nicetool_validate',{path}));
  assert.equal(deriveWorkbench(events).current?.stage,'checking');
  events.push(result('check2',{kind:'nicetool.validation',path,sha256:'v1',valid:false,diagnostics:'syntax error'}));
  assert.equal(deriveWorkbench(events).current?.stage,'error');assert.equal(previewCurrent(deriveWorkbench(events).current),false);
});
test('sessions and tools do not share mutable state; new tools do not inherit earlier preview',()=>{
  const events=history();const other='tools/demo/second.py';events.push(call('second','nicetool_write_file',{path:other}),result('second',{kind:'nicetool.file',path:other,sha256:'v3'}));
  assert.equal(deriveWorkbench(events).current?.preview,undefined);assert.equal(deriveWorkbench([]).current,undefined);
  assert.equal(deriveWorkbench(history()).current?.path,path);
});
test('panel is for conversational editing: preview, explanation, history; no source editor',()=>{
  const state=deriveWorkbench(history());
  const props={useWorkbench:(selector:Function)=>selector(state),requestFix:async()=>{}} as unknown as Parameters<typeof WorkbenchPanel>[0];
  const html=renderToStaticMarkup(React.createElement(WorkbenchPanel,props));
  assert.match(html,/预览/);assert.match(html,/工具说明/);assert.match(html,/修改记录/);assert.match(html,/<iframe/);
  assert.ok(!html.includes('<textarea'));assert.ok(!html.includes('contenteditable'));assert.ok(!html.includes('ui.page_title'));
  const status=renderToStaticMarkup(React.createElement(CurrentToolStatus,{useWorkbench:(selector:Function)=>selector(state),open:()=>{}} as unknown as Parameters<typeof CurrentToolStatus>[0]));
  assert.match(status,/问好工具/);assert.match(status,/可试用/);assert.ok(!status.includes('sha256'));
});
test('local-to-enterprise previews offer first-party window rather than silently embedding SSO',async()=>{
  const {localRemotePreview}=await import('../src/workbench.tsx');
  assert.equal(localRemotePreview('https://preview.example.com/preview','localhost'),true);
  assert.equal(localRemotePreview('https://preview.example.com/preview','preview.example.com'),false);
});
test('failed editing exposes a repair action without showing raw diagnostics by default',()=>{
  const state=deriveWorkbench(history());state.current!.stage='error';state.current!.validation={valid:false,sha256:'v1',diagnostics:'internal source traceback'};
  const props={useWorkbench:(select:Function)=>select(state),requestFix:async()=>{}} as unknown as Parameters<typeof WorkbenchPanel>[0];
  const html=renderToStaticMarkup(React.createElement(WorkbenchPanel,props));
  assert.match(html,/让 AI 修复/);assert.ok(!html.includes('internal source traceback'));assert.ok(!html.includes('<iframe'));
});
