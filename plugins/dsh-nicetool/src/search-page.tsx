import {localize} from './i18n.js';
/** Dedicated search surface. The ordinary authoring workbench is unaffected. */
import React, {useEffect,useRef,useState,useSyncExternalStore} from 'react';
import type {Context} from '@deepseek-ai/cordis';
import type {ISessions, SessionListState} from '@deepseek-ai/dsh-api-session-controller/client';
import type {ComposerBarInjected} from '@deepseek-ai/dsh-client-ui-conversation/client';
import type {} from '@deepseek-ai/dsh-client-ui-workspace/client';
import type {PropsRuntime,InjectFace} from '@deepseek-ai/dsh-client-ui-slots';
import {portalRequest} from './portal.js';
import {registerToolViewer} from './tool-viewer.js';

declare module '@deepseek-ai/dsh-client-ui-slots' {
  interface SlotMap {sidebar:{kind:'single';scope:'root'};'shell.leading':{kind:'single';scope:'root'}}
}

type Store<T> = {getSnapshot:()=>T; subscribe:(listener:()=>void)=>()=>void};
type Workspaces = {
  list: Store<{phase:string; items:readonly {workspaceId:string; path:string}[]}>;
  initializeDefault:()=>Promise<{workspaceId:string}|undefined>;
};
type SidebarProps = {catalog:Store<SessionListState>; start:()=>void; open:(id:SessionListState["ids"][number])=>void; center:string;collapsed?:boolean;drawer?:boolean;close?:()=>void};
export const searchPagePath=(path:string)=>/\/tool-search(?:\/|$)/.test(path);
export function searchHistory(snapshot:SessionListState) {
  return snapshot.ids.map(id=>snapshot.byId[id]).filter(row=>!row.parentId && !row.blank)
    .sort((a,b)=>b.updatedAt-a.updatedAt);
}
const styles=`
html[data-nicetool-search] div:has(> [data-slot="conversation.hero.workspace"]),
html[data-nicetool-search] span:has(> [data-slot="conversation.hero.brand.mark"]) + span,
html[data-nicetool-search] [data-slot="conversation.hero.workspace"],
html[data-nicetool-search] [data-slot="conversation.hero.agentPreset"],
html[data-nicetool-search] [data-slot="conversation.hero.options"],
html[data-nicetool-search] [data-slot="conversation.input.permission"],
html[data-nicetool-search] [data-slot="conversation.input.plan"],
html[data-nicetool-search] [data-slot="conversation.input.dock"],
html[data-nicetool-search] [data-slot="conversation.input.left"],
html[data-nicetool-search] [data-slot="conversation.input.right"],
html[data-nicetool-search] [data-slot="conversation.input.activity"],
html[data-nicetool-search]:not([data-nicetool-tool-open]) [data-slot="rightbar"],
html[data-nicetool-search] [data-composer-dock],
html[data-nicetool-search] [data-dockkit-add-tab],
html[data-nicetool-search] [data-dockkit-split-button],
html[data-nicetool-search] [data-shell-leading] {display:none!important}
html[data-nicetool-search] span:has(> [data-slot="conversation.hero.brand.mark"]) {width:auto!important;height:auto!important}
.nicetool-search-composer {border:1px solid color-mix(in srgb,currentColor 12%,transparent);border-radius:22px;padding:18px;background:Canvas;box-shadow:0 5px 30px #1f3b6010;box-sizing:border-box;width:100%}
.nicetool-search-images {display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.nicetool-search-image {position:relative;display:flex;align-items:center;gap:6px;padding:6px;border:1px solid #8883;border-radius:10px;max-width:220px;font-size:12px}
.nicetool-search-image img {width:52px;height:52px;object-fit:cover;border-radius:6px}
.nicetool-search-image span {max-width:100px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nicetool-search-composer footer .nicetool-attach,.nicetool-search-composer .nicetool-search-image button {border:1px solid #8883;background:transparent;color:inherit;border-radius:8px;padding:6px 9px;cursor:pointer}
.nicetool-search-composer textarea {width:100%;min-height:64px;max-height:180px;resize:vertical;font:inherit;font-size:15px;color:inherit;background:transparent;border:0;outline:none;box-sizing:border-box;line-height:1.6}
.nicetool-search-composer textarea::placeholder {opacity:.55}
.nicetool-search-composer footer {display:flex;justify-content:space-between;align-items:center;gap:12px}
.nicetool-search-composer small {font-size:12px;opacity:.45}
.nicetool-search-composer button {border:0;border-radius:20px;padding:9px 17px;background:#426bdc;color:white;font:inherit;cursor:pointer}
.nicetool-search-composer button:disabled {opacity:.35;cursor:default}
.nicetool-search-composer [role="alert"] {font-size:13px;color:#b54737;margin:8px 0}
.nicetool-search-sidebar {height:100%;min-height:0;display:flex;flex-direction:column;padding:24px 14px;box-sizing:border-box;gap:24px;background:color-mix(in srgb,Canvas 97%,#5176ac 3%);color:inherit;overflow:hidden}
.nicetool-search-sidebar .sidebar-heading {display:flex;align-items:center;justify-content:space-between;gap:8px}
.nicetool-search-sidebar .sidebar-heading button {width:auto;padding:6px 10px}
.nicetool-search-sidebar h2 {font-size:17px;margin:0 8px}
.nicetool-search-sidebar button {font:inherit;color:inherit;text-align:left;cursor:pointer;border:0;border-radius:10px;background:transparent;padding:12px;width:100%}
.nicetool-search-sidebar button:hover {background:color-mix(in srgb,currentColor 6%,transparent)}
.nicetool-search-sidebar .new-search {background:#eaf1ff;color:#244b87;font-weight:600}
.nicetool-search-sidebar nav {min-height:0;overflow:auto;flex:1}
.nicetool-search-sidebar small {opacity:.5;display:block;margin:0 12px 10px}
.nicetool-search-sidebar .history-title {overflow:hidden;white-space:nowrap;text-overflow:ellipsis;display:block}
.nicetool-search-sidebar a,.nicetool-search-header a {font-size:13px;color:inherit;text-decoration:none;opacity:.65}
.nicetool-search-header {display:flex;align-items:center;gap:12px;padding:18px 24px;border-bottom:1px solid color-mix(in srgb,currentColor 7%,transparent)}
.nicetool-search-header strong {font-size:15px;flex:1}
.nicetool-search-header button {border:0;background:transparent;color:inherit;cursor:pointer;font-size:18px}
.nicetool-search-hero {text-align:center;margin-bottom:20px}
.nicetool-search-hero h1 {font-size:28px;font-weight:600;margin:0 0 12px}
.nicetool-search-hero p {font-size:14px;opacity:.55;margin:0}
`;
export function SearchSidebar({catalog,start,open,center,collapsed=false,drawer=false,close}:SidebarProps){
  const snapshot=useSyncExternalStore(catalog.subscribe,catalog.getSnapshot,catalog.getSnapshot);
  const history=searchHistory(snapshot);
  const root=useRef<HTMLElement>(null);
  useEffect(()=>{
    if(collapsed||!drawer)return;
    const opener=document.activeElement as HTMLElement|null;
    root.current?.focus();
    return ()=>{if(opener?.isConnected)opener.focus();};
  },[collapsed,drawer]);
  if(collapsed)return null;
  return <aside ref={root} className="nicetool-search-sidebar" aria-label={localize("检索会话", "Search sessions")} role={drawer?'dialog':undefined} aria-modal={drawer?true:undefined} tabIndex={drawer?-1:undefined} onKeyDown={event=>{if(event.key==='Escape'&&drawer){event.preventDefault();close?.();}}}>
    <div className="sidebar-heading"><h2>NiceTool</h2>{drawer&&<button type="button" aria-label={localize("收起会话列表", "Collapse sessions")} onClick={close}>✕</button>}</div>
    <button className="new-search" type="button" onClick={start}>{localize("＋ 新建对话", "＋ New chat")}</button>
    <nav aria-label={localize("历史对话", "Chat history")}><small>{localize("最近检索", "Recent searches")}</small>
      {snapshot.phase!=='ready'?<small>{localize("正在加载…", "Loading…")}</small>:history.length===0?<small>{localize("还没有检索记录", "No searches yet")}</small>:history.map(row=><button type="button" key={row.id} title={row.displayTitle} onClick={()=>open(row.id)}><span className="history-title">{row.title||localize("工具检索", "Tool search")}</span></button>)}
    </nav>
    <a href={center}>{localize("返回工具中心", "Back to marketplace")}</a>
  </aside>;
}

