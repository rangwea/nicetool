import {test} from 'node:test';
import assert from 'node:assert/strict';
import {centerLink,portalRequest} from '../src/portal.ts';
test('portal carries an unsent request and a credential-free return link',()=>{
 const hash='#nicetool?'+new URLSearchParams({mode:'search',prompt:'快付单号查履约单号',center:'http://localhost:8000/user/index'});
 assert.deepEqual(portalRequest(hash),{mode:'search',prompt:'快付单号查履约单号',center:'http://localhost:8000/user/index'});
 assert.equal(portalRequest('#nicetool?mode=publish'),undefined);
 assert.equal(centerLink('javascript:alert(1)'),undefined);
 assert.equal(centerLink('https://token@example.com/user/index'),undefined);
 assert.equal(centerLink('https://example.com/user/index?token=secret'),undefined);
});
test('portal waits for both catalogs before consuming the launch request',async()=>{
 const {registerPortal}=await import('../src/portal.ts');
 const previous=globalThis.window;let sessionPhase='loading',workspacePhase='loading';const listeners:Function[]=[];const launches:unknown[]=[];
 const hash='#nicetool?'+new URLSearchParams({mode:'create',prompt:'问好',center:'http://localhost:8000/user/index'});
 const location={hash,pathname:'/',search:''};
 globalThis.window={location,history:{replaceState:()=>{location.hash='';}},sessionStorage:{setItem:()=>{}},addEventListener:()=>{},removeEventListener:()=>{}} as unknown as Window & typeof globalThis;
 let dispose:Function|undefined;
 const source=(phase:()=>string)=>({getSnapshot:()=>({phase:phase()}),subscribe:(fn:Function)=>{listeners.push(fn);return()=>{};}});
 try {
  registerPortal({effect:(fn:Function)=>{dispose=fn();},get:(name:string)=>({list:source(()=>name==='sessions'?sessionPhase:workspacePhase)}),uiWorkspace:{startSession:(...args:unknown[])=>launches.push(args)},sidebarRight:{isExpanded:()=>false}} as never);
  assert.equal(launches.length,0);assert.equal(location.hash,hash);
  sessionPhase='ready';listeners.forEach(fn=>fn());assert.equal(launches.length,0);
  workspacePhase='ready';listeners.forEach(fn=>fn());assert.equal(launches.length,1);assert.equal(location.hash,'');
  listeners.forEach(fn=>fn());assert.equal(launches.length,1);
 }finally{dispose?.();globalThis.window=previous;}
});
