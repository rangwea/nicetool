import {localize} from './i18n.js';
/** Open published tool pages with browser-owned cookies, never service credentials. */
import React, {useState} from 'react';
import {PreviewActions} from './preview-actions.js';
import type {Context} from '@deepseek-ai/cordis';
import type {HostObservable,InjectFace,PropsRuntime} from '@deepseek-ai/dsh-client-ui-slots';
import type {} from '@deepseek-ai/dsh-client-ui-sidebar-right/client';

const ID='@nicetool/dsh-plugin/tool-viewer';
const KIND='nicetoolToolViewer';
declare global {interface Window {__NICETOOL_SEARCH_URL__?:string}}
export function searchBase():string {
  if(typeof window==='undefined')return '';
  return window.__NICETOOL_SEARCH_URL__||window.location.origin+window.location.pathname.replace(/\/tool-search(?:\/.*)?$/, '');
}
export type ToolSelection={url:string;title:string};

/** Configured service only. Never rebase a tool onto a different environment. */
export function publishedTool(value:unknown,base=searchBase()):string|undefined {
  if(typeof value!=='string')return;
  try {
    const url=new URL(value);const root=new URL(base);
    if(url.origin!==root.origin||url.username||url.password||url.search||url.hash)return;
    const prefix=root.pathname.replace(/\/$/,'')+'/user/tools/';
    if(!url.pathname.startsWith(prefix))return;
    const match=/^([^/]+)\/([^/]+)$/.exec(url.pathname.slice(prefix.length));
    if(!match)return;
    for(const raw of match.slice(1)){
      const part=decodeURIComponent(raw);
      if(!part||part==='.'||part==='..'||/[\\/\x00-\x1f]/.test(part))return;
    }
    return url.href;
  }catch{return;}
}

export function toolSelectionStore(){
  let value:ToolSelection|undefined;
  const listeners=new Set<()=>void>();
  return {
    getSnapshot:()=>value,
    subscribe:(listener:()=>void)=>{listeners.add(listener);return()=>{listeners.delete(listener);};},
    select:(next:ToolSelection)=>{value=next;for(const listener of listeners)listener();},
  };
}
type Surface={hooks:{selectedTool:HostObservable<ToolSelection|undefined>};close:()=>void;origin:string};
type PanelProps=PropsRuntime<'sidebar.right.pane.tab'>&InjectFace<Surface>;
export function ToolViewerPanel({useSelectedTool,close,origin}:PanelProps){
  const selected=useSelectedTool(value=>value);
  const [refresh,setRefresh]=useState(0);
  const [failed,setFailed]=useState(false);
  const url=publishedTool(selected?.url);
  const crossOrigin=!!url&&new URL(url).origin!==origin;
  return <section aria-label={localize("工具面板", "Tool panel")} style={{height:'100%',minHeight:0,display:'flex',flexDirection:'column',background:'Canvas',color:'CanvasText'}}>
    <header style={{display:'flex',gap:12,alignItems:'center',padding:'12px 16px',borderBottom:'1px solid #8883',fontSize:13}}>
      <strong style={{flex:1,overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{selected?.title||localize("工具", "Tool")}</strong>
      <PreviewActions url={url} refresh={()=>{setFailed(false);setRefresh(value=>value+1);}} close={close}/>
    </header>
    {crossOrigin&&<p style={{margin:0,padding:'10px 16px',fontSize:12,background:'#fff7df',color:'#75521c'}}>{localize("当前页面与目标服务跨域，浏览器可能要求目标服务登录。同域部署会自动复用 NiceTool 登录；跨域无法共享目标服务 Cookie。", "This tool uses a different origin. You may need to sign in again because login cookies cannot be shared across origins.")}</p>}
    {failed&&<p role="alert" style={{padding:12}}>{localize("工具页面未能加载，请刷新或在新窗口打开。", "Unable to load the tool. Refresh or open in a new window.")}</p>}
    {url?<iframe key={`${url}:${refresh}`} src={url} title={selected?.title||localize("NiceTool 工具", "NiceTool tool")} onError={()=>setFailed(true)}
      sandbox="allow-scripts allow-same-origin allow-forms allow-downloads allow-popups"
      style={{width:'100%',flex:1,minHeight:300,border:0,background:'white'}}/>:<p style={{padding:20}}>{localize("点击检索结果中的工具，在这里打开。", "Select a search result to open it here.")}</p>}
  </section>;
}

/** Both result-card links and final-answer links use the same click-only action. */
export function toolLinkClick(event:MouseEvent,open:(value:ToolSelection)=>void){
  if(event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  const target=event.target;
  if(!(target instanceof Element))return;
  const link=target.closest('a[href]');
  if(link?.hasAttribute('data-nicetool-new-window'))return;
  const url=publishedTool(link?.getAttribute('href'));
  if(!url||!link)return;
  event.preventDefault();event.stopPropagation();
  open({url,title:link.textContent?.trim()||localize("NiceTool 工具", "NiceTool tool")});
}
export function registerToolViewer(ctx:Context){
  const selected=toolSelectionStore();
  const origin=window.location.origin;
  ctx.effect(()=>ctx.sidebarRightTabs.register({id:ID,kind:KIND,title:()=> localize("工具", "Tool"),priority:'extension'}));
  ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({name:'sidebar.right.pane.tab',key:ID,inject:()=>({hooks:{selectedTool:selected},origin,close:()=>{if(ctx.sidebarRight.isExpanded())ctx.sidebarRight.toggleExpanded();}})},ToolViewerPanel));
  ctx.effect(()=>{
    const click=(event:MouseEvent)=>toolLinkClick(event,value=>{
      selected.select(value);
      // The rightbar remains hidden before the first explicit tool click.
      document.documentElement.setAttribute('data-nicetool-tool-open','');
      ctx.sidebarRight.openTab(KIND);
    });
    document.addEventListener('click',click,true);
    return ()=>{document.removeEventListener('click',click,true);document.documentElement.removeAttribute('data-nicetool-tool-open');};
  });
}
