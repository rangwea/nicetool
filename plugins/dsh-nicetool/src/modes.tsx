import {localize} from './i18n.js';
import React,{useEffect} from 'react';
import {savedCenter} from './portal.js';
import type {Context} from '@deepseek-ai/cordis';
import type {PropsRuntime,InjectFace} from '@deepseek-ai/dsh-client-ui-slots';
import type {} from '@deepseek-ai/dsh-client-ui-conversation/client';
import type {} from '@deepseek-ai/dsh-client-ui-workspace/client';
import type {} from '@deepseek-ai/dsh-agent-preset-registry/types';
export type ToolMode='search'|'create';
export const presetForMode={search:'nicetool',create:'nicetool-create'} as const;
export function modeForPreset(preset:unknown):ToolMode|undefined {
  return preset==='nicetool'?'search':preset==='nicetool-create'?'create':undefined;
}
type ModeFace={switchMode:(mode:ToolMode,prompt?:string)=>void;hidePreview?:()=>void};
type ModeProps=PropsRuntime<'conversation.input.dock'>&InjectFace<ModeFace>;
export function ModeSwitch({useProjection,useInput,switchMode,hidePreview}:ModeProps){
  const mode=modeForPreset(useProjection('agentPreset'));
  const draft=useInput(s=>s.draft);const phase=useInput(s=>s.phase);
  useEffect(()=>{if(mode==='search')hidePreview?.();},[mode,hidePreview]);
  if(!mode)return null;
  return <div aria-label={localize("工具模式", "Tool mode")} style={{display:'flex',gap:4,padding:'4px 12px',fontSize:12,boxSizing:'border-box',width:'calc(100% - 2 * var(--dsh-composer-side-clearance, 16px))',maxWidth:'var(--dsh-composer-card-max-width, 960px)',margin:'0 auto'}}>
    {(['search','create'] as const).map(key=><button type="button" key={key} aria-pressed={mode===key} disabled={phase!=='plain'} onClick={()=>{if(mode!==key)switchMode(key,draft);}} style={{padding:'5px 12px',border:0,borderRadius:8,background:mode===key?'#eaf1ff':'transparent',color:'inherit',cursor:'pointer'}}>{key==='search'?localize("查找工具", "Find tools"):localize("创建工具", "Create tool")}</button>)}
    {savedCenter()&&<a href={savedCenter()} style={{marginLeft:'auto',alignSelf:'center',color:'inherit'}}>{localize("返回工具中心", "Back to marketplace")}</a>}
  </div>;
}
export function registerModes(ctx:Context){
  ctx.slots.inject('conversation.input.dock',()=>ctx.slots.register({name:'conversation.input.dock',id:'nicetool-modes',order:-20,inject:()=>({hidePreview:()=>{if(ctx.sidebarRight.isExpanded())ctx.sidebarRight.toggleExpanded();},switchMode:(mode:ToolMode,prompt?:string)=>ctx.uiWorkspace.startSession(undefined,{agentPreset:presetForMode[mode],prompt,whenDraftExists:'append'})})},ModeSwitch));
}
