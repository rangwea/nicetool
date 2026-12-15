"""Request-scoped UI translations. Chinese source strings are the fallback."""

import json
import re
from contextvars import ContextVar
from pathlib import Path

from nicegui import ui
from starlette.requests import HTTPConnection

from core.settings import settings

_COOKIE = 'nicetool_language'
_locale = ContextVar('nicetool_locale', default='zh-CN')
_EN = json.loads(Path(__file__).with_name('en.json').read_text(encoding='utf-8'))


def negotiate(cookie: str | None, accept: str, default: str) -> str:
    if cookie in ('en-US', 'zh-CN'):
        return cookie
    choice = 'en-US' if default.lower().startswith('en') else 'zh-CN'
    best = 0.0
    for item in accept.lower().split(','):
        tag, _, weight = item.strip().partition(';')
        language = tag.strip().split('-')[0]
        if language not in ('en', 'zh'):
            continue
        try:
            quality = float(weight.strip().removeprefix('q=')) if weight else 1.0
        except ValueError:
            continue
        if best < quality <= 1:
            choice = 'en-US' if language == 'en' else 'zh-CN'
            best = quality
    return choice


class LocaleMiddleware:
    """Bind the locale for both initial pages and NiceGUI event handlers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] not in ('http', 'websocket'):
            return await self.app(scope, receive, send)
        request = HTTPConnection(scope)
        lang = negotiate(request.cookies.get(_COOKIE), request.headers.get('accept-language', ''),
                         settings.nicegui_language)
        token = _locale.set(lang)
        try:
            await self.app(scope, receive, send)
        finally:
            _locale.reset(token)


def language() -> str:
    return _locale.get()


class LocalizedPage(ui.page):
    def resolve_language(self):
        return _locale.get()


def tr(text: str) -> str:
    if language() != 'en-US':
        return text
    if text.startswith('模型服务返回 HTTP '):
        status, _, reason = text.removeprefix('模型服务返回 HTTP ').partition('：')
        return f'Model service returned HTTP {status}: {_EN.get(reason, reason)}'
    return _EN.get(text, text)


def template(text: str) -> str:
    """Translate only literal labels in trusted Vue slots, before binding row data."""
    if _locale.get() == 'zh-CN':
        return text
    text = text.replace(' 条/页', tr(' 条/页'))
    return re.sub(r'[一-龥]+', lambda m: tr(m[0]), text)


def switch_action() -> tuple[str, str]:
    label, target = ('中文', 'zh-CN') if _locale.get() == 'en-US' else ('English', 'en-US')
    return label, f"document.cookie='{_COOKIE}={target}; Path=/; Max-Age=31536000; SameSite=Lax'; location.reload()"


def language_switch():
    label, action = switch_action()
    ui.button(label, icon='language').props('flat dense no-caps').on('click', js_handler=f'() => {{ {action} }}')
