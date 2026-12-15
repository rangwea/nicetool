"""NiceTool 固定应用样式。"""

from nicegui import app, ui

BRAND_COLORS = {
    "primary": "#1677FF",
    "secondary": "#0958D9",
    "tertiary": "#64748B",
    "accent": "#64748B",
    "positive": "#059669",
    "negative": "#DC2626",
    "warning": "#D97706",
    "info": "#0284C7",
}

GLOBAL_CSS = """
<style>
    :root {
        /* Corporate light theme tokens, shared with the existing Quasar components. */
        --app-brand: #1677ff;
        --app-brand-hover: #0958d9;
        --app-brand-pressed: #0958d9;
        --app-brand-soft: #e6f4ff;
        --app-brand-text: #1677ff;
        --app-surface-1: #ffffff;
        --app-surface-2: #fafafa;
        --app-canvas: #f5f5f5;
        --app-ink: #181A2A;
        --app-ink-secondary: #344054;
        --app-ink-muted: #8c8c8c;
        --app-border-strong: #d9d9d9;
        --app-border: #f0f0f0;
        --app-radius-control: 6px;
        --app-radius-card: 8px;
        --app-radius-dialog: 8px;
        --app-shadow-soft: 0 2px 8px rgba(24,26,42,.05);
        --app-shadow-raised: 0 8px 24px rgba(24,26,42,.08), 0 2px 4px rgba(24,26,42,.03);
        --q-primary: #1677FF;
        --q-secondary: #0958D9;
        --q-tertiary: #64748B;
        --q-accent: #64748B;
        --q-positive: #059669;
        --q-negative: #DC2626;
        --q-warning: #D97706;
        --q-info: #0284C7;
        --app-background: #F5F5F5;
        --app-surface: #FFFFFF;
        --app-text: #181A2A;
        --app-primary: #1677FF;
        --app-secondary: #0958D9;
        --app-primary-light: rgba(75, 107, 251, 0.10);
        --app-secondary-light: rgba(75, 107, 251, 0.08);
        --app-primary-soft: rgba(75, 107, 251, 0.10);
        --app-primary-hover: rgba(0, 0, 0, 0.04);
    }

    html, body {
        margin: 0 !important;
        padding: 0 !important;
    }

    body {
        min-height: 100vh;
        background: var(--app-background) !important;
        color: var(--app-text) !important;
        font-family: Inter, ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei",
            "Helvetica Neue", Arial, sans-serif;
    }

    *, *::before, *::after { box-sizing: border-box; }
    .nicegui-content { margin: 0 !important; padding: 0 !important; }

    .app-text-primary { color: var(--app-text) !important; }
    .app-text-secondary { color: var(--app-secondary) !important; }
    .app-bg-primary-light { background-color: var(--app-primary-light) !important; }
    .app-bg-secondary-light { background-color: var(--app-secondary-light) !important; }
    .app-border-primary { border-color: var(--app-primary) !important; }
    .app-border-secondary { border-color: var(--app-secondary) !important; }
    .app-menu-hover:hover { background-color: var(--app-primary-hover) !important; }
    .app-menu-active {
        color: var(--q-primary) !important;
        background-color: var(--app-primary-soft) !important;
        border-left: 4px solid var(--q-primary) !important;
    }

    .nicegui-content .q-card {
        border: 1px solid #F3F4F6;
        border-radius: 8px;
        background: var(--app-surface);
        box-shadow: none;
        transition: border-color 0.15s ease-in-out;
    }
    .nicegui-content .q-card:hover { border-color: #E5E7EB; }

    .nicegui-content .q-btn {
        border-radius: var(--app-radius-control);
        box-shadow: none;
        font-size: 0.875rem;
        font-weight: 500;
        letter-spacing: normal;
        text-transform: none;
        transition: background-color 0.15s ease-in-out,
            border-color 0.15s ease-in-out, color 0.15s ease-in-out;
    }
    .nicegui-content .q-btn:hover,
    .nicegui-content .q-btn:active { box-shadow: none; transform: none; }

    .nicegui-content .q-field--outlined .q-field__control {
        border-radius: var(--app-radius-control);
        background: var(--app-surface);
    }
    .nicegui-content .q-field--outlined .q-field__control::before {
        border-color: #E5E7EB;
    }
    .nicegui-content .q-field--outlined.q-field--focused .q-field__control::before {
        border-color: var(--q-primary);
        border-width: 2px;
    }

    .nicegui-content .q-avatar { background-color: inherit; color: inherit; }
    .nicegui-content .q-avatar.bg-blue-100 { background: #DBEAFE; color: #1E40AF; }
    .nicegui-content .q-avatar.bg-green-100 { background: #DCFCE7; color: #166534; }
    .nicegui-content .q-avatar.bg-purple-100 { background: #F3E8FF; color: #7C2D12; }
    .nicegui-content .q-avatar.bg-orange-100 { background: #FED7AA; color: #9A3412; }
    .nicegui-content .q-avatar.bg-red-100 { background: #FEE2E2; color: #991B1B; }
    .nicegui-content .q-avatar.bg-yellow-100 { background: #FEF3C7; color: #92400E; }
    .nicegui-content .q-avatar.bg-pink-100 { background: #FCE7F3; color: #BE185D; }
    .nicegui-content .q-avatar.bg-indigo-100 { background: #E0E7FF; color: #3730A3; }
    .nicegui-content .q-avatar.bg-gray-100 { background: #F3F4F6; color: #374151; }

    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: rgba(243, 244, 246, 0.5); }
    ::-webkit-scrollbar-thumb { background: #9CA3AF; border-radius: 3px; }
    ::-webkit-scrollbar-thumb:hover { background: #6B7280; }

    .status-badge {
        display: inline-flex;
        align-items: center;
        padding: 0.25rem 0.5rem;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 500;
        line-height: 1;
    }
    .status-success { background: #DCFCE7; color: #166534; }
    .status-warning { background: #FEF3C7; color: #92400E; }
    .status-error { background: #FEE2E2; color: #991B1B; }
    .status-info { background: #DBEAFE; color: #1E40AF; }
    .status-neutral { background: #F3F4F6; color: #374151; }

    /* Scope surface adjustments to platform pages; tool-specific colors keep their meaning. */
    .corporate-page { background: var(--app-canvas) !important; gap: 0; }
    .corporate-page .text-gray-900, .corporate-page .text-gray-800 { color: var(--app-ink); }
    .corporate-page .text-gray-500 { color: var(--app-ink-muted); }
    .corporate-page .border-gray-100 { border-color: var(--app-border); }
    .corporate-page .q-card { border-color: var(--app-border); border-radius: var(--app-radius-card); }
    .corporate-page .q-field--outlined .q-field__control::before { border-color: var(--app-border-strong); }
    .q-btn:focus-visible, a:focus-visible, [role="button"]:focus-visible {
        outline: 2px solid var(--app-ink); outline-offset: 2px;
    }
    .q-btn.bg-primary:hover { background: var(--app-brand-hover) !important; }
    .q-btn.bg-primary:active { background: var(--app-brand-pressed) !important; }
    .nicegui-content .q-field--outlined.q-field--focused .q-field__control::after {
        border-width: 2px; border-color: var(--app-brand);
        border-radius: var(--app-radius-control);
    }
    .corporate-header { min-height: 64px; background: var(--app-surface-1); }
    .corporate-sidebar { background: var(--app-surface-1) !important; }
    .app-menu-active {
        position: relative; border-left: 0 !important;
        color: var(--app-brand-text) !important;
        background: var(--app-brand-soft) !important;
        border-radius: var(--app-radius-control);
    }
    .app-menu-active::before { display: none; }

    .corporate-sidebar .q-expansion-item {
        border: 0 !important; border-radius: 0; background: transparent; box-shadow: none;
    }
    .corporate-sidebar .q-expansion-item > .q-expansion-item__container > .q-item {
        border: 0; border-radius: var(--app-radius-control); min-height: 40px;
        padding: 8px 12px; font-weight: 600; color: var(--app-ink-secondary);
    }
    .corporate-sidebar .q-expansion-item__content { padding: 4px 0 4px 12px; }
    .corporate-sidebar .q-btn { min-height: 36px; font-weight: 400; }
    .corporate-sidebar .q-btn.bg-blue-50 {
        color: var(--app-brand-text) !important;
        background: var(--app-brand-soft) !important;
        box-shadow: none; border-radius: var(--app-radius-control); font-weight: 600;
    }
    .corporate-page .q-table th {
        background: var(--app-surface-2); color: var(--app-ink-secondary);
        font-weight: 600; height: var(--app-table-header-height); border-color: var(--app-border);
    }
    .corporate-page .q-table td { height: var(--app-table-row-height); border-color: var(--app-border); }
    .corporate-page .q-table tbody tr:hover { background: var(--app-canvas); }
    .q-dialog .q-card {
        border: 1px solid var(--app-border); border-radius: var(--app-radius-dialog);
        box-shadow: var(--app-shadow-raised);
    }
    .q-menu { border: 1px solid var(--app-border); border-radius: var(--app-radius-control); box-shadow: var(--app-shadow-raised); }
    .q-item--active { color: var(--app-brand-text); background: var(--app-brand-soft); }
    .corporate-tool-card { border-color: var(--app-border) !important; }
    .corporate-tool-card:hover { border-color: var(--app-border-strong) !important; box-shadow: var(--app-shadow-soft) !important; transform: none !important; }
    .corporate-page .q-badge { font-weight: 400; border-radius: var(--app-radius-control); }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { scroll-behavior: auto !important; transition: none !important; animation: none !important; }
    }
    @media (forced-colors: active) {
        .app-menu-active, .corporate-sidebar .q-btn.bg-blue-50 { outline: 1px solid Highlight; }
        .q-btn:focus-visible, a:focus-visible { outline-color: Highlight; }
    }

    .corporate-admin-content {
        background: var(--app-surface-1); border: 1px solid var(--app-border);
        border-radius: 12px; box-shadow: var(--app-shadow-soft);
        margin: 12px !important;
        width: calc(100% - 24px) !important;
    }
    .corporate-page .q-table__container { border-radius: var(--app-radius-card); }
    .corporate-page .q-card { box-shadow: var(--app-shadow-soft); }
    .corporate-page .q-badge { border-radius: 999px; padding: 4px 9px; line-height: 1.2; }
    .corporate-page .q-field--outlined .q-field__control { background: var(--app-surface-2); }
    .corporate-sidebar .q-btn { padding-top: 8px; padding-bottom: 8px; }
    @media (max-width: 640px) {
        .corporate-admin-content { margin: 12px; width: calc(100% - 24px) !important; }
    }

    .corporate-admin-content .q-card { border: 0 !important; box-shadow: none !important; }
    .corporate-admin-content .q-table__container { border: 1px solid var(--app-border); }
    .corporate-admin-content .text-lg.font-semibold { font-size: 24px; line-height: 32px; letter-spacing: -.02em; }
    .app-menu-active .text-gray-800, .app-menu-active .text-gray-700, .app-menu-active .text-gray-500 {
        color: var(--app-brand-text) !important;
    }
    .corporate-admin-layout { gap: 0 !important; }
    .corporate-admin-content { padding: 20px !important; }
    .corporate-admin-content .q-table td .q-btn {
        min-height: 30px; padding: 4px 10px; margin: 3px;
        font-size: 12px; font-weight: 500; border-radius: 6px;
        background: #f1f4f9; color: #475569 !important;
    }
    .corporate-admin-content .q-table td .q-btn.text-primary {
        background: var(--app-brand-soft); color: var(--app-brand-text) !important;
    }
    .corporate-admin-content .q-table td .q-btn.text-warning {
        background: #fff5e6; color: #a65a08 !important;
    }
    .corporate-admin-content .q-table td .q-btn.text-negative {
        background: #fff0f0; color: #b42318 !important;
    }
    .corporate-admin-content .q-table td .q-btn.text-positive {
        background: #ecfdf3; color: #067647 !important;
    }
    .corporate-admin-content .q-table td .q-btn:hover { filter: brightness(.97); }
    .corporate-admin-content .q-table td .q-btn.q-btn--round {
        min-width: 30px; padding: 4px; background: transparent;
    }
    .corporate-admin-content .q-table td:last-child { white-space: normal; }
    .corporate-admin-content > .q-card { padding-left: 0; padding-right: 0; }
    .corporate-admin-content .text-lg.font-semibold { font-size: 22px; line-height: 30px; }
    /* One continuous work surface: header, filters, then content. */
    .corporate-admin-layout > .nicegui-column:last-child { min-width: 0; }
    .corporate-admin-content {
        min-height: calc(100vh - 24px); border: 0; box-shadow: none;
        padding: 24px !important; align-self: stretch;
    }
    .admin-workspace { gap: 24px !important; min-width: 0; }
    .admin-workspace > .nicegui-row:first-child {
        align-items: flex-start; flex-wrap: wrap; gap: 16px;
    }
    .admin-workspace > .nicegui-row:first-child .q-btn {
        min-height: 36px; padding: 6px 14px;
    }
    .admin-workspace .q-card {
        padding: 0 !important; border-radius: 0 !important;
        background: transparent; gap: 0; overflow: visible;
    }
    .admin-workspace .q-card__section { padding: 0 !important; }
    .admin-workspace .q-table__container {
        border: 0 !important; border-top: 1px solid var(--app-border) !important;
        border-radius: 0; box-shadow: none;
    }
    .admin-workspace .q-table th {
        background: white; height: var(--app-table-header-height); font-size: 13px;
    }
    .admin-workspace .q-table td { height: var(--app-table-row-height); font-size: 13px; }
    .admin-workspace .q-table__bottom {
        min-height: 56px; border-color: var(--app-border); padding: 12px 0;
    }
    .admin-workspace .q-field--outlined .q-field__control { background: white; }
    .admin-workspace .q-field--dense .q-field__control { min-height: 40px; }
    .admin-workspace .text-xs.text-gray-500 { font-size: 13px; line-height: 20px; }
    .admin-workspace-form { max-width: 800px; gap: 20px !important; }
    .admin-workspace-form > .q-field { width: 100%; }
    @media (max-width: 900px) {
        .corporate-admin-content { padding: 20px !important; }
        .admin-workspace { gap: 20px !important; }
    }
    @media (max-width: 640px) {
        .corporate-admin-content { padding: 16px !important; }
        .admin-workspace > .nicegui-row:first-child > .nicegui-row { flex-wrap: wrap; }
    }
    /* Lightweight heading, separate filter card, integrated list toolbar. */
    .corporate-admin-content {
        background: transparent; border-radius: 0; padding: 0 !important;
    }
    .admin-workspace { gap: 12px !important; }
    .admin-workspace > .nicegui-row:first-child { display: contents; }
    .admin-workspace > .nicegui-row:first-child > .nicegui-column:first-child {
        order: -3; width: 100%; padding: 8px 8px 12px;
    }
    .admin-workspace > .nicegui-row:first-child > .nicegui-row,
    .admin-workspace > .nicegui-row:first-child > .q-btn {
        order: -1; align-self: stretch; min-height: 60px;
        padding: 12px 20px; margin-bottom: -12px;
        justify-content: flex-end; background: white;
        border: 1px solid var(--app-border); border-bottom: 0;
        border-radius: 10px 10px 0 0;
    }
    .admin-workspace > .nicegui-row:first-child > .q-btn {
        align-self: flex-end; min-height: 36px; padding: 6px 14px;
        margin: 0; border-radius: 8px;
    }
    .admin-workspace .q-card {
        background: white; padding: 16px 20px !important;
        border: 1px solid var(--app-border) !important; border-radius: 10px !important;
    }
    .admin-workspace .q-card:has(.q-field) { order: -2; }
    .admin-workspace > .nicegui-row:first-child:has(> .nicegui-row) ~ .q-card:not(:has(.q-field)) {
        border-top: 0 !important; border-radius: 0 0 10px 10px !important;
    }
    .admin-workspace .q-table__container { border-top: 1px solid var(--app-border) !important; }
    .corporate-admin-content .text-lg.font-semibold { font-size: 20px; line-height: 28px; }
    .admin-workspace-form {
        background: white; border: 1px solid var(--app-border); border-radius: 10px;
        padding: 20px;
    }
    /* Ant Design visual adaptation for the admin surface only. */
    .corporate-admin-layout {
        --q-primary: #1677ff; --q-secondary: #1677ff;
        --app-brand: #1677ff; --app-brand-hover: #4096ff;
        --app-brand-pressed: #0958d9; --app-brand-soft: #e6f4ff;
        --app-brand-text: #1677ff; --app-canvas: #f5f5f5;
        --app-border: #f0f0f0; --app-border-strong: #d9d9d9;
        --app-ink: #141414; --app-ink-secondary: #434343; --app-ink-muted: #8c8c8c;
        --app-radius-control: 6px; --app-radius-card: 8px;
        background: #f5f5f5 !important;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC',
            'Hiragino Sans GB', 'Microsoft YaHei', Arial, sans-serif;
    }
    .corporate-admin-layout > .nicegui-column:last-child { background: #f5f5f5; }
    .corporate-admin-layout .corporate-sidebar { border-color: #f0f0f0; }
    .corporate-admin-layout .corporate-sidebar .app-menu-active {
        background: #e6f4ff !important; color: #1677ff !important; font-weight: 500;
    }
    .corporate-admin-layout .corporate-sidebar .q-item { min-height: 40px; }
    .corporate-admin-layout .corporate-sidebar .q-item .text-gray-800 { font-weight: 400; }
    .corporate-admin-layout .corporate-sidebar .q-btn.bg-blue-50 {
        background: #e6f4ff !important; color: #1677ff !important;
    }
    .corporate-admin-layout .corporate-admin-content { margin: 16px !important; width: calc(100% - 32px) !important; }
    .corporate-admin-layout .admin-workspace { gap: 16px !important; }
    .corporate-admin-layout .admin-workspace .q-card {
        border: 1px solid #f0f0f0 !important; border-radius: 8px !important;
        padding: 20px 24px !important;
    }
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .nicegui-row {
        margin-bottom: -16px; border-radius: 8px 8px 0 0; border-color: #f0f0f0;
        padding: 16px 24px; min-height: 64px;
    }
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child:has(> .nicegui-row) ~ .q-card:not(:has(.q-field)) {
        border-radius: 0 0 8px 8px !important;
    }
    .corporate-admin-layout .q-btn { font-weight: 400; font-size: 14px; border-radius: 6px; }
    .corporate-admin-layout .admin-workspace .q-btn:not(.q-btn--round) { min-height: 32px; }
    .corporate-admin-layout .q-btn--outline:before { border-color: #d9d9d9; }
    .corporate-admin-layout .q-btn--outline:hover { color: #4096ff !important; }
    .corporate-admin-layout .q-field--dense .q-field__control { min-height: 32px; height: 32px; }
    .corporate-admin-layout .q-field--dense .q-field__marginal { height: 32px; }
    .corporate-admin-layout .q-field__native { font-size: 14px; }
    .corporate-admin-layout .q-field--focused .q-field__control { box-shadow: 0 0 0 2px rgba(5,145,255,.1); }
    .corporate-admin-layout .admin-workspace .q-table th {
        background: #fafafa; color: #262626; height: var(--app-table-header-height); font-size: 14px; font-weight: 600;
    }
    .corporate-admin-layout .admin-workspace .q-table td { font-size: 14px; height: var(--app-table-row-height); border-color: #f0f0f0; }
    .corporate-admin-layout .admin-workspace .q-table tbody tr:hover { background: #fafafa; }
    .corporate-admin-layout .q-table td .q-btn {
        background: transparent !important; color: #1677ff !important;
        padding: 0 5px; margin: 0; min-height: 28px; font-size: 13px;
    }
    .corporate-admin-layout .q-table td .q-btn.text-warning { color: #d48806 !important; }
    .corporate-admin-layout .q-table td .q-btn.text-negative { color: #ff4d4f !important; }
    .corporate-admin-layout .q-badge { border-radius: 4px; font-size: 12px; padding: 2px 7px; }
    .corporate-admin-layout .corporate-admin-content .text-lg.font-semibold { font-size: 20px; font-weight: 600; line-height: 28px; }
    /* Shared Ant-style platform surfaces; embedded tool bodies keep their own layout. */
    .corporate-header { min-height: 56px; border-bottom: 0; }
    .corporate-tool-card {
        background: white; border: 1px solid #f0f0f0 !important;
        border-radius: 8px !important; box-shadow: none !important;
    }
    .corporate-tool-card:hover { border-color: #91caff !important; }
    .corporate-page .q-field--outlined .q-field__control { background: white; }
    .corporate-sidebar .q-expansion-item > .q-expansion-item__container > .q-item {
        font-weight: 500; border-radius: 6px;
    }
    .q-dialog .q-card {
        border-radius: 8px; border-color: #f0f0f0;
        box-shadow: 0 6px 16px rgba(0,0,0,.08), 0 3px 6px rgba(0,0,0,.06);
    }
    .q-dialog .q-btn { min-height: 32px; font-weight: 400; border-radius: 6px; }
    .q-dialog .q-field--outlined .q-field__control { border-radius: 6px; }
    .q-dialog .q-field--outlined .q-field__control::before { border-color: #d9d9d9; }
    .q-dialog .text-lg.font-semibold { font-size: 18px; line-height: 26px; }
    .q-menu { border-color: #f0f0f0; border-radius: 8px; }
    /* Compact platform density. */
    .corporate-admin-layout .corporate-admin-content {
        margin: 12px !important; width: calc(100% - 24px) !important;
        min-height: calc(100vh - 24px);
    }
    .corporate-admin-layout .admin-workspace { gap: 12px !important; }
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .nicegui-column:first-child {
        padding: 0 4px 4px;
    }
    .corporate-admin-layout .admin-workspace .q-card { padding: 12px 16px !important; }
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .nicegui-row {
        padding: 8px 16px; min-height: 48px; margin-bottom: -12px;
    }
    .corporate-admin-layout .admin-workspace .q-table th {
        height: var(--app-table-header-height); padding: 6px 12px; font-size: 13px;
    }
    .corporate-admin-layout .admin-workspace .q-table td {
        height: var(--app-table-row-height); padding: 6px 12px; font-size: 13px;
    }
    .corporate-admin-layout .admin-workspace .q-table__bottom {
        min-height: 40px; padding: 6px 0;
    }
    .corporate-admin-layout .admin-workspace .q-table td .q-btn {
        min-height: 24px; padding: 0 5px; font-size: 12px;
    }
    .corporate-admin-layout .admin-workspace-form { gap: 12px !important; }
    .corporate-page .q-table th { height: var(--app-table-header-height); padding: 6px 12px; }
    .corporate-page .q-table td { height: var(--app-table-row-height); padding: 6px 12px; }
    .corporate-header { min-height: 48px; }
    .corporate-sidebar .q-expansion-item > .q-expansion-item__container > .q-item {
        min-height: 36px; padding-top: 6px; padding-bottom: 6px;
    }
    /* Small control sizing for dense admin workflows. */
    .corporate-admin-layout .admin-workspace .q-btn:not(.q-btn--round),
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .q-btn {
        min-height: 28px; height: 28px; padding: 2px 10px;
        font-size: 12px; line-height: 20px; border-radius: 4px;
    }
    .corporate-admin-layout .admin-workspace .q-btn .q-icon { font-size: 16px; }
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .nicegui-row {
        min-height: 40px; padding: 6px 12px;
    }
    .corporate-admin-layout .admin-workspace .q-field--dense .q-field__control,
    .corporate-admin-layout .admin-workspace .q-field--dense .q-field__marginal {
        min-height: 28px; height: 28px;
    }
    .corporate-admin-layout .admin-workspace .q-field__native,
    .corporate-admin-layout .admin-workspace .q-field__input { font-size: 12px; }
    .corporate-admin-layout .admin-workspace .q-table th {
        height: var(--app-table-header-height); padding: 4px 10px; font-size: 12px;
    }
    .corporate-admin-layout .admin-workspace .q-table td {
        height: var(--app-table-row-height); padding: 4px 10px; font-size: 12px;
    }
    .corporate-admin-layout .admin-workspace .q-table td .q-btn {
        min-height: 22px; height: 22px; padding: 0 4px; font-size: 12px;
    }
    .corporate-admin-layout .admin-workspace .q-table__bottom {
        min-height: 32px; padding: 4px 0; font-size: 12px;
    }
    /* Balanced compact sizing: respect Quasar floating-label geometry. */
    .corporate-admin-layout .admin-workspace .q-btn:not(.q-btn--round),
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .q-btn {
        min-height: 32px; height: 32px; padding: 4px 12px; font-size: 13px;
    }
    .corporate-admin-layout .admin-workspace .q-field--dense .q-field__control,
    .corporate-admin-layout .admin-workspace .q-field--dense .q-field__marginal {
        min-height: 36px; height: 36px;
    }
    .corporate-admin-layout .admin-workspace .q-field__native,
    .corporate-admin-layout .admin-workspace .q-field__input { font-size: 13px; }
    .corporate-admin-layout .admin-workspace .q-field--dense:not(.q-field--float) .q-field__native,
    .corporate-admin-layout .admin-workspace .q-field--dense:not(.q-field--float) .q-field__input {
        padding-top: 0; padding-bottom: 0; min-height: 36px; line-height: 20px;
    }
    .corporate-admin-layout .admin-workspace .q-field--dense.q-field--float .q-field__control,
    .corporate-admin-layout .admin-workspace .q-field--dense.q-field--float .q-field__marginal {
        min-height: 40px; height: 40px;
    }
    .corporate-admin-layout .admin-workspace .q-table th { height: var(--app-table-header-height); font-size: 13px; }
    .corporate-admin-layout .admin-workspace .q-table td { height: var(--app-table-row-height); font-size: 13px; }
    .corporate-admin-layout .admin-workspace .q-table td .q-btn {
        min-height: 26px; height: 26px; padding: 0 5px; font-size: 12px;
    }
    /* Shared action hierarchy and settings panel rhythm. */
    .corporate-admin-layout .admin-workspace .q-btn--outline {
        background: white; color: #434343 !important; border-radius: 6px;
    }
    .corporate-admin-layout .admin-workspace .q-btn--outline:hover {
        color: #1677ff !important;
    }
    .corporate-admin-layout .admin-workspace .q-btn--outline:hover:before { border-color: #1677ff; }
    .corporate-admin-layout .admin-workspace .q-btn.bg-primary { border-radius: 6px; }
    .corporate-admin-layout .ai-settings-panel {
        max-width: 760px; padding: 20px 24px; gap: 16px !important;
        background: white; border: 1px solid #f0f0f0; border-radius: 8px;
    }
    .ai-settings-panel > .text-lg { margin-bottom: -8px; }
    .ai-settings-panel > .q-field { width: 100%; }
    .ai-settings-panel .ai-settings-help {
        padding: 10px 12px; background: #fafafa; border-radius: 6px;
        width: 100%; line-height: 20px; color: #595959;
    }
    .ai-settings-panel .ai-settings-actions {
        padding-top: 16px; border-top: 1px solid #f0f0f0; align-items: center;
    }
    .ai-settings-panel .q-field__control-container { padding-top: 0 !important; }
    .ai-settings-panel .q-toggle { margin-left: -8px; }
    .admin-workspace > .nicegui-row:first-child > .nicegui-column:first-child { order: -5; }
    .admin-workspace > .grid { order: -4 !important; }
    .admin-workspace > .nicegui-refreshable:has(.q-field),
    .admin-workspace > .q-card:has(.q-field) { order: -3; }
    .admin-workspace > .nicegui-row:first-child > .nicegui-row,
    .admin-workspace > .nicegui-row:first-child > .q-btn { order: -2 !important; }
    .admin-tools-workspace > .nicegui-row:first-child { display: flex !important; order: -5; }
    .admin-tools-workspace > .nicegui-row:first-child > .nicegui-column:first-child { width: auto; padding: 0; }
    .corporate-admin-layout .admin-tools-workspace > .nicegui-row:first-child > .q-btn { order: 0 !important; }
    /* Tool workspace is rendered in a portal outside the admin root. */
    .q-dialog .tool-workspace-dialog {
        padding: 0; gap: 0; border: 0; border-radius: 0; background: #f5f5f5;
        color: #262626; box-shadow: none;
    }
    .tool-workspace-header {
        background: white; min-height: 64px; padding: 12px 20px;
        border-color: #f0f0f0; flex-shrink: 0;
    }
    .tool-workspace-header .text-lg { font-size: 18px; line-height: 26px; }
    .tool-workspace-header .text-sm { font-size: 12px; color: #8c8c8c; }
    .tool-workspace-dialog .tool-workspace-body { padding: 16px 20px; gap: 12px; }
    .tool-workspace-section {
        background: white; border: 1px solid #f0f0f0; border-radius: 8px;
        padding: 12px 16px; gap: 10px;
    }
    .tool-workspace-section > .nicegui-row:first-child { flex-wrap: wrap; }
    .tool-workspace-section .text-sm.font-semibold { font-size: 14px; font-weight: 600; }
    .tool-workspace-section .text-gray-600 { font-size: 12px; color: #8c8c8c; overflow-wrap: anywhere; }
    .tool-workspace-dialog .q-table__container { box-shadow: none; border-radius: 0; width: 100%; }
    .tool-workspace-dialog .q-table th {
        background: #fafafa; height: var(--app-table-header-height); padding: 6px 10px;
        font-size: 13px; font-weight: 600; border-color: #f0f0f0;
    }
    .tool-workspace-dialog .q-table td {
        height: var(--app-table-row-height); padding: 6px 10px; font-size: 13px; border-color: #f0f0f0;
    }
    .tool-workspace-dialog .q-table__bottom { min-height: 36px; padding: 4px 0; font-size: 12px; }
    .tool-workspace-dialog .q-badge { border-radius: 4px; font-size: 12px; padding: 2px 6px; }
    .tool-workspace-dialog .q-btn { font-size: 13px; min-height: 30px; }
    .tool-workspace-dialog .q-btn-toggle {
        border: 1px solid #d9d9d9; border-radius: 6px; overflow: hidden; box-shadow: none;
    }
    .tool-workspace-dialog .q-btn-toggle .q-btn { padding: 2px 12px; border-radius: 0; }
    .tool-workspace-dialog .q-btn-toggle .q-btn:not(.bg-primary) { background: white !important; color: #595959 !important; }
    .tool-workspace-dialog .q-btn--round { min-width: 28px; width: 28px; height: 28px; min-height: 28px; color: #8c8c8c !important; }
    .tool-workspace-dialog .q-btn--round .q-icon { font-size: 18px; }
    .q-dialog .tool-workspace-dialog .q-btn-toggle .q-btn.bg-grey-3.text-white {
        color: #595959 !important; background-color: white !important;
    }
    /* Consistent filter height and empty-state surface. */
    .corporate-admin-layout .admin-workspace:not(.ai-settings-panel) .q-field--dense .q-field__control,
    .corporate-admin-layout .admin-workspace:not(.ai-settings-panel) .q-field--dense .q-field__marginal {
        height: 40px !important; min-height: 40px !important;
    }
    .admin-workspace > .nicegui-column.items-center.py-10,
    .admin-workspace .admin-empty-state {
        background: white; border: 1px solid #f0f0f0; border-radius: 8px;
        min-height: 200px; justify-content: center; padding: 32px 16px;
    }
    .operations-menu-row { padding: 10px 16px; min-height: 54px; gap: 12px; border-radius: 8px; }
    .operations-menu-row .q-btn { min-height: 28px; padding: 2px 8px; }
    .operations-menu-workspace > .nicegui-row:first-child { display: flex !important; order: -5; }
    .operations-menu-workspace > .nicegui-row:first-child > .nicegui-column:first-child { width: auto; padding: 0; }
    .corporate-admin-layout .operations-menu-workspace > .nicegui-row:first-child > .q-btn { order: 0 !important; }
    /* Pagination remains Quasar-driven, with consistent compact controls. */
    .corporate-admin-layout .admin-workspace .q-table__bottom,
    .tool-workspace-dialog .q-table__bottom {
        min-height: 48px; padding: 8px 0; gap: 12px; color: #595959;
        border-top: 1px solid #f0f0f0; font-size: 13px;
    }
    .q-table__bottom .q-table__control { gap: 8px; }
    .q-table__bottom .q-table__select { margin: 0 8px; }
    .corporate-admin-layout .admin-workspace .q-table__bottom .q-field__control,
    .corporate-admin-layout .admin-workspace .q-table__bottom .q-field__marginal,
    .tool-workspace-dialog .q-table__bottom .q-field__control,
    .tool-workspace-dialog .q-table__bottom .q-field__marginal {
        min-height: 30px !important; height: 30px !important;
    }
    .q-table__bottom .q-field__control { padding: 0 8px; border: 1px solid #d9d9d9; border-radius: 6px; }
    .q-table__bottom .q-field__native { min-height: 28px !important; padding: 0 !important; align-items: center; font-size: 13px; }
    .q-table__bottom .q-field__control-container { padding: 0 !important; }
    .q-table__bottom .q-btn {
        min-width: 28px; min-height: 28px; width: 28px; height: 28px;
        border: 1px solid #d9d9d9; border-radius: 6px; color: #595959;
    }
    .q-table__bottom .q-btn .q-icon { font-size: 18px; }
    .q-table__bottom .q-btn.disabled { background: #fafafa; color: #bfbfbf; }
    .q-table__bottom .q-field__control {
        border: 0 !important; background: transparent !important;
        padding: 0 4px; border-radius: 0; box-shadow: none !important;
    }
    .q-table__bottom .q-field__control::before,
    .q-table__bottom .q-field__control::after { border: 0 !important; }
    .ant-table-pagination { gap: 12px; flex-wrap: wrap; }
    .ant-pagination-total { color: #8c8c8c; font-size: 12px; }
    .corporate-admin-layout .admin-workspace .ant-table-pagination .q-pagination .q-btn {
        min-width: 28px; width: 28px; min-height: 28px; height: 28px;
        padding: 0; margin: 0 3px; border: 1px solid #d9d9d9;
        border-radius: 5px; background: white !important; color: #595959 !important;
        font-size: 12px;
    }
    .corporate-admin-layout .admin-workspace .ant-table-pagination .q-pagination .q-btn[aria-current="true"],
    .corporate-admin-layout .admin-workspace .ant-table-pagination .q-pagination .q-btn[aria-current="page"],
    .corporate-admin-layout .admin-workspace .ant-table-pagination .q-pagination .q-btn.bg-primary {
        color: #1677ff !important; border-color: #1677ff; font-weight: 600;
    }
    .ant-page-size { min-width: 88px; }
    .ant-table-pagination .q-field__control { border: 0 !important; }
    /* Reference layout: heading / existing summary / filters / content toolbar. */
    .corporate-admin-layout .operations-menu-workspace > .nicegui-row:first-child {
        display: contents !important;
    }
    .corporate-admin-layout .operations-menu-workspace > .nicegui-row:first-child > .nicegui-column:first-child {
        width: 100%; padding: 0 4px 4px;
    }
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .admin-content-actions,
    .corporate-admin-layout .operations-menu-workspace > .nicegui-row:first-child > .admin-content-actions {
        order: -2 !important; width: 100%; align-self: stretch;
        justify-content: flex-end; padding: 8px 16px; margin-bottom: -12px;
        min-height: 48px; background: white; border: 1px solid #f0f0f0;
        border-bottom: 0; border-radius: 8px 8px 0 0;
    }
    .admin-workspace > .nicegui-row:first-child:has(.admin-content-actions) ~ .q-card:not(:has(.q-field)) {
        border-top: 0 !important; border-radius: 0 0 8px 8px !important;
    }
    .admin-content-card > .admin-empty-state,
    .admin-content-card > .nicegui-column.items-center.py-10 {
        border: 0 !important; border-radius: 0; min-height: 200px;
    }
    .admin-content-card .operations-menu-row {
        border: 0; border-bottom: 1px solid #f0f0f0; border-radius: 0; width: 100%;
    }
    .admin-content-card .operations-menu-row:last-child { border-bottom: 0; }
    .admin-workspace > .bg-gray-50 { order: -1; }
    /* All content-toolbar actions share the datasource action dimensions. */
    .corporate-admin-layout .admin-workspace > .nicegui-row:first-child > .nicegui-row .q-btn,
    .corporate-admin-layout .admin-workspace .admin-content-actions .q-btn {
        height: 32px !important; min-height: 32px !important;
        padding: 4px 12px !important; font-size: 13px !important;
        font-weight: 400; line-height: 20px; border-radius: 6px !important;
        letter-spacing: normal;
    }
    .corporate-admin-layout .admin-workspace .admin-content-actions .q-btn .q-icon {
        font-size: 16px;
    }
    .nicegui-content .q-avatar.bg-blue-600 { background: var(--app-brand); }
    /* Shared compact table styling also covers dialogs rendered outside the admin shell. */
    .admin-unified-table .q-table th { height: var(--app-table-header-height) !important; padding: 6px 12px !important; font-size: 13px !important; background: #fafafa; border-color: #f0f0f0; }
    .admin-unified-table .q-table td { height: var(--app-table-row-height) !important; padding: 4px 12px !important; font-size: 13px !important; border-color: #f0f0f0; }
    .admin-unified-table .q-table td .q-btn { min-height: 24px !important; font-size: 13px !important; padding: 2px 6px !important; }
    .admin-unified-table .ant-table-pagination .q-pagination .q-btn { width: 28px !important; min-width: 28px !important; height: 28px !important; min-height: 28px !important; padding: 0 !important; margin: 0 3px; border: 1px solid #d9d9d9; border-radius: 5px; background: white; color: #595959; }
    .admin-unified-table .ant-table-pagination .q-pagination .q-btn[aria-current] { border-color: #1677ff; color: #1677ff; }
    .admin-unified-table .q-table__bottom { min-height: 44px; padding: 8px 0; }
    .corporate-admin-layout .admin-workspace .q-btn:not(.q-btn--round):not(.q-pagination .q-btn):not(.q-table .q-btn) { min-height: 32px; padding: 4px 12px; font-size: 13px; border-radius: 6px; letter-spacing: normal; }
    /* Wide, grouped admin forms: labels stay above their controls. */
    .q-dialog .admin-form-dialog { width: 920px !important; max-width: calc(100vw - 48px) !important; max-height: calc(100vh - 48px) !important; padding: 20px !important; gap: 12px !important; position: relative; border-radius: 8px !important; overflow-y: auto; }
    .admin-form-dialog > .q-card__section { padding: 0 !important; width: 100%; }
    .admin-form-dialog > .q-card__section:first-child { padding-bottom: 12px !important; }
    .admin-form-dialog > .q-card__section:first-child,
    .admin-form-dialog > .nicegui-label:first-child { border-bottom: 1px solid #f0f0f0; padding: 0 40px 12px 0 !important; margin: 0 !important; width: 100%; font-size: 18px !important; font-weight: 600; }
    .admin-form-dialog .nicegui-column { gap: 12px; }
    .admin-form-dialog.admin-form-grid, .admin-form-dialog .admin-form-grid { display: grid !important; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 16px !important; width: 100%; }
    .admin-form-grid > * { grid-column: 1 / -1; min-width: 0; width: 100% !important; }
    .admin-form-grid > .admin-form-half { grid-column: auto; }
    .admin-form-dialog .admin-form-field { width: 100%; margin: 0; }
    .admin-form-dialog .admin-form-section { font-size: 14px; font-weight: 600; color: #262626; border-left: 3px solid #1677ff; padding-left: 8px; margin-top: 4px; }
    .admin-form-dialog .admin-form-actions { display: flex !important; grid-column: 1 / -1; justify-content: flex-end; gap: 8px !important; width: 100%; border-top: 1px solid #f0f0f0; padding: 12px 0 0 !important; margin-top: 4px !important; }
    .admin-form-dialog .admin-form-actions .q-btn { min-height: 32px !important; height: 32px; padding: 4px 16px !important; font-size: 13px; border-radius: 6px; }
    .admin-form-dialog .admin-form-close { position: absolute; top: 18px; right: 18px; width: 28px; min-width: 28px; height: 28px; min-height: 28px; color: #8c8c8c; }
    @media(max-width: 640px) { .q-dialog .admin-form-dialog { max-width: calc(100vw - 24px) !important; padding: 20px !important; } .admin-form-dialog .admin-form-grid { grid-template-columns: minmax(0, 1fr); } }
    .admin-form-overlay .q-dialog__inner { align-items: flex-start; padding-top: 48px; }
    .admin-form-dialog .admin-form-grid.px-4 { padding-left: 0 !important; padding-right: 0 !important; }
    .admin-form-dialog .admin-form-actions { position: sticky; bottom: -20px; background: white; z-index: 2; padding-bottom: 4px !important; }
    .admin-form-dialog .admin-form-close { color: #8c8c8c !important; width: 28px !important; min-width: 28px !important; right: 18px !important; }
    .admin-form-dialog > .nicegui-label:first-child { font-size: 18px !important; }
    .q-dialog .admin-form-dialog.admin-form-single { width: 560px !important; }
    .admin-form-single .admin-form-grid { display: flex !important; flex-direction: column; }
    .admin-form-single > .nicegui-column { padding: 0 !important; }
    .admin-form-single .admin-form-half { width: 100% !important; }
    .admin-form-dialog .admin-form-section { margin-top: 0; }
    .admin-content-card > .admin-content-actions { margin-bottom: 12px; }
    .admin-form-dialog > .admin-form-header { display: flex !important; align-items: center; flex-wrap: nowrap; gap: 12px; min-height: 28px; margin: 0; padding: 0 !important; }
    .admin-form-dialog .admin-form-header > .admin-form-title { margin: 0 !important; padding: 0 !important; font-size: 18px !important; font-weight: 600; line-height: 28px !important; }
    .admin-form-dialog .admin-form-header > .admin-form-close { position: relative !important; inset: auto !important; flex-shrink: 0; margin: 0; padding: 0; min-height: 28px !important; height: 28px !important; }
    /* Platform and generated-tool baseline. Admin keeps its existing layout hooks. */
    :root { --app-space: 12px; --app-control-height: 30px; --app-field-height: 38px; --app-table-row-height: 33px; }
    .app-workspace { gap: var(--app-space); color: var(--app-ink); }
    .app-page-title { font-size: 20px; line-height: 28px; font-weight: 600; color: var(--app-ink); }
    .app-page-description { font-size: 13px; line-height: 20px; color: var(--app-ink-muted); }
    .app-workspace .q-card { border-radius: var(--app-radius-card); border-color: var(--app-border); box-shadow: none; }
    .app-workspace .q-btn:not(.q-btn--round):not(.q-table .q-btn):not(.q-pagination .q-btn),
    .app-operations-header .q-btn { min-height: 32px; font-size: 13px; padding: 4px 12px; border-radius: 6px; letter-spacing: normal; }
    .app-workspace .q-field--dense:not(.q-textarea) .q-field__control,
    .app-workspace .q-field--dense:not(.q-textarea) .q-field__marginal { height: 40px; min-height: 40px; }
    .app-workspace .q-field__native, .app-workspace .q-field__input { font-size: 13px; }
    .app-search-card { padding: 12px 16px; width: 100%; background: white; border: 1px solid var(--app-border); border-radius: 8px; }
    .app-search-card > .q-card__section { padding: 0; }
    .app-summary { gap: 1px; background: #e5e7eb; border-radius: 8px; overflow: hidden; }
    .app-summary-item { background: white; padding: 8px 12px; }
    .app-summary-label { color: var(--app-ink-muted); font-size: 12px; line-height: 20px; }
    .app-summary-value { color: var(--app-ink); font-size: 14px; line-height: 20px; font-weight: 600; }
    .app-empty-state { min-height: 200px; padding: 32px 16px; justify-content: center; text-align: center; background: white; border-radius: 8px; }
    .app-user-page .corporate-tool-card { border-radius: 8px; box-shadow: none !important; transform: none !important; }
    .app-user-page .corporate-tool-card:hover { border-color: #91caff !important; }
    .app-user-page .corporate-header { min-height: 56px; }
    .app-operations-page .corporate-sidebar .q-expansion-item { border: 0; box-shadow: none; border-radius: 6px; }
    .app-operations-page .corporate-sidebar .q-expansion-item__container > .q-item { min-height: 36px; padding: 8px 12px; border: 0; }
    .app-operations-header { min-height: 56px; padding: 12px 16px; }
    .app-operations-page .app-empty-state { margin: 12px; width: calc(100% - 24px); }
    .app-user-page .corporate-tool-card { padding: 0 !important; }
    .app-workspace .q-table th { height: var(--app-table-header-height); padding: 4px 12px; font-size: 13px; background: #fafafa; }
    .app-workspace .q-table td { height: var(--app-table-row-height); padding: 4px 12px; font-size: 13px; }
    .app-workspace .admin-content-card > .admin-content-actions { margin-bottom: 12px; }
    /* Keep generated-tool content surfaces identical to the style playground. */
    .app-workspace .admin-content-card { padding: 12px 16px !important; gap: 0; }
    .admin-content-card .admin-unified-table { border: 0 !important; border-radius: 0 !important; }
    .admin-unified-table .q-table .q-badge { border-radius: 4px !important; }
    /* Unified density baseline, 2026-12-04. Selected compact standard: 33px rows and 31px headers. */
    :root { --app-table-header-height: 31px; --app-table-action-height: 24px; --app-table-action-font: 12px; }
    :is(.admin-unified-table, .app-workspace, .admin-workspace, .tool-workspace-dialog) .q-table th {
        height: var(--app-table-header-height) !important; padding: 3px 12px !important; font-size: 13px !important;
    }
    :is(.admin-unified-table, .app-workspace, .admin-workspace, .tool-workspace-dialog) .q-table td {
        height: var(--app-table-row-height) !important; padding: 3px 12px !important; font-size: 13px !important;
    }
    :is(.admin-unified-table, .app-workspace, .admin-workspace, .tool-workspace-dialog) .q-table td .q-btn {
        height: var(--app-table-action-height) !important; min-height: var(--app-table-action-height) !important;
        padding: 0 6px !important; font-size: var(--app-table-action-font) !important; line-height: 20px !important;
    }
    :is(.admin-unified-table, .app-workspace, .admin-workspace, .tool-workspace-dialog) .q-table td .q-btn.q-btn--round {
        min-width: 24px !important; width: 24px !important; padding: 0 !important;
    }
    :is(.admin-unified-table, .app-workspace, .admin-workspace, .tool-workspace-dialog) .q-table td .q-btn .q-icon { font-size: 16px !important; }
    /* Selected compact controls across platform pages and generated tools. */
    .corporate-admin-layout .admin-workspace .q-btn:not(.q-btn--round):not(.q-table .q-btn):not(.q-pagination .q-btn),
    .app-workspace .q-btn:not(.q-btn--round):not(.q-table .q-btn):not(.q-pagination .q-btn),
    .admin-form-dialog .admin-form-actions .q-btn,
    .landing-page .landing-button {
        height: var(--app-control-height) !important; min-height: var(--app-control-height) !important;
        padding: 3px 10px !important; font-size: 12px !important; line-height: 20px;
    }
    .corporate-admin-layout .admin-workspace .q-field--dense:not(.q-textarea):not(.ant-page-size):not(.q-table__select) :is(.q-field__control, .q-field__marginal),
    .app-workspace .q-field--dense:not(.q-textarea):not(.ant-page-size):not(.q-table__select) :is(.q-field__control, .q-field__marginal),
    .admin-form-dialog .q-field--dense:not(.q-textarea) :is(.q-field__control, .q-field__marginal) {
        height: var(--app-field-height) !important; min-height: var(--app-field-height) !important;
    }
    /* A floating label and its value must both fit inside the 38px field. */
    .corporate-admin-layout .ai-settings-panel .q-field--dense.q-field--float .q-field__native {
        height: var(--app-field-height); min-height: var(--app-field-height);
        padding: 16px 0 4px; line-height: 18px; box-sizing: border-box;
    }
    .corporate-admin-layout .ai-settings-panel .q-field--dense.q-field--float .q-field__label {
        top: 8px; line-height: 16px;
    }
    .corporate-admin-layout .ai-settings-panel .q-select.q-field--float .q-field__input {
        height: 18px; min-height: 18px; padding: 0; line-height: 18px;
    }
    /* Portal dialogs also include value editors, confirmations, and tool details. */
    .q-dialog .q-btn:not(.q-btn--round):not(.q-table .q-btn):not(.q-pagination .q-btn) {
        height: var(--app-control-height) !important; min-height: var(--app-control-height) !important;
        padding: 3px 10px !important; font-size: 12px !important; line-height: 20px;
    }
    .q-dialog .q-field--dense:not(.q-textarea):not(.ant-page-size):not(.q-table__select) :is(.q-field__control, .q-field__marginal) {
        height: var(--app-field-height) !important; min-height: var(--app-field-height) !important;
    }
    /* Operations uses the admin sidebar density and content hierarchy. */
    .app-operations-page .operations-brand-bar { min-height: 61px; }
    .app-operations-page .operations-menu-group { margin: 0 !important; padding: 0 !important; border: 0 !important; }
    .app-operations-page .operations-menu-group > .q-expansion-item__container > .q-item {
        min-height: 40px; height: 40px; padding: 8px 10px; font-size: 13px; font-weight: 500; border-radius: 6px;
    }
    .app-operations-page .operations-menu-group .q-item__section--avatar { min-width: 28px; padding-right: 10px; }
    .app-operations-page .operations-menu-group .q-item .q-icon { font-size: 18px; }
    .app-operations-page .operations-menu-group .q-expansion-item__content { padding: 0 0 4px 12px; }
    .app-operations-page .corporate-sidebar .operations-menu-item { min-height: 36px; height: 36px; margin: 2px 0; padding: 6px 10px; font-size: 13px; border-radius: 6px; }
    .app-operations-page .operations-menu-item .q-icon { font-size: 16px; margin-right: 8px; }
    .app-operations-page .app-operations-header { background: var(--app-canvas); min-height: 72px; padding: 16px 16px 12px; border: 0; }
    .operations-open-link { display: inline-flex; align-items: center; height: 30px; padding: 3px 10px; border: 1px solid #d9d9d9; border-radius: 6px; background: white; color: #595959; font-size: 12px; }
    .operations-open-link:hover { color: var(--app-brand); border-color: var(--app-brand); }
    .operations-content-card { margin: 0 12px 12px; width: calc(100% - 24px); overflow: hidden; border: 1px solid var(--app-border); border-radius: 8px; background: white; }
    .app-operations-page .operations-menu-group .nicegui-expansion-content { padding: 0 !important; gap: 0; }
    .app-operations-page .operations-menu-group > .q-expansion-item__container > .q-item { height: 36px; min-height: 36px; padding-top: 6px; padding-bottom: 6px; }
    .app-operations-page .operations-menu-group .q-expansion-item__content { padding: 0 0 2px 24px; }
    .app-operations-page .operations-menu-group .nicegui-expansion-content { padding: 0 !important; gap: 0 !important; }
    .app-operations-page .corporate-sidebar .operations-menu-item { height: 32px; min-height: 32px; margin: 0; padding: 4px 10px; }
    .operations-tabs { margin: 0 12px 8px; width: calc(100% - 24px); padding: 0; min-height: 32px; }
    .operations-tab { flex-shrink: 0; gap: 2px; padding: 0 4px 0 0; border: 1px solid #e5e7eb; border-radius: 6px; background: white; }
    .operations-tab-active { border-color: #91caff; background: #e6f4ff; }
    .operations-tab .operations-tab-label { min-height: 30px !important; height: 30px; padding: 3px 10px; font-size: 12px; color: #595959; }
    .operations-tab-active .operations-tab-label { color: #1677ff; }
    .operations-tab .operations-tab-close { width: 20px; min-width: 20px; height: 20px; min-height: 20px; padding: 0; color: #8c8c8c; }
    .operations-tab .operations-tab-close .q-icon { font-size: 14px; }
    .app-operations-page .operations-menu-group > .q-expansion-item__container > .q-item,
    .app-operations-page .corporate-sidebar .operations-menu-item { font-size: 14px; font-weight: 500; }
    .operations-tabs { margin: 0; width: 100%; min-height: 48px; padding: 8px 12px; background: white; border-bottom: 0; flex-shrink: 0; }
    .app-content-loading { min-height: min(48vh, 420px); color: var(--app-ink-muted); }
    .workspace-management-page > .workspace-page-heading { order: -10 !important; }
    .workspace-management-page > .admin-content-card { order: 0 !important; }
    .workspace-menu-dialog { max-height: 90vh; overflow-y: auto; }
    .workspace-menu-tree .workspace-tree-group { margin: 0 !important; }
    .workspace-menu-tree .q-expansion-item__container > .q-item { min-height: 44px; padding: 6px 12px; background: #fafafa; }
    .workspace-menu-tree .nicegui-expansion-content { padding: 0 12px 0 20px; gap: 0; }
    .workspace-tree-children { border-left: 1px solid var(--app-border); padding-left: 12px; }
    .workspace-tree-menu + .workspace-tree-menu { border-top: 1px solid var(--app-border); }
    .workspace-menu-tree .q-btn:not(.q-btn--round) { min-height: 24px; padding: 0 6px; font-size: 12px; }
    .admin-tool-list-table .q-table td.tool-list-actions {
        white-space: nowrap; width: 1%;
    }
    .admin-tool-list-table .tool-list-action-buttons {
        display: flex; flex-wrap: nowrap; align-items: center; justify-content: center; gap: 2px;
    }
    .admin-tool-list-table .tool-list-action-buttons > .q-btn { flex-shrink: 0; }
    /* Workspace navigation: neutral idle items and arrows, blue active item. */
    .app-operations-page .corporate-sidebar .operations-menu-item:not(.bg-blue-50) {
        color: #606266 !important;
    }
    .app-operations-page .corporate-sidebar .operations-menu-item.bg-blue-50 {
        color: #1677ff !important; background: #e8f3ff !important;
    }
    .app-operations-page .operations-menu-group > .q-expansion-item__container > .q-item .q-icon {
        color: #6b7280 !important;
    }
    .market-tool-card { border: 1px solid var(--app-border); border-radius: var(--app-radius-card); box-shadow: none; }
    .market-tool-description { min-height: 40px; overflow-wrap: anywhere; color: var(--app-ink-secondary); }
    .market-view-toggle { border: 1px solid var(--app-border); border-radius: 6px; overflow: hidden; }
    .market-view-toggle .q-btn { border-radius: 0 !important; }
</style>
"""


def apply_app_styles() -> None:
    """应用固定品牌色、全局 CSS 和组件默认值。"""
    app.config.quasar_config["brand"].update(BRAND_COLORS)

    field_props = 'outlined dense color="primary" bg-color="white"'
    for element in (ui.input, ui.textarea, ui.number, ui.select, ui.date_input):
        element.default_props(field_props)
        element.default_classes("rounded-md transition-colors duration-150")

    ui.button.default_props("unelevated no-caps")
    ui.button.default_classes(
        "rounded-md font-medium tracking-wide transition-colors duration-150"
    )
    ui.card.default_props("flat")
    ui.card.default_classes("rounded-lg border border-gray-100 shadow-none")
    ui.checkbox.default_props('color="primary"')
    ui.radio.default_props('color="primary"')
    ui.switch.default_props('color="primary"')
    ui.avatar.default_props('color=""')
    ui.expansion.default_props(
        'header-class="rounded-t-lg border-b border-gray-100" '
        'expand-icon-class="text-primary"'
    )
    ui.expansion.default_classes(
        "rounded-lg border border-gray-100 shadow-none overflow-hidden mb-4"
    )

    ui.add_head_html(GLOBAL_CSS, shared=True)
