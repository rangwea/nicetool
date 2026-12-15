/** The hosted workbench supplies its request locale. Standalone dsh uses its own language. */
export function localize(zh: string, en: string): string {
  if (typeof document === 'undefined') return zh;
  const locale = document.documentElement.dataset?.nicetoolLanguage || document.documentElement.lang;
  return locale?.toLowerCase().startsWith('en') ? en : zh;
}
