"""NiceTool 统一品牌标识。"""

from nicegui import ui

_LOGO_SVG = """
<svg viewBox="0 0 40 40" role="img" aria-label="NiceTool" xmlns="http://www.w3.org/2000/svg">
  <rect x="1" y="1" width="38" height="38" rx="11" fill="#000"/>
  <path d="M13 28V12l14 16V12" fill="none" stroke="#fff" stroke-width="3.4"
        stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def render_brand_logo(classes: str = "w-9 h-9") -> ui.html:
    """渲染可缩放的 NiceTool 黑底白色 N 标识。"""
    return ui.html(_LOGO_SVG, sanitize=False).classes(
        f"{classes} shrink-0 overflow-hidden"
    )
