/** Explicit, read-only live check. No model call, preview, publication, or business execution. */
import { NiceToolApi, connection } from '../src/api.ts';
const api = new NiceToolApi(connection(process.env.NICETOOL_PROD_URL || '',process.env.NICETOOL_PROD_TOKEN || ''));
const result=await api.search('根据快付单号查询对应的履约单号');
const first=result.tools[0];
if (!first || first.tool !== 'demo/order_query') throw new Error('预期工具未首位命中');
if (!first.url) throw new Error('正式工具链接为空');
const [project,name]=first.tool.split('/');
const capability=await api.capability(project,name);
if (!capability.url) throw new Error('能力档案链接为空');
if (capability.capability_status !== 'current') throw new Error('能力档案不是 current');
console.log(JSON.stringify({first:first.tool,status:capability.capability_status,url:first.url}));
