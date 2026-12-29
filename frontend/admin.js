function adminState(t, run) {
  const { reactive, computed, watch } = Vue
  const base = 'web/admin/',
    config = 'workspaces/admin/config'
  const wide = window.matchMedia('(min-width: 900px)')
  const state = reactive({
    pinActions: wide.matches,
    kind: 'members',
    filter: '',
    page: 1,
    size: 10,
    order: {},
    project: '',
    tags: [],
    eventFilter: 'all',
    versionPage: 1,
    previewTitle: '',
    replaceKey: false,
    sample: true, sampleDialog: false, sampleType: 'success', sampleQuery: '', sampleText: 'NiceTool',
    model: {},
    hasKey: false,
    modelIds: [],
    editing: false,
    advanced: false,
    inspecting: false,
    configuring: false,
    reading: false,
    rowId: 0,
    rows: [],
    fields: {},
    record: {},
    detail: {},
    space: {},
    groups: [],
    items: [],
    members: [],
    allTools: [],
    collapsed: [], draft: {name:''}, menuEditing: false, menuSaving: false,
    caption: '',
    text: '',
    sections: {
      members: t('用户管理', 'Users'),
      sources: t('数据源管理', 'Data sources'),
      tools: t('工具管理', 'Tools'),
      spaces: t('工作台管理', 'Workspaces'),
      enums: t('枚举管理', 'Enums'),
      variables: t('变量管理', 'Variables'),
      environments: t('CLI 环境', 'CLI environments'),
      model: t('AI 模型', 'AI models'),
      previews: t('预览日志', 'Preview logs'),
      style: t('风格调试', 'Style preview'),
    },
    columns: {
      members: ['username', 'email', 'role', 'is_active'],
      sources: ['name', 'type', 'host', 'port', 'database', 'is_active'],
      tools: ['display_name', 'project', 'creator', 'tags', 'current_version', 'versions_count'],
      spaces: ['name', 'description', 'public', 'enabled'],
      enums: ['name', 'description', 'values'],
      variables: ['key', 'remark', 'updated_at'],
      environments: ['name', 'url', 'token_env', 'production', 'is_default', 'enabled'],
      previews: ['type', 'username', 'tool_name', 'title', 'file_size', 'log_size', 'created_at'],
    },
    labels: Object.fromEntries(
      Object.entries({
        username: '用户名',
        email: '邮箱',
        charset: '字符集', pool_size: '连接池大小', max_overflow: '最大溢出连接数',
        pool_timeout: '连接超时（秒）', pool_recycle: '连接回收（秒）',
        auth_source: '认证数据库', replica_set: '副本集', timezone: '时区',
        min_pool_size: '最小连接池大小', max_pool_size: '最大连接池大小',
        url: '服务地址', key: '变量名',
        role: '角色',
        is_active: '启用',
        projects: '项目授权',
        type: '类型',
        name: '名称',
        host: '主机',
        port: '端口',
        database: '数据库',
        password: '密码',
        description: '描述',
        display_name: '工具',
        project: '项目',
        creator: '作者',
        tags: '标签',
        current_version: '当前版本',
        versions_count: '版本数',
        public: '全员可见',
        enabled: '启用',
        user_ids: '指定用户',
        sort_order: '排序',
        icon: '图标',
        values: '枚举值',
        value: '变量值',
        remark: '备注',
        updated_at: '更新时间',
        production: '生产环境',
        is_default: '默认环境',
        token_env: '令牌环境变量',
        tool_name: '工具标识',
        title: '标题',
        file_size: '代码大小',
        log_size: '日志大小',
        created_at: '创建时间',
      }).map(([k, v]) => [k, t(v, k.replaceAll('_', ' '))]),
    ),
  })
  const s = state
  const onWidth = () => { s.pinActions = wide.matches }
  wide.addEventListener('change', onWidth)
  Vue.onUnmounted(() => wide.removeEventListener('change', onWidth))
  s.simpleForm = computed(()=>Object.keys(s.fields).length<=4 && s.kind!=='enums')
  s.editable = computed(() => !['tools', 'model', 'previews', 'style'].includes(s.kind))
  s.events = computed(() => (s.detail.events || []).filter(e => {
    if (s.eventFilter === 'failed') return !e.success
    if (s.eventFilter === 'system') return e.actor_type === 'system'
    return s.eventFilter === 'all' || e.action_group === s.eventFilter
  }))
  s.filtered = computed(() => {
    const result = s.rows.filter(
      (r) =>
        (s.kind === 'previews' ? (r.token || '') : JSON.stringify(Object.values(r))).toLowerCase().includes(s.filter.toLowerCase()) &&
        (r.title || '').toLowerCase().includes(s.previewTitle.toLowerCase()) &&
        (!s.project || s.project === r.project) &&
        s.tags.every((tag) => r.tags_list?.includes(tag)),
    )
    const { prop, order } = s.order
    if (order)
      result.sort(
        (a, b) =>
          String(a[prop]).localeCompare(String(b[prop]), undefined, { numeric: true }) *
          (order === 'descending' ? -1 : 1),
      )
    return result
  })
  s.paged = computed(() => s.filtered.slice((s.page - 1) * s.size, s.page * s.size))
  watch(
    () => [s.filter, s.previewTitle, s.tags.slice(), s.project, s.size],
    () => (s.page = 1),
  )
  const route = () =>
    s.kind === 'spaces' ? config : base + (s.kind === 'members' ? 'members' : 'resources/' + s.kind)
  let generation = 0
  async function load() {
    const id = ++generation,
      k = s.kind
    if (k === 'style') return
    if (k === 'model') {
      const { key_configured, ...model } = await api('admin/ai-model')
      if (id !== generation) return
      s.replaceKey = false
      s.model = model
      s.hasKey = key_configured
      s.modelIds = model.model ? [model.model] : []
      return
    }
    const result = await api(
      k === 'tools' ? base + 'tools' : k === 'previews' ? 'tools/preview/list' : route(),
    )
    if (id !== generation) return
    s.rows = result.rows || result.tools || result
    if (k === 'members' || k === 'spaces') {
      s.members = k === 'members' ? s.rows : await api(base + 'members')
      s.allTools = await api(base + 'tools')
    }
    if (id !== generation) return
    s.fields =
      result.fields ||
      (k === 'members'
        ? {
            username: {},
            email: {},
            role: { default: 'user' },
            projects: { default: [] },
            is_active: { type: 'boolean', default: true },
          }
        : {
            name: {},
            description: {},
            icon: { default: 'dashboard' },
            public: { type: 'boolean', default: true },
            user_ids: { default: [] },
            enabled: { type: 'boolean', default: true },
            sort_order: { type: 'integer', default: 0 },
          })
  }
  async function select(k) {
    Object.assign(s, { kind: k, rows: [], filter: '', previewTitle: '', tags: [], project: '', order: {}, page: 1 })
    await load()
  }
  const nouns = {
    sources: ['数据源','data source'], spaces: ['工作台','workspace'], members: ['用户','user'],
    environments: ['CLI 环境','CLI environment'], enums: ['枚举','enum'], variables: ['变量','variable'],
  }
  s.dialogTitle = computed(() => {
    const [cn,en] = nouns[s.kind] || ['','']
    return s.rowId ? t('编辑'+cn, 'Edit '+en) : t('新增'+cn, 'New '+en)
  })
  const sourceLabels = {
    name: t('数据源名称','Data source name'), type: t('数据源类型','Data source type'),
    host: t('主机地址','Host'), database: t('数据库名称','Database'),
    description: t('描述信息','Description'), is_active: t('启用数据源','Enable data source'),
  }
  function fieldLabel(k) {
    const label = (s.kind === 'sources' && sourceLabels[k]) || s.labels[k] || s.fields[k]?.title || k
    return s.rowId && ['password','value'].includes(k) ? label+t('（留空保留原值）',' (blank keeps current value)') : label
  }
  function fieldType(k) {
    const def=s.fields[k]
    return def.type || def.anyOf?.find(option=>option.type!=='null')?.type
  }
  function filled(value) {
    return Array.isArray(value) ? value.length > 0 : value != null && value !== ''
  }
  s.fieldGroups = computed(() => {
    if (s.kind !== 'sources') return [{keys:Object.keys(s.fields)}]
    const mysql = s.record.type !== 'mongodb'
    return [
      {title:t('基本信息','Basic information'), keys:['name','type','description']},
      {title:t('连接配置','Connection settings'), keys:['host','port','username','password','database']},
      {title:mysql?t('MySQL配置','MySQL settings'):t('MongoDB配置','MongoDB settings'),
        keys:mysql?['charset','pool_size']:['auth_source','replica_set','min_pool_size','max_pool_size','timezone']},
      ...(mysql?[{advanced:true, keys:['max_overflow','pool_timeout','pool_recycle']}]:[]),
      {keys:['is_active']},
    ].map(group=>({...group,keys:group.keys.filter(k=>Object.hasOwn(s.fields,k))}))
  })
  function changeType(type) {
    if (!s.record.port || [3306,27017].includes(s.record.port)) s.record.port=type==='mysql'?3306:27017
  }
  function form(row = {}) {
    s.rowId = row.id
    s.record = {}
    for (const [k, def] of Object.entries(s.fields)) {
      const v = row[k] ?? def.default ?? (k === 'values' ? [] : undefined)
      if (v !== undefined) s.record[k] = JSON.parse(JSON.stringify(v))
    }
    if (!s.rowId && s.kind==='sources') Object.assign(s.record,{type:'mysql',host:'localhost',port:3306})
    s.advanced = false
    s.editing = true
  }
  const confirm = (label) => ElementPlus.ElMessageBox.confirm(label)
  async function save() {
    const ws = s.kind === 'spaces'
    const suffix = s.rowId ? (ws ? '/' : '?row_id=') + s.rowId : ''
    const r = await api(route() + suffix, s.record, ws && s.rowId ? 'PUT' : 'POST')
    s.editing = false
    if (r.temporary_password)
      await ElementPlus.ElMessageBox.alert(r.temporary_password, t('临时密码', 'Temporary password'))
    await load()
  }
  async function remove(row) {
    await confirm(t('确认删除 ', 'Delete ') + (row.name || row.key) + '?')
    await api(
      s.kind === 'tools' ? 'tools/' + row.project + '/' + row.name : route() + '/' + row.id,
      undefined,
      'DELETE',
    )
    await load()
  }
  async function password(row) {
    await confirm(t('重置密码', 'Reset password') + ' · ' + row.username + '?')
    const r = await api(base + 'members/' + row.id + '/password', {})
    await ElementPlus.ElMessageBox.alert(r.temporary_password, t('临时密码', 'Temporary password'))
  }
  async function testDb(row) {
    const r = await api(base + 'sources/' + row.id + '/test', {})
    ElementPlus.ElMessage({ message: r.message, type: r.success ? 'success' : 'error' })
  }
  const menus = () => config + '/' + s.space.id + '/'
  async function configure(row) {
    if (!s.configuring) s.collapsed = []
    s.space = row
    const [groups, items] = await Promise.all([api(menus() + 'groups'), api(menus() + 'items')])
    s.groups = groups
    s.items = items
    s.configuring = true
  }
  s.menuTree = computed(() => s.groups.map(g => ({...g, children:s.items.filter(i=>i.group_id===g.id)})))
  s.availableTools = computed(() => s.allTools.filter(x => x.id === s.draft.id ||
    (x.current_version && !s.items.some(i=>i.tool_id===x.id))))
  function toggleGroup(id) {
    s.collapsed = s.collapsed.includes(id) ? s.collapsed.filter(x=>x!==id) : [...s.collapsed,id]
  }
  function editMenu(type, group, item) {
    const isGroup = type === 'group'
    const row = isGroup ? group : item
    s.draft = {
      group: isGroup, id: isGroup ? group?.id : item?.tool_id,
      group_id: group?.id, tool_id: item?.tool_id,
      name: row?.menu_name ?? row?.name ?? '',
      enabled: row?.enabled ?? true, sort_order: row?.sort_order ?? 0,
    }
    s.menuEditing = true
  }
  async function saveMenu() {
    if (s.menuSaving) return
    const d = s.draft
    const body = {name:d.name.trim(), enabled:d.enabled, sort_order:d.sort_order ?? 0}
    s.menuSaving = true
    try {
      if (d.group) {
        await api(menus()+'groups'+(d.id?'/'+d.id:''), body, d.id?'PUT':'POST')
      } else {
        await api(menus()+'items', {...body, tool_id:d.tool_id, group_id:d.group_id}, 'PUT')
        s.collapsed = s.collapsed.filter(id=>id!==d.group_id)
      }
      s.menuEditing = false
      await configure(s.space)
    } finally {
      s.menuSaving = false
    }
  }
  async function delMenu(k, id) {
    await confirm(t('确认移除？', 'Remove?'))
    await api(menus() + k + '/' + id, undefined, 'DELETE')
    await configure(s.space)
  }
  async function inspect(row) {
    s.versionPage = 1
    s.eventFilter = 'all'
    s.detail = await api(base + 'tools/' + row.id)
    if (!s.detail.success) throw Error(s.detail.error)
    s.inspecting = true
  }
  const versionUrl = (v) => base + 'versions/' + s.detail.tool.id + '/' + v.id
  async function rollback(v) {
    await confirm(t('确认回滚到 ', 'Restore ') + v.version + '?')
    await api(versionUrl(v) + '?expected_version=' + encodeURIComponent(s.detail.tool.current_version), {})
    await inspect(s.detail.tool)
    await load()
  }
  function read(caption, text) {
    s.caption = caption
    s.text = text
    s.reading = true
  }
  function format(content) {
    try {
      return Object.entries(JSON.parse(content))
        .map(([k, v]) => k + '\n\n' + v)
        .join('\n\n')
    } catch {
      return content
    }
  }
  async function source(v, diff = false) {
    const r = await api(versionUrl(v) + '?diff=' + diff)
    if (!r.success) throw Error(r.error)
    read(v.version, diff ? r.diff : format(r.content))
  }
  let timer
  function stopLogs() {
    clearInterval(timer)
  }
  async function previewFile(row, type) {
    stopLogs()
    const url = root + '/api/tools/preview/' + type + '/' + encodeURIComponent(row.token)
    const res = await fetch(url)
    const text = await res.text()
    read(row.title || row.token, type === 'code' ? format(text) : text)
    if (type === 'log')
      timer = setInterval(async () => {
        const r = await fetch(url)
        if (r.ok) s.text = await r.text()
      }, 2000)
  }
  function providerChanged(p) {
    if (p === 'deepseek') s.model.base_url = 'https://api.deepseek.com'
    s.modelIds = []
  }
  function modelFields() {
    const {provider, base_url, model, enabled, api_key} = s.model
    return {provider, base_url, model: model || '', enabled, api_key: api_key || null}
  }
  async function probe(action) {
    const r = await api('admin/ai-model/' + action, modelFields())
    if (r.models) s.modelIds = r.models
    ElementPlus.ElMessage.success(r.message)
  }
  async function saveModel() {
    await api('admin/ai-model', modelFields(), 'PUT')
    ElementPlus.ElMessage.success(t('已保存', 'Saved'))
    await load()
  }
  Vue.onMounted(() => select('members'))
  Vue.onUnmounted(stopLogs)
  return {
    ...Vue.toRefs(s),
    fieldLabel, fieldType, filled, changeType,
    spaceWidths: {name: 132, description: 308, public: 116, enabled: 96},
    icons: {
      members: 'M9 4a4 4 0 1 0 0 8 4 4 0 1 0 0-8M2 20v-3q0-4 9-4a7 7 0 0 0 0 7Zm14-9h2l.5 2 2-.5 1 2-1.5 1.5 1.5 1.5-1 2-2-.5-.5 2h-2l-.5-2-2 .5-1-2L14 16l-1.5-1.5 1-2 2 .5Zm1 3a2 2 0 1 0 0 4 2 2 0 1 0 0-4',
      sources: 'M2 4h20v4H2zm2 1v2h2V5zm-2 5h20v4H2zm2 1v2h2v-2zm-2 5h20v4H2zm2 1v2h2v-2z',
      tools: 'M21 3a6 6 0 0 1-7 8L5 21l-3-3 10-9a6 6 0 0 1 8-7l-4 4 2 2zM3 3h4l4 4-3 3-4-4zm12 10 7 6-3 3-6-7z',
      spaces: 'M3 3h8v8H3zm10 0h8v8h-8zM3 13h8v8H3zm13 0h2v3h3v2h-3v3h-2v-3h-3v-2h3z',
      enums: 'M3 3h18v18H3zm2 2v14h14V5zm2 2h2v2H7zm4 0h6v2h-6zm-4 4h2v2H7zm4 0h6v2h-6zm-4 4h2v2H7zm4 0h6v2h-6z',
      variables: 'M10 4H7Q4 4 4 7v2q0 2-2 2v2q2 0 2 2v2q0 3 3 3h3v-2H7q-1 0-1-2v-1q0-2-2-3 2-1 2-3V8q0-2 1-2h3zm4 0h3q3 0 3 3v2q0 2 2 2v2q-2 0-2 2v2q0 3-3 3h-3v-2h3q1 0 1-2v-1q0-2 2-3-2-1-2-3V8q0-2-1-2h-3z',
      environments: 'M8 2h8v7h-3v2h6v4h2v7h-8v-7h4v-2H7v2h4v7H3v-7h2v-4h6V9H8z',
      model: 'M11 2h2v3h4q3 0 3 3v2h2v6h-2v2q0 3-3 3H7q-3 0-3-3v-2H2v-6h2V8q0-3 3-3h4zM7 10v3h3v-3zm7 0v3h3v-3zm-6 6v1.5h8V16z',
      previews: 'M2 4h20v16H2zm2 3v11h16V7zm2 3 1.5-1.5 4 4-4 4L6 15l2.5-2.5zm6 5h6v2h-6z',
      style: 'M12 2a10 10 0 1 0 0 20q3 0 2-3-1-3 2-3h2q4 0 4-5 0-9-10-9zm0 3a1.5 1.5 0 1 0 .1 3 1.5 1.5 0 1 0-.1-3zM7 8a1.5 1.5 0 1 0 .1 3 1.5 1.5 0 1 0-.1-3zm10 0a1.5 1.5 0 1 0 .1 3 1.5 1.5 0 1 0-.1-3zM6 13a1.5 1.5 0 1 0 .1 3 1.5 1.5 0 1 0-.1-3z',
    },
    root,
    t,
    run,
    copy,
    select,
    form,
    save,
    remove,
    testDb,
    password,
    inspect,
    source,
    rollback,
    configure,
    editMenu, saveMenu, toggleGroup,
    delMenu,
    previewFile,
    stopLogs,
    providerChanged,
    probe,
    saveModel,
    sort: (o) => (s.order = o),
  }
}