export function imageIntakeError(files:readonly File[], existing:readonly {file:File}[]=[]):string|null {
  if(files.some(file=>!['image/png','image/jpeg','image/webp','image/gif'].includes(file.type)))return localize("请选择 PNG、JPEG、WebP 或 GIF 图片", "Choose PNG, JPEG, WebP or GIF images");
  if(files.some(file=>file.size>10*1024*1024))return localize("单张图片不能超过 10 MB", "Each image must be 10 MB or smaller");
  if(existing.length+files.length>6)return localize("每条消息最多添加 6 张图片", "Attach up to 6 images per message");
  if([...files,...existing.map(item=>item.file)].reduce((size,file)=>size+file.size,0)>12*1024*1024)return localize("每条消息图片总大小不能超过 12 MB", "Images must total 12 MB or less per message");
  return null;
}

type ComposerProps=PropsRuntime<'conversation.composer.bar'>&Partial<InjectFace<ComposerBarInjected>>&{disabled?:boolean;blocked?:{reason:string};cancel:()=>Promise<void>};
export function SearchComposer({useInput,inputActions,useSession,useAccess,disabled,blocked,cancel,addFiles,removeAttachment,resolveDraftAttachments,retryFileUpload,useFileUploads=(select)=>select({})}:ComposerProps){
  const input=useInput(value=>value);const session=useSession(value=>value);
  const [error,setError]=useState('');
  const picker=useRef<HTMLInputElement>(null);
  const uploads=useFileUploads(value=>value);
  const attachments=resolveDraftAttachments?.(input?.attachmentIds||[])||[];
  const pending=attachments.some(item=>uploads[item.id]?.status==='uploading');
  const rejected=attachments.some(item=>uploads[item.id]?.status==='error');
  const canPrompt=useAccess('session/prompt'),canCancel=useAccess('session/cancel');
  const running=session?.running===true;
  const locked=disabled||!inputActions||!input||input.phase!=='plain'||canPrompt===false;
  const hasContent=!!input?.draft.trim()||attachments.length>0;
  const send=()=>{if(!locked&&!blocked&&!running&&!pending&&!rejected&&hasContent)inputActions?.submit();};
  const attach=(files:readonly File[])=>{
    if(locked||!addFiles)return;
    const error=imageIntakeError(files,attachments);if(error){setError(error);return;}
    setError(addFiles(files)||'');
  };
  return <div className="nicetool-search-composer" onDragOver={event=>{if(event.dataTransfer.types.includes('Files'))event.preventDefault();}}
    onDrop={event=>{event.preventDefault();attach(Array.from(event.dataTransfer.files));}}
    onPaste={event=>{const files=Array.from(event.clipboardData.files);if(files.length){event.preventDefault();attach(files);}}}>
    <input ref={picker} type="file" accept="image/png,image/jpeg,image/webp,image/gif" multiple hidden aria-label={localize("选择检索图片", "Choose search images")} onChange={event=>{attach(Array.from(event.target.files||[]));event.target.value='';}}/>
    {attachments.length>0&&<div className="nicetool-search-images" aria-label={localize("待发送图片", "Attached images")}>{attachments.map(item=><div key={item.id} className="nicetool-search-image">
      {item.kind==='image'&&<img src={item.previewUrl} alt={item.file.name}/>}
      <span>{uploads[item.id]?.status==='uploading'?localize("上传中…", "Uploading…"):uploads[item.id]?.status==='error'?localize("上传失败", "Upload failed"):item.file.name}</span>
      {uploads[item.id]?.status==='error'&&<button type="button" disabled={locked} onClick={()=>retryFileUpload?.(item.id)}>{localize("重试", "Retry")}</button>}
      <button type="button" aria-label={localize("移除图片", "Remove image")+" "+item.file.name} disabled={locked} onClick={()=>removeAttachment?.(item.id)}>×</button>
    </div>)}</div>}
    <textarea aria-label={localize("描述工具需求", "Describe what you need")} placeholder={localize("例如：根据快付单号查询对应的履约单号", "For example, find a fulfillment order by payment ID")} value={input?.draft||''} disabled={locked}
      onChange={event=>inputActions?.setDraft(event.target.value)} onBlur={()=>inputActions?.persistDraft()}
      onKeyDown={event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();send();}}}/>
    {(blocked?.reason||session?.promptError||error)&&<p role="alert">{error||blocked?.reason||(session?.promptError?localize("消息未发送成功，请重试。", "Message not sent. Try again."):'')}</p>}
    <footer><button className="nicetool-attach" type="button" title={localize("上传图片，也可粘贴或拖入截图", "Upload, paste or drop a screenshot")} aria-label={localize("添加图片", "Add image")} disabled={locked||!addFiles} onClick={()=>picker.current?.click()}>{localize("＋ 图片", "＋ Image")}</button><small>{pending?localize("图片上传中…", "Uploading images…"):localize("仅检索已有工具 · Enter 发送", "Search existing tools · Enter to send")}</small>
      {running&&canCancel!==false?<button type="button" onClick={()=>{void cancel().catch(()=>setError(localize("停止失败，请重试。", "Could not stop. Try again.")));}}>{localize("停止", "Stop")}</button>:<button type="button" aria-label={localize("发送需求", "Send request")} disabled={locked||!!blocked||pending||rejected||!hasContent} onClick={send}>{localize("发送 ↑", "Send ↑")}</button>}
    </footer>
  </div>;
}

