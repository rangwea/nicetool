import {localize} from './i18n.js';
import React from 'react';
import type {Context} from '@deepseek-ai/cordis';
import type {ToolCallViewProps} from '@deepseek-ai/dsh-client-ui-tool/client';
import type {} from '@deepseek-ai/dsh-client-ui-renderer/client';
import {record,text} from './api.js';
import {registerPortal} from './portal.js';
import {registerModes,presetForMode} from './modes.js';
import type {} from '@deepseek-ai/dsh-client-ui-workspace/client';
import {registerWorkbench} from './workbench.js';
import {readResult} from './workbench-model.js';
import {safeHref} from './links.js';
import {registerSearchPage,searchPagePath} from './search-page.js';
export {safeHref} from './links.js';
export const inject=['slots','sessions','sidebarRight','sidebarRightTabs','uiWorkspace'];
type CardProps=ToolCallViewProps&{openWorkbench?:()=>void;createFromQuery?:(query:string)=>void};
function Link({url,children}:{url:unknown;children:React.ReactNode}){
  const href=safeHref(url);return href?<a href={href} target="_blank" rel="noopener noreferrer">{children}</a>:null;
}
function Strings({title,values}:{title:string;values:unknown}){
  return Array.isArray(values)&&values.length?<div><strong>{title}</strong><ul>{values.filter(v=>typeof v==='string').map((v,i)=><li key={i}>{v}</li>)}</ul></div>:null;
}
const labels:Record<string,string>={nicetool_reference:localize("正在查阅编写规范", "Reading guidelines"),nicetool_read_file:localize("正在读取当前工具", "Reading the tool"),nicetool_write_file:localize("正在保存修改", "Saving changes"),nicetool_validate:localize("正在检查工具", "Checking the tool"),nicetool_preview:localize("正在准备试用", "Preparing a preview"),nicetool_preview_log:localize("正在检查运行结果", "Checking results"),nicetool_search:localize("正在查找合适的工具", "Finding tools"),nicetool_capability:localize("正在核对工具说明", "Reviewing tool details")};
export function NiceToolCard(props:CardProps){
  if(props.phase!=='result')return <p role="status">{labels[props.toolName]||localize("正在处理", "Working")}…</p>;
  const data=readResult(props.block.content);
  if(props.block.isError)return <section role="alert"><strong>{localize("这一步未完成", "Step incomplete")}</strong><p>{localize("可以让 AI 检查原因后继续调整。", "Ask AI to investigate and try again.")}</p><details><summary>{localize("诊断详情", "Diagnostics")}</summary><pre>{props.block.content.map(v=>v.type==='text'?v.text:'').join('\n')}</pre></details></section>;
  const kind=text(data.kind);
  return <section aria-label={localize("NiceTool 结果", "NiceTool results")} style={{border:'1px solid color-mix(in srgb,currentColor 14%,transparent)',borderRadius:10,padding:12,marginBlock:8,overflowWrap:'anywhere'}}>
    {kind==='nicetool.search'&&<><strong>{localize("找到可供选择的工具", "Matching tools")}</strong>
      {Array.isArray(data.tools)&&data.tools.slice(0,3).map((v,i)=>{const t=record(v);return <article key={i} style={{paddingBlock:10,borderBottom:'1px solid #ddd'}}><strong><Link url={t.url}>{text(t.title)||localize("打开工具", "Open tool")}</Link></strong><p style={{margin:'6px 0',fontSize:13}}>{text(t.summary)}</p>{t.capability_status!=='current'&&<small>{localize("说明待更新，需进一步核对", "Outdated description. Verify details.")}</small>}</article>;})}
      {Array.isArray(data.tools)&&data.tools.length===0&&<p>{localize("没有找到合适候选，可以换个说法继续查找。", "No matching tools. Try rephrasing your request.")}</p>}
      <small>{localize("候选不代表完全适用，AI 会继续核对输入与限制。", "AI will check each candidate’s inputs and limitations.")}{typeof data.next_offset==='number'?localize("还有更多可选工具，可以继续询问。", "Ask to see more matches."):''}</small>
      {props.createFromQuery&&Array.isArray(data.tools)&&data.tools.length===0&&text(data.query)&&<button type="button" onClick={()=>props.createFromQuery!(text(data.query))}>{localize("根据这个需求创建工具", "Create a tool for this request")}</button>}
    </>}
    {kind==='nicetool.capability'&&(()=>{const c=data.capability?record(data.capability):{};return <><strong>{localize("工具说明", "Tool details")}</strong><p>{text(c.summary)}</p>{data.capability_status!=='current'&&<p role="alert">{localize("说明缺失或已过期，暂不能确认适用。", "Missing or outdated description. Suitability is unknown.")}</p>}<Strings title={localize("关键限制", "Key limitations")} values={c.limitations}/><details><summary>{localize("用途与输入输出", "Purpose, inputs and outputs")}</summary><Strings title={localize("用途", "Purpose")} values={c.use_cases}/><Strings title={localize("输入", "Inputs")} values={c.inputs}/><Strings title={localize("输出", "Outputs")} values={c.outputs}/></details><Link url={data.url}>{localize("打开工具", "Open tool")}</Link></>;})()}
    {kind==='nicetool.reference'&&<small>{localize("已查阅编写规范与模板", "Reviewed guidelines and templates")}</small>}
    {kind==='nicetool.file'&&<><strong>{text(data.content)?localize("已读取当前工具", "Read tool source"):localize("修改已保存", "Changes saved")}</strong><p>{text(data.change_summary)||localize("AI 将继续检查并准备试用。", "AI will check the tool and prepare a preview.")}</p>{props.openWorkbench&&<button onClick={props.openWorkbench}>{localize("查看工具工作台", "View workbench")}</button>}</>}
    {kind==='nicetool.validation'&&<><strong>{data.valid===true?localize("检查通过", "Checks passed"):localize("检查未通过，等待修复", "Checks failed. Awaiting fixes.")}</strong><p>{data.valid===true?localize("基础检查已通过，实际效果以试用为准。", "Basic checks passed. Verify the preview."):localize("AI 可以根据检查结果继续修改，未上传预览。", "AI can revise the draft. No preview was uploaded.")}</p><details><summary>{localize("诊断详情", "Diagnostics")}</summary><pre style={{whiteSpace:'pre-wrap'}}>{text(data.diagnostics)}</pre></details></>}
    {kind==='nicetool.log'&&<><strong>{localize("已读取运行日志", "Read runtime logs")}</strong><details><summary>{localize("诊断详情", "Diagnostics")}</summary><pre style={{whiteSpace:'pre-wrap',maxHeight:240,overflow:'auto'}}>{text(data.content)}</pre></details></>}
    {kind==='nicetool.preview'&&<><strong>{localize("试用版本已准备好", "Preview ready")}</strong><p>{localize("在预览中检查效果，继续用对话提出调整意见。", "Try the preview and describe any changes in chat.")}</p><div style={{display:'flex',gap:14}}>{props.openWorkbench&&<button onClick={props.openWorkbench}>{localize("试用与调整", "Try and refine")}</button>}<Link url={data.url}>{localize("新窗口打开预览", "Open preview in new window")}</Link></div></>}
  </section>;
}
export function apply(ctx:Context):void {
  const searchOnly=typeof window!=='undefined'&&searchPagePath(window.location?.pathname||'');
  if(searchOnly)registerSearchPage(ctx);
  else {registerWorkbench(ctx);registerModes(ctx);}
  if(!searchOnly&&typeof window!=='undefined'&&typeof window.addEventListener==='function')registerPortal(ctx);
  for(const key of Object.keys(labels))ctx.slots.inject('tool.call.toolview',()=>ctx.slots.register({name:'tool.call.toolview',key,inject:()=>searchOnly?{}:({openWorkbench:()=>ctx.sidebarRight.openTab('nicetoolWorkbench'),createFromQuery:(query:string)=>ctx.uiWorkspace.startSession(undefined,{agentPreset:presetForMode.create,prompt:localize(`请根据这个需求创建工具：${query}`, `Create a tool for this request: ${query}`),whenDraftExists:'append'})})},NiceToolCard));
}
