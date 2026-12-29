/** Narrow authoring workspace; no shell or arbitrary host paths are exposed. */
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash, randomUUID } from 'node:crypto';
import { execFile } from 'node:child_process';
const MAX_BYTES = 500000;
const hash = (content: string) => createHash('sha256').update(content).digest('hex');
export const bundledSkill = fileURLToPath(new URL('../assets/nicetool', import.meta.url));
function parts(relative: string): string[] {
  if (!relative || path.isAbsolute(relative) || relative.includes('\\') || /[\x00-\x1f]/.test(relative)) throw new Error('必须使用工作区内的相对路径');
  const values = relative.split('/');
  if (values.some(p => !p || p === '.' || p === '..')) throw new Error('路径不能包含空段、. 或 ..');
  return values;
}
async function boundedPath(root: string, relative: string, createParents = false): Promise<string> {
  const values = parts(relative);
  const canonical = await fs.realpath(root);
  let current = canonical;
  for (let i = 0; i < values.length; i++) {
    current = path.join(current, values[i]);
    let stat;
    try { stat = await fs.lstat(current); }
    catch (e) {
      if ((e as NodeJS.ErrnoException).code !== 'ENOENT') throw e;
      if (i === values.length - 1) return current;
      if (!createParents) throw new Error('目录不存在');
      await fs.mkdir(current); continue;
    }
    if (stat.isSymbolicLink()) throw new Error('不允许通过符号链接访问文件');
    if (i < values.length - 1 && !stat.isDirectory()) throw new Error('父路径不是目录');
    if (i === values.length - 1 && !stat.isFile()) throw new Error('目标不是普通文件');
  }
  return current;
}
async function boundedRead(filename: string): Promise<string> {
  const stat = await fs.stat(filename);
  if (stat.size > MAX_BYTES) throw new Error('文件超过 500000 字节限制');
  return await fs.readFile(filename, 'utf8');
}
function toolPath(relative: string): void {
  const p = parts(relative);
  if (p.length !== 4 || p[0] !== 'tools' || !p.slice(1,3).every(v=>/^[a-zA-Z0-9_-]+$/.test(v)) || !['index.html','server.py'].includes(p[3]))
    throw new Error('只允许 tools/<project>/<name>/index.html 或 server.py');
}
export class AuthoringWorkspace {
  constructor(readonly root: string, readonly skillRoot = bundledSkill, readonly python = process.env.NICETOOL_PYTHON || 'python3') {
    if (!path.isAbsolute(root) || !path.isAbsolute(skillRoot)) throw new Error('工作区和 Skill 目录必须为绝对路径');
  }
  async reference(relative = 'SKILL.md') {
    const p = parts(relative);
    if (relative !== 'SKILL.md' && (p[0] !== 'references' || !/\.(md|py|html)$/.test(relative))) throw new Error('只能读取 SKILL.md 或 references 中的规范和模板');
    return { kind:'nicetool.reference', path:relative, content: await boundedRead(await boundedPath(this.skillRoot, relative)) };
  }
  async read(relative: string) {
    toolPath(relative);
    const content = await boundedRead(await boundedPath(this.root, relative));
    return { kind:'nicetool.file', path:relative, content, sha256:hash(content) };
  }
  async write(relative: string, content: string, expectedSha256?: string) {
    toolPath(relative);
    if (!content.trim() || Buffer.byteLength(content,'utf8') > MAX_BYTES) throw new Error('源码不能为空且不能超过 500000 字节');
    const filename = await boundedPath(this.root, relative, true);
    let previous: string | undefined;
    try { previous = await boundedRead(filename); } catch (e) { if ((e as NodeJS.ErrnoException).code !== 'ENOENT') throw e; }
    if (previous !== undefined && expectedSha256 !== hash(previous)) throw new Error('文件已存在或版本已变化；请先读取并传入最新 sha256，不能直接覆盖');
    if (previous === undefined && expectedSha256 !== undefined) throw new Error('原文件不存在，不能更新已删除文件');
    const temporary = path.join(path.dirname(filename), '.nicetool-' + randomUUID());
    try { await fs.writeFile(temporary, content, {flag:'wx',mode:0o600}); await fs.rename(temporary, filename); }
    finally { await fs.rm(temporary,{force:true}); }
    return { kind:'nicetool.file', path:relative, sha256:hash(content), message:'草稿已保存，尚未校验或预览' };
  }
  async validate(relative: string, signal?: AbortSignal) {
    const base=relative.replace(/\/(index\.html|server\.py)$/, '');
    const html=await this.read(base+'/index.html');
    const server=await this.read(base+'/server.py');
    const content=JSON.stringify({'index.html':html.content,'server.py':server.content});
    const file={content,sha256:hash(content)};
    const validator = await boundedPath(this.skillRoot, 'scripts/validate-tool.py');
    // Compile a private snapshot so the uploaded content is exactly the bytes checked.
    const directory = await fs.mkdtemp(path.join(await fs.realpath(this.root), '.nicetool-check-'));
    const snapshot = path.join(directory, 'draft.nt');
    try {
      await fs.writeFile(snapshot, file.content, {mode:0o600});
      const validation = await new Promise<{valid:boolean;diagnostics:string}>((resolve,reject) => {
        execFile(this.python, ['-I', validator, snapshot], {signal,timeout:15000,maxBuffer:32768,env:{PATH:process.env.PATH}}, (error,stdout,stderr) => {
          if (error && (!('code' in error) || error.code !== 1)) return reject(new Error(signal?.aborted ? '静态校验已取消' : '静态校验未完成，请检查 Python 解释器或校验器'));
          resolve({valid:!error, diagnostics:(stdout + stderr).trim()});
        });
      });
      return {kind:'nicetool.validation',path:relative,sha256:file.sha256,...validation,content:file.content};
    } finally { await fs.rm(directory,{recursive:true,force:true}); }
  }
}
