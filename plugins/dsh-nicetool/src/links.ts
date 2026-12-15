/** Browser-visible links never accept executable schemes or embedded credentials. */
export function safeHref(value:unknown):string|undefined {
  if(typeof value!=='string')return undefined;
  try{const url=new URL(value);const local=['localhost','127.0.0.1','[::1]'].includes(url.hostname);return (url.protocol==='https:'||(local&&url.protocol==='http:'))&&!url.username&&!url.password?url.href:undefined;}catch{return undefined;}
}
