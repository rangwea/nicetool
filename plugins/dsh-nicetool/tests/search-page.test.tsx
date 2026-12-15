import {test} from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {registerSearchPortal,searchHistory,searchPagePath,SearchSidebar} from '../src/search-page.tsx';
import type {SessionListState} from '@deepseek-ai/dsh-api-session-controller/client';

const snapshot={phase:'ready',ids:['a','b','blank','child'],byId:{a:{id:'a',title:'快付查询',displayTitle:'快付查询',updatedAt:1},b:{id:'b',title:'导出明细',displayTitle:'导出明细',updatedAt:2},blank:{id:'blank',blank:true},child:{id:'child',parentId:'a'}}} as unknown as SessionListState;
test('search surface is scoped and sidebar contains only conversation navigation',()=>{
  assert.equal(searchPagePath('/portal/tool-search/'),true);
  assert.equal(searchPagePath('/ai/'),false);
  assert.equal(searchPagePath('/my-tool-search/'),false);
  assert.deepEqual(searchHistory(snapshot).map(row=>row.id),['b','a']);
  const html=renderToStaticMarkup(<SearchSidebar catalog={{getSnapshot:()=>snapshot,subscribe:()=>()=>{}}} start={()=>{}} open={()=>{}} center="/user/index"/>);
  assert.match(html,/新建对话/);assert.match(html,/快付查询/);assert.match(html,/返回工具中心/);
  for(const label of ['插件','自动化','更多','创建工具','工作区','权限','模式'])assert.equal(html.includes(label),false);
});

test('search portal pins default workspace and standard preset without sending the draft',async()=>{
  const previous=globalThis.window;
  const location={hash:'#nicetool?'+new URLSearchParams({mode:'search',prompt:'快付单查履约单',center:'http://localhost:8000/user/index'}),pathname:'/tool-search/',search:''};
  const launches:unknown[]=[];const listeners:Function[]=[];let dispose:Function|undefined;
  globalThis.window={location,history:{replaceState:()=>{location.hash='';}},addEventListener:()=>{},removeEventListener:()=>{}} as unknown as Window & typeof globalThis;
  const source=(value:unknown)=>({getSnapshot:()=>value,subscribe:(listener:Function)=>{listeners.push(listener);return()=>{};}});
  try {
    registerSearchPortal({get:(name:string)=>name==='sessions'?{list:source({phase:'ready'})}:{list:source({phase:'ready',items:[]}),initializeDefault:async()=>({workspaceId:'private-default'})},effect:(fn:Function)=>{dispose=fn();},uiWorkspace:{startSession:(...args:unknown[])=>launches.push(args)}} as never);
    await new Promise(resolve=>setImmediate(resolve));
    assert.deepEqual(launches,[['private-default',{agentPreset:'standard',prompt:'快付单查履约单',whenDraftExists:'append'}]]);
    assert.equal(location.hash,'');listeners.forEach(fn=>fn());assert.equal(launches.length,1);
  }finally{dispose?.();globalThis.window=previous;}
});

test('search page cannot be launched into creation by a fragment',()=>{
  const previous=globalThis.window;let dispose:Function|undefined;
  const location={hash:'#nicetool?'+new URLSearchParams({mode:'create',prompt:'新建工具',center:'http://localhost:8000/user/index'})};
  globalThis.window={location,addEventListener:()=>{},removeEventListener:()=>{}} as unknown as Window & typeof globalThis;
  try{
    registerSearchPortal({get:()=>({list:{getSnapshot:()=>({phase:'ready',items:[]}),subscribe:()=>()=>{}}}),effect:(fn:Function)=>{dispose=fn();},uiWorkspace:{startSession:()=>{assert.fail('creation must not launch');}}} as never);
  }finally{dispose?.();globalThis.window=previous;}
});

