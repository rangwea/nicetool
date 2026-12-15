/** Only this Host-side adapter handles NiceTool credentials. */
export type Fetcher = typeof fetch;
export type RecordValue = Record<string, unknown>;
export function record(value: unknown): RecordValue {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new Error('NiceTool 返回格式无效');
  return value as RecordValue;
}
export function text(value: unknown): string { return typeof value === 'string' ? value : ''; }
export interface Connection { base: string; token: string; publicBase?: string }
export function connection(base: string, token: string): Connection {
  const url = new URL(base);
  const local=['localhost','127.0.0.1','[::1]'].includes(url.hostname);
  if ((url.protocol !== 'https:' && !(local && url.protocol==='http:')) || url.username || url.password || url.search || url.hash)
    throw new Error('NiceTool 地址必须为无凭据、查询参数和片段的 HTTPS 地址');
  if (!token || /[\r\n]/.test(token)) throw new Error('未配置有效的 NiceTool Token');
  return { base: url.href.replace(/\/$/, ''), token };
}
export function trustedLink(base: string, value: unknown): string {
  if (!text(value)) return '';
  try {
    const root = new URL(base + '/');
    const raw = text(value);
    let url = new URL(raw, root);
    // Reverse-proxied NiceTool may return app-relative /user or /client paths.
    // Rebase only known platform routes; never reinterpret arbitrary or external URLs.
    const platformPath = (path: string) => ['/user/tools/', '/client/tool/', '/api/tools/preview/log/'].some(prefix => path.startsWith(prefix));
    if (raw.startsWith('/') && !raw.startsWith('//') && !url.pathname.startsWith(root.pathname) && platformPath(raw))
      url = new URL(base + raw);
    if (url.origin !== root.origin || !url.pathname.startsWith(root.pathname)
      || url.username || url.password || url.hash || !platformPath('/' + url.pathname.slice(root.pathname.length))) return '';
    return url.href;
  } catch { return ''; }
}
function segment(value: string): string {
  if (!value || value === '.' || value === '..' || /[\/\\\x00-\x1f]/.test(value)) throw new Error('工具标识无效');
  return encodeURIComponent(value);
}
export class NiceToolApi {
  constructor(private readonly config: Connection, private readonly fetcher: Fetcher = fetch) {}
  private async request(path: string, signal?: AbortSignal, content?: string): Promise<RecordValue> {
    const response = await this.fetcher(this.config.base + path, {
      method: content === undefined ? 'GET' : 'POST', redirect: 'error',
      headers: { Authorization: `Bearer ${this.config.token}`, Accept: 'application/json',
        ...(content === undefined ? {} : { 'Content-Type': 'application/json' }) },
      body: content === undefined ? undefined : JSON.stringify({ content }),
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(30000)]) : AbortSignal.timeout(30000),
    }).catch(() => { throw new Error(signal?.aborted ? 'NiceTool 请求已取消' : 'NiceTool 连接失败，请检查地址、网络或服务状态'); });
    // Never copy upstream bodies or transport errors into a model/session log: they may contain credentials.
    if (!response.ok) throw new Error(`NiceTool 请求失败（HTTP ${response.status}）${response.status === 401 || response.status === 403 ? '，请检查当前账号权限' : ''}`);
    return record(await response.json().catch(() => { throw new Error('NiceTool 返回了无效 JSON'); }));
  }
  async search(query: string, offset = 0, project?: string, signal?: AbortSignal) {
    const params = new URLSearchParams({ q: query, offset: String(offset), limit: '10' });
    if (project) params.set('project', project);
    const data = await this.request('/api/tool-discovery/search?' + params, signal);
    const tools = Array.isArray(data.tools) ? data.tools.map(value => {
      const tool = record(value);
      return { tool: text(tool.tool), title: text(tool.title), summary: text(tool.summary),
        url: trustedLink(this.config.publicBase || this.config.base, tool.url), capability_status: text(tool.capability_status),
        exact_verified_match: tool.exact_verified_match === true,
        matched_requests: Array.isArray(tool.matched_requests) ? tool.matched_requests : [] };
    }) : [];
    return { kind: 'nicetool.search', query, tools, total: data.total, next_offset: data.next_offset,
      notice: '候选召回不代表适用，请读取能力档案核对用途和限制；无匹配时改写查询或分页。' };
  }
  async capability(project: string, name: string, signal?: AbortSignal) {
    const data = await this.request(`/api/tool-discovery/${segment(project)}/${segment(name)}/capability`, signal);
    return { kind: 'nicetool.capability', tool: text(data.tool), capability_status: text(data.capability_status),
      capability: data.capability, url: trustedLink(this.config.publicBase || this.config.base, data.url) };
  }
  async previewLog(key: string, signal?: AbortSignal) {
    if (!/^[A-Za-z0-9_-]+$/.test(key) || key.length > 200) throw new Error('预览 key 无效');
    const response = await this.fetcher(this.config.base + '/api/tools/preview/log/' + encodeURIComponent(key) + '?lines=100', {
      headers:{Authorization:`Bearer ${this.config.token}`},redirect:'error',
      signal:signal ? AbortSignal.any([signal,AbortSignal.timeout(30000)]) : AbortSignal.timeout(30000),
    }).catch(()=>{throw new Error('预览日志连接失败或已取消');});
    if (!response.ok) throw new Error(`预览日志请求失败（HTTP ${response.status}）`);
    const content = (await response.text()).slice(-20000).split(this.config.token).join('[REDACTED]');
    return {kind:'nicetool.log',key,content};
  }
  async preview(content: string, signal?: AbortSignal) {
    if (!content.trim() || content.length > 500000) throw new Error('预览代码不能为空且不能超过 500000 字符');
    const data = await this.request('/api/tools/preview', signal, content);
    const url = trustedLink(this.config.publicBase || this.config.base, data.preview_url || data.url);
    if (!url) throw new Error('NiceTool 返回了不可信的预览地址');
    return { kind: 'nicetool.preview', url, key: text(data.key), log_url: trustedLink(this.config.publicBase || this.config.base, data.log_url),
      message: '预览已创建，尚未验证页面运行结果。打开预览后按需查询日志；预览可能执行生成的 Python 代码。' };
  }
}