/** Consume only search requests; a create fragment can never select an authoring preset. */
export function registerSearchPortal(ctx:Context){
  const sessions=ctx.get('sessions') as unknown as ISessions;
  const workspaces=ctx.get('workspaces') as unknown as Workspaces;
  ctx.effect(()=>{
    let active=true, busy=false;
    const launch=async()=>{
      if(busy||!active||sessions.list.getSnapshot().phase!=='ready'||workspaces.list.getSnapshot().phase!=='ready')return;
      const request=portalRequest(window.location.hash);
      if(!request||request.mode!=='search')return;
      busy=true;
      try {
        const items=workspaces.list.getSnapshot().items;
        const workspace=items.find(item=>item.path.endsWith('/default-workspace'))||items[0]||await workspaces.initializeDefault();
        if(!active||!workspace)return;
        // Remove only after initialization succeeds, so failures preserve the unsent request.
        window.history.replaceState(null,'',window.location.pathname+window.location.search);
        ctx.uiWorkspace.startSession(workspace.workspaceId,{agentPreset:'standard',prompt:request.prompt,whenDraftExists:'append'});
      }catch {console.warn(localize("工具检索默认工作区初始化失败，请刷新后重试", "Could not initialize the search workspace. Refresh to retry."));}
      finally {busy=false;}
    };
    const ready=()=>{void launch();};
    const offSessions=sessions.list.subscribe(ready),offWorkspaces=workspaces.list.subscribe(ready);
    window.addEventListener('hashchange',ready);ready();
    return ()=>{active=false;offSessions();offWorkspaces();window.removeEventListener('hashchange',ready);};
  });
}
export function registerSearchPage(ctx:Context){
  const sessions=ctx.get('sessions') as unknown as ISessions;
  const workspaces=ctx.get('workspaces') as unknown as Workspaces;
  const layout=ctx.get('layout') as {toggleSidebar:()=>void};
  const center=window.location.pathname.replace(/\/tool-search(?:\/.*)?$/, '/user/index');
  const start=()=>{
    const items=workspaces.list.getSnapshot().items;
    const workspace=items.find(item=>item.path.endsWith('/default-workspace'))||items[0];
    if(workspace)ctx.uiWorkspace.startSession(workspace.workspaceId,{agentPreset:'standard'});
  };
  ctx.effect(()=>{
    document.title=localize("工具检索 · NiceTool", "Tool search · NiceTool");document.documentElement.setAttribute('data-nicetool-search','');
    if(ctx.sidebarRight.isExpanded())ctx.sidebarRight.toggleExpanded();
    return ()=>document.documentElement.removeAttribute('data-nicetool-search');
  });
  ctx.slots.inject('conversation.composer.bar',()=>ctx.slots.register({name:'conversation.composer.bar',priority:-100,inject:(id)=>({cancel:async()=>{if(id){const scope=sessions.scope(id);if(scope)await scope.get('conversation')?.cancel();}}})},SearchComposer));
  ctx.slots.inject('sidebar',()=>ctx.slots.register({name:'sidebar',priority:-100,inject:()=>({catalog:sessions.list,start,open:(id:SessionListState["ids"][number])=>ctx.uiWorkspace.openSession(id),center,close:()=>layout.toggleSidebar()})},SearchSidebar));
  ctx.slots.inject('shell.leading',()=>ctx.slots.register({name:'shell.leading',priority:-100},()=>null));
  ctx.slots.inject('conversation.header',()=>ctx.slots.register({name:'conversation.header',priority:-100},()=> <header className="nicetool-search-header"><style>{styles}</style><button type="button" data-sidebar-opener="true" aria-label={localize("切换会话列表", "Toggle sessions")} onClick={()=>layout.toggleSidebar()}>☰</button><strong>{localize("工具检索", "Tool search")}</strong><a href={center}>{localize("工具中心 ↗", "Marketplace ↗")}</a></header>));
  ctx.slots.inject('conversation.hero.brand.mark',()=>ctx.slots.register({name:'conversation.hero.brand.mark',priority:-100},()=> <div className="nicetool-search-hero"><h1>{localize("你想找什么工具？", "What tool do you need?")}</h1><p>{localize("描述要处理的问题，查找适合的已有工具", "Describe your task to find an existing tool")}</p></div>));
  registerToolViewer(ctx);
  registerSearchPortal(ctx);
}
