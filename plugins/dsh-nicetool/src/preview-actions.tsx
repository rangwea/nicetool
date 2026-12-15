import {localize} from './i18n.js';
import React from 'react';

const style=`
.nicetool-preview-actions{display:flex;align-items:center;gap:4px;flex-shrink:0}
.nicetool-preview-actions button,.nicetool-preview-actions a{display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;padding:0;border:1px solid transparent;border-radius:8px;background:transparent;color:inherit;opacity:.7;cursor:pointer;text-decoration:none;box-sizing:border-box;transition:background .15s,opacity .15s}
.nicetool-preview-actions button:hover,.nicetool-preview-actions a:hover{background:color-mix(in srgb,currentColor 7%,transparent);opacity:1}
.nicetool-preview-actions button:focus-visible,.nicetool-preview-actions a:focus-visible{outline:2px solid #426bdc;outline-offset:2px;opacity:1}
.nicetool-preview-actions button:active,.nicetool-preview-actions a:active{background:color-mix(in srgb,currentColor 12%,transparent)}
.nicetool-preview-actions .close-preview{margin-left:4px;border-left-color:color-mix(in srgb,currentColor 10%,transparent)}
`;
function Icon({kind}:{kind:'refresh'|'external'|'close'}){
  return <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {kind==='refresh'?<><path d="M20 7v5h-5"/><path d="M19 12a7 7 0 1 0-2 5M20 12l-3-5"/></>:kind==='external'?<><path d="M14 3h7v7M21 3l-10 10"/><path d="M10 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5"/></>:<path d="m6 6 12 12M18 6 6 18"/>}
  </svg>;
}
export function PreviewActions({url,refresh,close}:{url?:string;refresh:()=>void;close?:()=>void}){
  return <div className="nicetool-preview-actions" role="toolbar" aria-label={localize("预览操作", "Preview actions")}><style>{style}</style>
    {url&&<><button type="button" title={localize("刷新预览", "Refresh preview")} aria-label={localize("刷新预览", "Refresh preview")} onClick={refresh}><Icon kind="refresh"/></button>
      <a href={url} data-nicetool-new-window="" target="_blank" rel="noopener noreferrer" title={localize("新窗口打开", "Open in new window")} aria-label={localize("新窗口打开", "Open in new window")}><Icon kind="external"/></a></>}
    {close&&<button className="close-preview" type="button" title={localize("关闭预览", "Close preview")} aria-label={localize("关闭工具面板", "Close tool panel")} onClick={close}><Icon kind="close"/></button>}
  </div>;
}
