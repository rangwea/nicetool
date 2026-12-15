import {test} from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {publishedTool,toolSelectionStore,ToolViewerPanel,toolLinkClick} from '../src/tool-viewer.tsx';
globalThis.window={__NICETOOL_SEARCH_URL__:'https://nicetool.example.com/portal'} as unknown as Window & typeof globalThis;
const URL='https://nicetool.example.com/portal/user/tools/demo/order_query';

test('tool viewer accepts published production pages without rebasing onto localhost',()=>{
  assert.equal(publishedTool(URL),URL);
  for(const url of ['javascript:alert(1)',URL+'?token=secret',URL+'#token=secret',URL.replace('https://','https://user:secret@'),URL.replace('nicetool.example.com','preview.example.com'),'http://localhost:8000/user/tools/p/t',URL.replace('/user/tools/','/api/tools/'),URL.replace('/demo/','/%2fescape/'),URL.replace('/order_query','/t/extra')])assert.equal(publishedTool(url),undefined,url);
});

test('same-origin iframe uses browser cookies without credential-bearing URLs or headers',()=>{
  const selection={url:URL,title:'付款数据查询'};
  const props={useSelectedTool:(select:Function)=>select(selection),close:()=>{},origin:'https://nicetool.example.com'} as React.ComponentProps<typeof ToolViewerPanel>;
  const html=renderToStaticMarkup(<ToolViewerPanel {...props}/>);
  assert.match(html,/<iframe/);assert.ok(html.includes(`src="${URL}"`));assert.match(html,/刷新/);assert.match(html,/关闭工具面板/);
  assert.equal(html.includes('跨域'),false);assert.equal(html.includes('Authorization'),false);assert.equal(html.includes('token='),false);
  const local=renderToStaticMarkup(<ToolViewerPanel {...props} origin="http://localhost:8000"/>);
  assert.match(local,/跨域无法共享目标服务 Cookie/);assert.ok(local.includes(`src="${URL}"`));
  const invalid=renderToStaticMarkup(<ToolViewerPanel {...props} useSelectedTool={(select:Function)=>select({url:'javascript:alert(1)',title:'invalid'})}/>);
  assert.equal(invalid.includes('<iframe'),false);
});

test('selection is inert until explicitly selected and notifies mounted panels',()=>{
  const source=toolSelectionStore();let changed=0;
  const off=source.subscribe(()=>changed++);
  assert.equal(source.getSnapshot(),undefined);
  source.select({url:URL,title:'付款数据查询'});
  assert.equal(changed,1);assert.equal(source.getSnapshot()?.url,URL);
  off();source.select({url:URL,title:'另一工具'});assert.equal(changed,1);
});

test('only explicit unmodified tool-link clicks open the panel; other links keep native behavior',()=>{
  const previous=globalThis.Element;const opened:unknown[]=[];let prevented=0;
  class Target{closest(){return{getAttribute:()=>URL,hasAttribute:()=>false,textContent:'付款数据查询'};}}
  globalThis.Element=Target as unknown as typeof Element;
  const event={target:new Target(),button:0,preventDefault:()=>prevented++,stopPropagation:()=>{}};
  try{
    toolLinkClick(event as unknown as MouseEvent,value=>opened.push(value));
    assert.deepEqual(opened,[{url:URL,title:'付款数据查询'}]);assert.equal(prevented,1);
    toolLinkClick({...event,ctrlKey:true} as unknown as MouseEvent,value=>opened.push(value));
    toolLinkClick({...event,button:1} as unknown as MouseEvent,value=>opened.push(value));
    assert.equal(opened.length,1);assert.equal(prevented,1);
    class NewWindowTarget extends Target {closest(){return{getAttribute:()=>URL,hasAttribute:()=>true,textContent:'新窗口打开'};}}
    toolLinkClick({...event,target:new NewWindowTarget()} as unknown as MouseEvent,value=>opened.push(value));
    assert.equal(opened.length,1);assert.equal(prevented,1);
  }finally{globalThis.Element=previous;}
});

test('viewer follows the configured environment without accepting another origin',()=>{
  const base='http://localhost:8000';
  assert.equal(publishedTool(base+'/user/tools/demo/hello',base),base+'/user/tools/demo/hello');
  assert.equal(publishedTool(URL,base),undefined);
  const testBase='https://test.example/myapp';
  assert.equal(publishedTool(testBase+'/user/tools/demo/hello',testBase),testBase+'/user/tools/demo/hello');
});
