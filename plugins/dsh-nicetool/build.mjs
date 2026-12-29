import { cp, mkdir, rm } from 'node:fs/promises';
import { build } from 'esbuild';
await build({ entryPoints: ['src/index.ts'], outfile: 'dist/index.js', bundle: true,
  platform: 'node', format: 'esm', packages: 'external', sourcemap: true });
await build({ entryPoints: ['src/client.tsx'], outfile: 'dist/client.js', bundle: true,
  platform: 'browser', format: 'cjs',
  banner: {js:'window.__ModuleLoader__.load({id:"@nicetool/dsh-plugin",factory:(require)=>{var module={exports:{}};var exports=module.exports;'},
  footer: {js:'return module.exports;}});'},
  external: ['react', 'react-dom', '@deepseek-ai/*'], sourcemap: true });

await mkdir('assets', {recursive:true});
await rm('assets/nicetool',{recursive:true,force:true});
await cp('../nicetool/skills/nicetool','assets/nicetool',{recursive:true,force:true,filter:source=>!source.includes('__pycache__') && !source.endsWith('.pyc')});
