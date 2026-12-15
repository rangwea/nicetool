import type {ISessions} from '@deepseek-ai/dsh-api-session-controller/client';
import type {Context} from '@deepseek-ai/cordis';
import type {} from '@deepseek-ai/dsh-client-ui-workspace/client';
import {presetForMode,type ToolMode} from './modes.js';
export function centerLink(value:string|null):string|undefined {
  try {const url=new URL(value||'');const local=['localhost','127.0.0.1','[::1]'].includes(url.hostname);
    if((url.protocol!=='https:'&&!(local&&url.protocol==='http:'))||url.username||url.password||url.search||url.hash||!url.pathname.endsWith('/user/index'))return;
    return url.href;
  }catch{return;}
}
export function portalRequest(hash:string){
  if(!hash.startsWith('#nicetool?'))return;
  const params=new URLSearchParams(hash.slice(10));const mode=params.get('mode');const center=centerLink(params.get('center'));
  if((mode!=='search'&&mode!=='create')||!center)return;
  return {mode:mode as ToolMode,prompt:(params.get('prompt')||'').slice(0,2000),center};
}
export function savedCenter():string|undefined {
  if(typeof window==='undefined')return;
  try{return centerLink(window.sessionStorage.getItem('nicetool.center'));}catch{return;}
}
export function registerPortal(ctx:Context){
  ctx.effect(()=>{
    const launch=()=>{const request=portalRequest(window.location.hash);if(!request)return;
      // Remove the consumed fragment so refresh never repeats the launch.
      window.history.replaceState(null,'',window.location.pathname+window.location.search);
      try{window.sessionStorage.setItem('nicetool.center',request.center);}catch{/* Navigation still works without browser storage. */}
      ctx.uiWorkspace.startSession(undefined,{agentPreset:presetForMode[request.mode],prompt:request.prompt,whenDraftExists:'append'});
      if(request.mode==='search'&&ctx.sidebarRight.isExpanded())ctx.sidebarRight.toggleExpanded();
    };
    const sessions=ctx.get('sessions') as unknown as ISessions;
    const workspaces=ctx.get('workspaces') as unknown as {list:{getSnapshot:()=>{phase:string};subscribe:(listener:()=>void)=>()=>void}};
    const readyLaunch=()=>{if(sessions.list.getSnapshot().phase==='ready'&&workspaces.list.getSnapshot().phase==='ready')launch();};
    const offSessions=sessions.list.subscribe(readyLaunch);const offWorkspaces=workspaces.list.subscribe(readyLaunch);
    readyLaunch();window.addEventListener('hashchange',readyLaunch);
    return ()=>{offSessions();offWorkspaces();window.removeEventListener('hashchange',readyLaunch);};
  });
}
