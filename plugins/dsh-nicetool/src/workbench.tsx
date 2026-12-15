import {localize} from './i18n.js';
import React,{useEffect,useRef,useState} from 'react';
import {PreviewActions} from './preview-actions.js';
import type {Context} from '@deepseek-ai/cordis';
import type {PropsRuntime,InjectFace,HostObservable} from '@deepseek-ai/dsh-client-ui-slots';
import type {} from '@deepseek-ai/dsh-client-ui-sidebar-right/client';
import type {} from '@deepseek-ai/dsh-client-ui-conversation/client';
import type {} from '@deepseek-ai/dsh-client-ui-session/client';
import type {ISessions} from '@deepseek-ai/dsh-api-session-controller/client';
import type {SessionId} from '@deepseek-ai/dsh-session/types';
import {deriveWorkbench,previewCurrent,stageText,type WorkbenchState} from './workbench-model.js';
import {safeHref} from './links.js';
const ID='@nicetool/dsh-plugin/workbench';const KIND='nicetoolWorkbench';
type Surface={hooks:{workbench:HostObservable<WorkbenchState>};open:()=>void;requestFix:()=>Promise<void>};
type StatusProps=PropsRuntime<'conversation.session.header.utilities'>&InjectFace<Surface>;
type PanelProps=PropsRuntime<'sidebar.right.pane.tab'>&InjectFace<Surface>;
export function CurrentToolStatus({useWorkbench,open}:StatusProps){
  const state=useWorkbench(s=>s);const d=state.current;
  if(!d)return <button onClick={open} type="button">{localize("NiceTool 工作台", "NiceTool workbench")}</button>;
  return <div aria-label={localize("当前工具状态", "Current tool status")} style={{display:'flex',alignItems:'center',gap:10,flexWrap:'wrap'}}>
    <strong style={{maxWidth:180,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{d.title}</strong>
    <span role="status" style={{fontSize:12,padding:'3px 9px',borderRadius:20,background:d.stage==='error'?'#fff0ed':'#eef6f0',color:d.stage==='error'?'#9d3022':'#276346'}}>{stageText[d.stage]}</span>
    <button type="button" onClick={open}>{localize("试用与调整", "Try and refine")}</button>
  </div>;
}
export function localRemotePreview(url:string,hostname:string):boolean {
  return ['localhost','127.0.0.1','[::1]'].includes(hostname)&&!['localhost','127.0.0.1','[::1]'].includes(new URL(url).hostname);
}
export function WorkbenchPanel({useWorkbench,requestFix}:PanelProps){
  const state=useWorkbench(s=>s);const d=state.current;
  const [tab,setTab]=useState('preview');const [refresh,setRefresh]=useState(0);const [error,setError]=useState('');const [tryInline,setTryInline]=useState(false);
  const last=useRef(d?.preview?.seq);
  useEffect(()=>{if(d?.preview?.seq!==last.current){setTab('preview');setTryInline(false);last.current=d?.preview?.seq;}},[d?.preview?.seq]);
  const url=previewCurrent(d)?safeHref(d?.preview?.url):undefined;
  const fix=()=>{setError('');void requestFix().catch(()=>setError(localize("未能提交修复请求，请在对话中重试。", "Could not submit a fix request. Retry in chat.")));};
  const newWindowPreferred=!!url&&typeof window!=='undefined'&&localRemotePreview(url,window.location.hostname);
  return <section aria-label={localize("NiceTool 编辑工作台", "NiceTool editor")} style={{height:'100%',display:'flex',flexDirection:'column',padding:16,gap:14,minHeight:420}}>
    {d?.stage==='error'&&<div role="alert" style={{display:'flex',alignItems:'center',gap:12,fontSize:13}}><span>{localize("工具需要修复", "Tool needs attention")}</span><button type="button" onClick={fix}>{localize("让 AI 修复", "Ask AI to fix")}</button></div>}
    {error&&<p role="alert">{error}</p>}
    <div style={{display:'flex',alignItems:'center',gap:12,flexWrap:'wrap',borderBottom:'1px solid #ddd',paddingBottom:8}}>
      <div role="tablist" aria-label={localize("工具工作区", "Tool workspace")} style={{display:'flex',gap:4}}>
        {[['preview',localize("预览", "Preview")],['description',localize("工具说明", "Tool details")],['history',localize("修改记录", "Change history")]].map(([key,label])=><button key={key} type="button" role="tab" aria-selected={tab===key} onClick={()=>setTab(key)} style={{padding:'6px 10px',borderRadius:7,background:tab===key?'#eaf1ff':'transparent',border:0,color:'inherit'}}>{label}</button>)}
      </div>
      {tab==='preview'&&url&&<div aria-label={localize("预览操作", "Preview actions")} style={{display:'flex',gap:12,alignItems:'center',marginLeft:'auto',fontSize:12}}>
        <span style={{opacity:.6}}>{localize("测试版", "Test version")}</span><PreviewActions url={url} refresh={()=>setRefresh(v=>v+1)}/>
      </div>}
    </div>
    {tab==='preview'&&<div role="tabpanel" style={{flex:1,display:'flex',flexDirection:'column',gap:10}}>
      {url?<>
        {newWindowPreferred&&!tryInline?<div style={{padding:20,background:'rgba(128,128,128,.06)',borderRadius:10,fontSize:13}}><p style={{margin:'0 0 12px'}}>{localize("本地工作台请通过右上方“新窗口打开”试用。", "On a local workbench, choose Open in new window to try the tool.")}</p><button type="button" onClick={()=>setTryInline(true)}>{localize("尝试内嵌预览", "Try embedded preview")}</button></div>:<iframe key={`${url}:${refresh}`} src={url} title={localize("NiceTool 工具预览", "NiceTool preview")} sandbox="allow-scripts allow-same-origin allow-forms allow-downloads allow-popups" style={{border:'1px solid #ddd',borderRadius:10,width:'100%',flex:1,minHeight:430,background:'white'}} />}
        </>:<div style={{padding:20,background:'rgba(128,128,128,.06)',borderRadius:10}}>{d?.preview?localize("更新完成后会显示最新预览。", "The latest preview will appear after the update."):d?localize("预览准备好后会出现在这里。", "Your preview will appear here when ready."):localize("在对话中描述需求，即可创建并试用工具。", "Describe what you need in chat to create and try a tool.")}</div>}
    </div>}
    {tab==='description'&&<div role="tabpanel"><h4>{localize("这个工具做什么", "What this tool does")}</h4><p>{d?.description||localize("AI 编写完成后，这里会展示工具用途。", "The tool description will appear after generation.")}</p><h4>{localize("如何继续编辑", "How to edit")}</h4><p>{localize("在对话中描述要增加、删除或调整的功能，AI 会修改并检查工具。你只需要在预览中确认效果。", "Describe what to add, remove or change. AI will edit and check the tool. Verify the result in the preview.")}</p></div>}
    {tab==='history'&&<div role="tabpanel"><ol>{d?.history.map(item=><li key={item.seq} style={{marginBottom:12}}>{item.summary}</li>)}</ol>{state.partial&&<p>{localize("当前只加载了部分会话历史。", "Only part of the session history is loaded.")}</p>}
      <details><summary>{localize("诊断详情", "Diagnostics")}</summary><p>{d?.validation?.diagnostics||localize("暂时没有检查信息。", "No check results yet.")}</p><pre style={{whiteSpace:'pre-wrap',maxHeight:240,overflow:'auto'}}>{d?.log||localize("尚未读取运行日志。", "No logs retrieved yet.")}</pre></details>
    </div>}
  </section>;
}
export function registerWorkbench(ctx:Context){
  // Host and Client declare different sessions services; this entry runs only in the browser.
  const sessions=ctx.get('sessions') as unknown as ISessions;
  ctx.effect(()=>ctx.sidebarRightTabs.register({id:ID,kind:KIND,title:()=> localize("NiceTool 工作台", "NiceTool workbench"),priority:'extension'}));
  const sources=new Map<SessionId,HostObservable<WorkbenchState>>();
  function source(id:SessionId):HostObservable<WorkbenchState>{
    let value=sources.get(id);if(value)return value;
    let signature='';let snapshot:WorkbenchState={partial:false};
    value={getSnapshot:()=>{
      const window=sessions.binding(id)?.eventSource.getSnapshot();
      const entries=window?.entries.filter(entry=>entry.type==='event'&&(entry.event.type==='tool/call'||entry.event.type==='tool/result'))||[];
      const key=entries.map(entry=>entry.event.seq).join(',')+':'+String(window?.hasMore);
      if(key!==signature){signature=key;snapshot=deriveWorkbench(entries,window?.hasMore);}
      return snapshot;
    },subscribe:listener=>sessions.binding(id)?.eventSource.subscribe(listener)||(()=>{})};
    sources.set(id,value);return value;
  }
  const inject=(id:SessionId):Surface=>({hooks:{workbench:source(id)},open:()=>ctx.sidebarRight.openTab(KIND),requestFix:async()=>{
    const d=source(id).getSnapshot().current;if(!d)return;
    const conversation=sessions.scope(id)?.get('conversation');
    if(!conversation)throw new Error(localize("会话不可用", "Session unavailable"));
    await conversation.send(localize(`请检查当前工具 ${d.path} 的校验结果和测试服预览日志，修复问题并更新测试预览，不要发布。`, `Review validation and preview logs for ${d.path}, fix the issue and update the test preview. Do not publish.`));
  }});
  ctx.slots.inject('conversation.session.header.utilities',()=>ctx.slots.register({name:'conversation.session.header.utilities',id:'nicetool-current',order:-15,inject},CurrentToolStatus));
  ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({name:'sidebar.right.pane.tab',key:ID,inject},WorkbenchPanel));
  ctx.effect(()=>()=>sources.clear());
}
