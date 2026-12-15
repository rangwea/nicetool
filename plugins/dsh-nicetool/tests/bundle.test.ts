import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {runInNewContext} from 'node:vm';
import {createRequire} from 'node:module';
test('browser artifact registers with the real dsh ModuleLoader protocol',async()=>{
  let definition:{id:string;factory:(require:NodeRequire)=>{apply:Function;inject:string[]}}|undefined;
  const code=await readFile(new URL('../dist/client.js',import.meta.url),'utf8');
  runInNewContext(code,{window:{__ModuleLoader__:{load:(value:typeof definition)=>{definition=value;}}}});
  assert.equal(definition?.id,'@nicetool/dsh-plugin');
  const plugin=definition!.factory(createRequire(import.meta.url));
  assert.ok(plugin.inject.includes('slots'));
  const registered:string[]=[];
  plugin.apply({get:()=>({}),effect:(fn:Function)=>fn(),sidebarRightTabs:{register:()=>()=>{}},slots:{inject:(_name:string,callback:Function)=>callback(),register:(row:{key:string})=>registered.push(row.key)}});
  assert.ok(registered.includes('nicetool_preview'));assert.ok(registered.includes('nicetool_write_file'));
});
