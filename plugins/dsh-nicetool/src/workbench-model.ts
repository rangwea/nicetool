import {localize} from './i18n.js';
/** Rebuild business-facing editing state from durable events, never from card mounts. */
export type Stage='saved'|'modifying'|'checking'|'checked'|'preparing'|'ready'|'error';
export interface ToolDraft {
  path:string;title:string;description:string;sha256:string;stage:Stage;
  validation?:{valid:boolean;sha256:string;diagnostics:string};
  preview?:{url:string;logUrl:string;key:string;sha256:string;seq:number};
  log?:string;
  history:{seq:number;summary:string}[];
}
export interface WorkbenchState {current?:ToolDraft;partial:boolean}
type Obj=Record<string,unknown>;
const obj=(v:unknown):Obj=>typeof v==='object'&&v!==null&&!Array.isArray(v)?v as Obj:{};
const str=(v:unknown)=>typeof v==='string'?v:'';
export function readResult(content:unknown):Obj {
  if (!Array.isArray(content)) return {};
  const raw=content.map(v=>{const c=obj(v);return c.type==='text'?str(c.text):'';}).join('\n');
  try{return obj(JSON.parse(raw));}catch{return {};}
}
function titleFrom(path:string,content:string):{title:string;description:string} {
  const description=content.match(/^description:\s*(.+)$/m)?.[1]||'';
  const title=content.match(/<title>([^<]+)/i)?.[1]||content.match(/name:\s*(.+)/)?.[1]||path.split('/').at(-1)?.replaceAll('_',' ')||localize("当前工具", "Current tool");
  return {title,description};
}
export function deriveWorkbench(entries:readonly unknown[],partial=false):WorkbenchState {
  const directory=(p:string)=>p.replace(/\/(index\.html|server\.py)$/, '');
  const calls=new Map<string,{name:string;args:Obj;path:string;seq:number}>();
  const writes=new Map<string,number>();
  const drafts=new Map<string,ToolDraft>();let active='';
  function draft(path:string):ToolDraft {
    let d=drafts.get(path);if(!d){d={path,...titleFrom(path,''),sha256:'',stage:'saved',history:[]};drafts.set(path,d);}return d;
  }
  const events=entries.map(v=>obj(obj(v).event)).filter(e=>typeof e.seq==='number').sort((a,b)=>Number(a.seq)-Number(b.seq));
  for(const event of events){
    const data=obj(event.data);const seq=Number(event.seq);
    if(event.type==='tool/call'){
      const name=str(data.name);let args:Obj={};try{args=obj(JSON.parse(str(data.arguments)));}catch{}
      const path=directory(str(args.path));calls.set(str(data.callId),{name,args,path,seq});
      if(name==='nicetool_write_file')writes.set(path,seq);
      if(path.startsWith('tools/')&&['nicetool_write_file','nicetool_validate','nicetool_preview'].includes(name)){
        active=path;draft(path).stage=name==='nicetool_write_file'?'modifying':name==='nicetool_validate'?'checking':'preparing';
      }
      continue;
    }
    if(event.type!=='tool/result')continue;
    const message=obj(data.message);const call=calls.get(str(obj(message.source).callId));
    const result=readResult(message.content);const kind=str(result.kind);
    if(message.isError===true){
      if(call?.path&&drafts.has(call.path)){draft(call.path).stage='error';draft(call.path).history.push({seq,summary:localize("处理未完成，请让 AI 检查并修复", "Incomplete. Ask AI to investigate and fix.")});}continue;
    }
    const path=directory(str(result.path)||call?.path||'');
    if(call && call.seq < (writes.get(path)||0))continue;
    if(kind==='nicetool.log'){
      const key=str(result.key);for(const d of drafts.values())if(d.preview?.key===key&&d.preview.sha256===d.sha256)d.log=str(result.content);continue;
    }
    if(!path.startsWith('tools/')||!['nicetool.file','nicetool.validation','nicetool.preview'].includes(kind))continue;
    active=path;const d=draft(path);const sha=str(result.sha256);
    if(call?.name==='nicetool_write_file' && kind!=='nicetool.file'){
      d.title=str(result.title)||d.title;
      d.log=undefined;
      d.validation=undefined;
      d.history.push({seq,summary:str(result.change_summary)||localize("工具修改已保存", "Changes saved")});
    }
    if(kind==='nicetool.file'){
      if(call?.name==='nicetool_read_file')continue;
      const changed=sha!==d.sha256;
      if(changed){d.validation=undefined;d.stage='saved';d.log=undefined;}
      d.sha256=sha;
      const content=str(result.content)||str(call?.args.content);
      if(content){const info=titleFrom(path,content);d.description=info.description;d.title=info.title;}
      d.title=str(result.title)||d.title;
      if(call?.name==='nicetool_write_file'){
        d.stage='saved';d.history.push({seq,summary:str(result.change_summary)||localize("工具修改已保存", "Changes saved")});
      }
    } else if(kind==='nicetool.validation'){
      // A late validation for an earlier file must not certify the current draft.
      if(!call&&sha&&d.sha256&&sha!==d.sha256)continue;
      d.sha256=sha||d.sha256;d.validation={valid:result.valid===true,sha256:d.sha256,diagnostics:str(result.diagnostics)};
      d.stage=result.valid===true?'checked':'error';
      d.history.push({seq,summary:result.valid===true?localize("检查通过，可以准备试用", "Checks passed. Ready to prepare a preview."):localize("检查未通过，等待 AI 修复", "Checks failed. Awaiting AI fixes.")});
    } else {
      if(!call&&sha&&d.sha256&&sha!==d.sha256)continue;
      d.sha256=sha||d.sha256;d.stage='ready';d.log=undefined;
      d.preview={url:str(result.url),logUrl:str(result.log_url),key:str(result.key),sha256:d.sha256,seq};
      d.history.push({seq,summary:localize("试用版本已更新", "Preview updated")});
    }
  }
  return {current:drafts.get(active),partial};
}
export function previewCurrent(d:ToolDraft|undefined):boolean {
  return !!d?.preview&&d.preview.sha256===d.sha256&&!['modifying','checking','preparing','error'].includes(d.stage);
}
export const stageText:Record<Stage,string>={saved:localize("修改已保存", "Changes saved"),modifying:localize("正在修改", "Editing"),checking:localize("检查中", "Checking"),checked:localize("检查通过", "Checks passed"),preparing:localize("准备试用中", "Preparing preview"),ready:localize("可试用", "Ready to try"),error:localize("等待修复", "Awaiting fixes")};
