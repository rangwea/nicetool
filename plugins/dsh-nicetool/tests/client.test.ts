import { test } from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import type { ToolCallViewProps } from '@deepseek-ai/dsh-client-ui-tool/client';
import { NiceToolCard, safeHref } from '../src/client.tsx';
function render(value: unknown, isError = false) {
  const props = {phase:'result',block:{content:[{type:'text',text:JSON.stringify(value)}],isError}} as unknown as ToolCallViewProps;
  return renderToStaticMarkup(React.createElement(NiceToolCard,props));
}
test('search replay produces useful cards without network calls', () => {
  const html = render({kind:'nicetool.search',tools:[{tool:'p/t',title:'付款数据查询',summary:'查履约单',url:'https://prod.example/portal/user/tools/p/t',capability_status:'current'}],total:12,next_offset:10});
  assert.match(html,/付款数据查询/); assert.match(html,/noopener noreferrer/); assert.match(html,/更多可选工具/);
});
test('capability card displays restrictions and stale warning', () => {
  const html = render({kind:'nicetool.capability',capability_status:'stale',capability:{limitations:['仅旧流程']}});
  assert.match(html,/仅旧流程/);assert.match(html,/暂不能确认/);
});
test('preview replay exposes links, not auto-executing iframe', () => {
  const html=render({kind:'nicetool.preview',url:'https://test.example/preview',log_url:'https://test.example/log',message:'尚未验证'});
  assert.match(html,/打开预览/);assert.match(html,/试用版本已准备好/);assert.ok(!html.includes('<iframe'));
});
test('untrusted result text is escaped and executable links discarded', () => {
  assert.equal(safeHref('javascript:alert(1)'),undefined);
  const html=render({kind:'nicetool.search',tools:[{title:'<script>alert(1)</script>',summary:'<img onerror=x>',url:'javascript:alert(1)'}]});
  assert.ok(!html.includes('<script>'));assert.ok(!html.includes('<img'));assert.ok(!html.includes('href='));
});
test('empty and failed calls have explicit states', () => {
  assert.match(render({kind:'nicetool.search',tools:[],total:0}),/没有找到合适候选/);
  assert.match(render({message:'fail'},true),/这一步未完成/);
});
test('authoring cards show saved files, validation failures and readable logs',()=>{
  assert.match(render({kind:'nicetool.file',path:'tools/demo/hello/index.html',sha256:'abc',message:'草稿已保存'}),/修改已保存/);
  assert.match(render({kind:'nicetool.validation',valid:false,diagnostics:'缺少 main'}),/检查未通过/);
  assert.match(render({kind:'nicetool.reference',path:'SKILL.md',content:'NiceTool reference'}),/已查阅编写规范/);
  assert.match(render({kind:'nicetool.log',key:'abc',content:'INFO rendered'}),/INFO rendered/);
});
test('empty search offers explicit creation handoff without auto sending',()=>{
  const props={phase:'result',block:{content:[{type:'text',text:JSON.stringify({kind:'nicetool.search',query:'缺失需求',tools:[]})}]},createFromQuery:()=>assert.fail('render must not create')} as unknown as React.ComponentProps<typeof NiceToolCard>;
  assert.match(renderToStaticMarkup(React.createElement(NiceToolCard,props)),/根据这个需求创建工具/);
});

test('local tool links remain clickable for local Web deployments',()=>{
  assert.equal(safeHref('http://localhost:8000/user/tools/demo/hello'),'http://localhost:8000/user/tools/demo/hello');
  assert.equal(safeHref('http://remote.example/user/tools/demo/hello'),undefined);
});
