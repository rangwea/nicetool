import {test} from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {ModeSwitch,modeForPreset,presetForMode,registerModes} from '../src/modes.tsx';
test('mode follows Host preset, never local optimistic state',()=>{
  assert.equal(modeForPreset('nicetool'),'search');assert.equal(modeForPreset('nicetool-create'),'create');assert.equal(modeForPreset('standard'),undefined);
  const html=renderToStaticMarkup(<ModeSwitch {...{useProjection:()=> 'nicetool',useInput:(selector:Function)=>selector({draft:'需求',phase:'plain'}),switchMode:()=>{}} as unknown as React.ComponentProps<typeof ModeSwitch>}/>);
  assert.match(html,/aria-pressed="true"[^>]*>查找工具/);assert.match(html,/创建工具/);
});
test('switch creates correct preset with unsent draft and preserves existing target draft',()=>{
  let change:Function|undefined;const calls:unknown[]=[];
  registerModes({slots:{inject:(_:string,fn:Function)=>fn(),register:(row:{inject:Function})=>{change=row.inject().switchMode;}},uiWorkspace:{startSession:(...args:unknown[])=>calls.push(args)}} as never);
  change!('create','查不到的需求');
  assert.deepEqual(calls,[[undefined,{agentPreset:presetForMode.create,prompt:'查不到的需求',whenDraftExists:'append'}]]);
});
