import {test} from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {PreviewActions} from '../src/preview-actions.tsx';

test('preview toolbar has accessible icons, safe new-window link and working actions',()=>{
  let refreshed=0,closed=0;
  const tree=PreviewActions({url:'https://prod.example/user/tools/p/t',refresh:()=>refreshed++,close:()=>closed++});
  const html=renderToStaticMarkup(tree);
  assert.match(html,/role="toolbar"/);assert.match(html,/title="刷新预览"/);assert.match(html,/aria-label="关闭工具面板"/);assert.match(html,/rel="noopener noreferrer"/);assert.match(html,/data-nicetool-new-window/);
  function walk(element:React.ReactNode):void{
    React.Children.forEach(element,child=>{if(!React.isValidElement(child))return;const props=child.props as {onClick?:()=>void;children?:React.ReactNode};if(props.onClick)props.onClick();if(props.children)walk(props.children);});
  }
  walk(tree);
  assert.equal(refreshed,1);assert.equal(closed,1);
});
