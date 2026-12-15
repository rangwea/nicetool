import asyncio
import unittest

from core.i18n import LocaleMiddleware, language, negotiate, template, tr
from examples.demo.order_lookup import load_page


class LocaleTests(unittest.IsolatedAsyncioTestCase):
    def test_cookie_and_browser_preferences(self):
        self.assertEqual(negotiate('zh-CN', 'en', 'en-US'), 'zh-CN')
        self.assertEqual(negotiate('invalid', 'fr, en-GB;q=0.9, zh;q=0.4', 'zh-CN'), 'en-US')
        self.assertEqual(negotiate(None, 'en;q=0,fr', 'zh-CN'), 'zh-CN')
        self.assertEqual(negotiate(None, 'zh-TW, en;q=oops', 'en-US'), 'zh-CN')
        self.assertEqual(negotiate(None, '', 'en-US'), 'en-US')

    async def test_parallel_sessions_and_query_threads(self):
        async def request(locale, kind, status):
            async def app(scope, receive, send):
                await asyncio.sleep(0)
                self.assertEqual(language(), locale)
                self.assertEqual(tr('未知业务字段'), '未知业务字段')
                result = await load_page(1, 10, {'keyword': '', 'status': status})
                self.assertEqual(result.total, 24)
                self.assertEqual(result.rows[0]['status'], status)
                self.assertEqual(template('label="详情" {{ row.title }}'),
                                 'label="Details" {{ row.title }}' if locale == 'en-US'
                                 else 'label="详情" {{ row.title }}')
            headers = [(b'cookie', f'nicetool_language={locale}'.encode())]
            await LocaleMiddleware(app)({'type':kind, 'headers':headers}, None, None)
            self.assertEqual(language(), 'zh-CN')

        await asyncio.gather(request('en-US', 'http', 'Flagged'),
                             request('zh-CN', 'websocket', '异常'))

    async def test_locale_reset_after_exception(self):
        async def app(scope, receive, send):
            self.assertEqual(tr('查询'), 'Search')
            raise RuntimeError
        with self.assertRaises(RuntimeError):
            await LocaleMiddleware(app)({'type':'http', 'headers':[(b'accept-language',b'en')]},None,None)
        self.assertEqual(tr('查询'), '查询')

    def test_catalog_covers_static_labels_and_format_fields(self):
        import ast
        import json
        import re
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        catalog = json.loads((root / 'core/en.json').read_text(encoding='utf-8'))
        for source, target in catalog.items():
            self.assertTrue(target.strip(), source)
            self.assertEqual(source.count('{}'), target.count('{}'), source)
        for folder in ('core', 'public', 'component', 'examples/demo'):
            for path in (root / folder).rglob('*.py'):
                source = path.read_text(encoding='utf-8')
                if 'core.i18n import' not in source and path.name != 'i18n.py':
                    continue
                for call in ast.walk(ast.parse(source)):
                    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                        continue
                    if call.func.id not in ('tr', 'template') or not call.args:
                        continue
                    arg = call.args[0]
                    if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
                        continue
                    keys = [arg.value] if call.func.id == 'tr' else re.findall('[一-龥]+', arg.value)
                    for key in keys:
                        self.assertIn(key, catalog, f'{path}:{call.lineno}')