test('search composer uses dsh draft state and presents no editor configuration',async()=>{
  const {SearchComposer}=await import('../src/search-page.tsx');
  const props={useInput:(select:(v:unknown)=>unknown)=>select({phase:'plain',draft:'查询需求'}),useSession:(select:(v:unknown)=>unknown)=>select({running:false}),useAccess:()=>true,inputActions:{setDraft:()=>{},persistDraft:()=>{},submit:()=>{}},cancel:async()=>{}};
  const html=renderToStaticMarkup(<SearchComposer {...props as unknown as React.ComponentProps<typeof SearchComposer>}/>);
  assert.match(html,/描述工具需求/);assert.match(html,/发送需求/);
  assert.equal(html.includes('工作区'),false);assert.equal(html.includes('选择模型'),false);
  const blocked=renderToStaticMarkup(<SearchComposer {...{...props,blocked:{reason:'管理员尚未配置模型'}} as unknown as React.ComponentProps<typeof SearchComposer>}/>);
  assert.match(blocked,/管理员尚未配置模型/);assert.match(blocked,/disabled/);
  const running=renderToStaticMarkup(<SearchComposer {...{...props,useSession:(select:(v:unknown)=>unknown)=>select({running:true})} as unknown as React.ComponentProps<typeof SearchComposer>}/>);
  assert.match(running,/>停止</);
});

test('sidebar obeys collapsed drawer state and offers one in-drawer close action',()=>{
  const props={catalog:{getSnapshot:()=>snapshot,subscribe:()=>()=>{}},start:()=>{},open:()=>{},center:'/user/index',close:()=>{}};
  assert.equal(renderToStaticMarkup(<SearchSidebar {...props} collapsed drawer/>),'');
  const drawer=renderToStaticMarkup(<SearchSidebar {...props} collapsed={false} drawer/>);
  assert.match(drawer,/role="dialog"/);assert.match(drawer,/aria-modal="true"/);
  assert.equal((drawer.match(/aria-label="收起会话列表"/g)||[]).length,1);
  const desktop=renderToStaticMarkup(<SearchSidebar {...props} collapsed={false} drawer={false}/>);
  assert.equal(desktop.includes('收起会话列表'),false);
});

test('image-only search shows thumbnails, removal and gates pending/failed uploads',async()=>{
  const {SearchComposer}=await import('../src/search-page.tsx');
  const props={useInput:(select:Function)=>select({phase:'plain',draft:'',attachmentIds:['picture']}),useSession:(select:Function)=>select({running:false}),useAccess:()=>true,inputActions:{submit:()=>{}},cancel:async()=>{},addFiles:()=>null,removeAttachment:()=>{},resolveDraftAttachments:()=>[{id:'picture',kind:'image',file:{name:'screenshot.png'},previewUrl:'blob:local-test'}],useFileUploads:(select:Function)=>select({picture:{status:'ready'}})};
  const html=renderToStaticMarkup(<SearchComposer {...props as unknown as React.ComponentProps<typeof SearchComposer>}/>);
  assert.match(html,/alt="screenshot.png"/);assert.match(html,/移除图片 screenshot.png/);assert.match(html,/accept="image\/png,image\/jpeg,image\/webp,image\/gif"/);
  assert.match(html,/aria-label="发送需求">/);
  for(const status of ['uploading','error']){
    const blocked=renderToStaticMarkup(<SearchComposer {...{...props,useFileUploads:(select:Function)=>select({picture:{status}})} as unknown as React.ComponentProps<typeof SearchComposer>}/>);
    assert.match(blocked,/aria-label="发送需求" disabled=""/);
  }
});

test('image intake enforces formats and combined upload budgets',async()=>{
  const {imageIntakeError}=await import('../src/search-page.tsx');
  const file=(type:string,size:number)=>({type,size} as File);
  assert.equal(imageIntakeError([file('image/png',100)]),null);
  assert.match(imageIntakeError([file('text/html',100)])!,/PNG/);
  assert.match(imageIntakeError([file('image/jpeg',11*1024*1024)])!,/10 MB/);
  assert.match(imageIntakeError(Array(7).fill(file('image/png',10)))!,/6 张/);
  assert.match(imageIntakeError([file('image/png',7*1024*1024)],[{file:file('image/png',6*1024*1024)}])!,/12 MB/);
});
