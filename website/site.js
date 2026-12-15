const $ = selector => document.querySelector(selector)
const params = new URLSearchParams(location.search)
let lang = params.get('lang')
if (!['en', 'zh-CN'].includes(lang)) {
  try { lang = localStorage.getItem('nicetool-site-lang') } catch {}
  if (!['en', 'zh-CN'].includes(lang)) lang = navigator.language.startsWith('zh') ? 'zh-CN' : 'en'
}
const text = (zh, en) => lang === 'en' ? en : zh
const features = [
  ['market', '工具市场', 'Marketplace', '找到团队已有的工具', 'Find a tool for the job',
    '按项目、标签或关键词查找已发布的工具。启用 AI 工作台后，还可以用自然语言说明要解决的问题。',
    'Search published tools by project, tag or keyword. With the AI workbench enabled, describe your task to find a match.'],
  ['workspace', '团队工作台', 'Workspaces', '在同一页处理多项工作', 'Keep your place across tools',
    '把订单查询和销售分析放在同一个工作台。切换标签时，筛选条件和当前页码都会保留。',
    'Group order lookup and sales analysis in one workspace. Your filters and page number stay in place as you switch tabs.'],
  ['workbench', 'AI 工作台', 'AI workbench', '用对话创建工具', 'Build a tool in chat',
    '在可选的 dsh 工作台中描述需求，让 AI 编写草稿。通过校验后再试用临时预览，发布需要单独授权。',
    'Describe the task in the optional dsh workbench. AI drafts the tool and checks it before preview. Publishing requires separate approval.'],
  ['orders', '工具预览', 'Preview', '用真实操作验证结果', 'Check results before release',
    '在示例的 47 条模拟订单中筛选异常订单，应匹配 24 条。打开详情核对记录，再决定是否发布。',
    'Filter the 47 sample orders by Flagged. You should see 24 matches. Inspect a record before deciding whether to publish.'],
  ['chat', 'AI 对话', 'AI chat', '围绕页面数据连续追问', 'Ask about the data on screen',
    '在销售助手里询问 12 月的销售总额，再切换到 11 月追问差额。工具会向配置的模型提供当前月份和门店数据。',
    'Ask for December sales, switch to November and ask for the difference. The tool supplies the selected month and store totals to the configured model.'],
  ['model', '模型配置', 'AI models', '为团队配置共享模型', 'Connect a shared model',
    '管理员可配置 DeepSeek 或 OpenAI 兼容接口，先测试连接再保存。模型密钥在服务端加密保存。',
    'Configure DeepSeek or an OpenAI-compatible endpoint. Test the connection before saving. Provider keys are encrypted on the server.']
]
let view = 0, method = 0
function choices(selector, labels, selected, change) {
  const group = $(selector)
  group.replaceChildren(...labels.map((label, index) => {
    const button = document.createElement('button')
    button.textContent = label
    button.setAttribute('aria-pressed', index === selected)
    button.onclick = () => {
      change(index)
      group.children[index].focus({preventScroll:true})
    }
    return button
  }))
}
function show(index) {
  view = (index + features.length) % features.length
  choices('#views', features.map(f => text(f[1], f[2])), view, show)
  const [name, zh, en, heading, title, detail, body] = features[view]
  $('#feature').textContent = text(heading, title)
  $('#detail').textContent = text(detail, body)
  $('#screen').src = 'assets/' + lang + '/' + name + '.png'
  $('#screen').alt = text(zh, en)
  $('#zoom').ariaLabel = text('放大截图', 'Enlarge screenshot') + ' · ' + text(zh, en)
}
$('#prev').onclick = () => show(view - 1)
$('#next').onclick = () => show(view + 1)
const dialog = $('dialog')
$('#zoom').onclick = () => {
  $('dialog img').src = $('#screen').src
  $('dialog img').alt = $('#screen').alt
  dialog.showModal()
}
dialog.onclick = () => dialog.close()
async function copy(button, pre) {
  try {
    await navigator.clipboard.writeText(pre.textContent)
    button.textContent = text('已复制','Copied')
  } catch {
    const selection = window.getSelection()
    const range = document.createRange()
    range.selectNodeContents(pre)
    selection.removeAllRanges()
    selection.addRange(range)
    button.textContent = text('请手动复制','Copy selection')
  }
  setTimeout(() => button.textContent = text('复制','Copy'), 2200)
}
const commands = [
  "export MYSQL_PASSWORD=\"$(openssl rand -hex 24)\"\nexport STORAGE_SECRET=\"$(openssl rand -hex 48)\"",
  "docker build -t nicetool-open .\ndocker network create nicetool-net\ndocker run -d --name nicetool-db --network nicetool-net \\\n  -v nicetool-mysql:/var/lib/mysql \\\n  -e MYSQL_RANDOM_ROOT_PASSWORD=yes \\\n  -e MYSQL_DATABASE=nicetool_open -e MYSQL_USER=nicetool \\\n  -e MYSQL_PASSWORD mysql:8.0",
  "docker exec nicetool-db sh -c 'MYSQL_PWD=\"$MYSQL_PASSWORD\" mysql -h127.0.0.1 -u nicetool nicetool_open -e \"SELECT 1\"'",
  "docker run -d --name nicetool --network nicetool-net \\\n  -p 127.0.0.1:8000:8000 -e MYSQL_HOST=nicetool-db \\\n  -e MYSQL_DATABASE=nicetool_open -e MYSQL_USER=nicetool \\\n  -e MYSQL_PASSWORD -e STORAGE_SECRET nicetool-open\ndocker logs -f nicetool",
  "CREATE DATABASE nicetool_open CHARACTER SET utf8mb4;\nCREATE USER 'nicetool'@'localhost' IDENTIFIED BY 'REPLACE_WITH_RANDOM_HEX';\nGRANT ALL ON nicetool_open.* TO 'nicetool'@'localhost';",
  "uv sync --python 3.13 --locked\numask 077\ncp -n .env.example .env\nuv run --no-sync python -c 'import secrets; print(\"STORAGE_SECRET=\" + secrets.token_urlsafe(48))' >> .env",
  "uv run --no-sync python main.py"
]
function deploy(index) {
  method = index
  choices('#methods', ['Docker',text('本地开发 · uv', 'Local development · uv')], method, deploy)
  const steps = method === 0 ? [
    ['准备 Docker 和 OpenSSL，在项目根目录用同一个 Shell 执行。首次生成凭据后请妥善保存，后续复用。','Use Docker and OpenSSL in one shell at the repository root. Generate these credentials once and store them securely.'],
    ['构建应用镜像，为 MySQL 创建独立网络和数据卷。','Build the image and start MySQL with a dedicated network and volume.'],
    ['检查数据库连接。若仍在初始化，稍后重试，直到查询返回 1。','Check the database connection. Retry until the query returns 1.'],
    ['启动应用。按 Ctrl+C 退出日志查看，容器会继续运行。','Start NiceTool. Press Ctrl+C to stop following logs while the containers keep running.']
  ] : [
    ['准备 Python 3.13、uv 和 MySQL 8。用数据库管理员账号执行以下 SQL，将占位符替换为随机十六进制密码。','Install Python 3.13, uv and MySQL 8. Run this SQL as a MySQL administrator, replacing the placeholder with a random hexadecimal password.'],
    ['仅在项目根目录没有 .env 时执行一次。备份 STORAGE_SECRET，后续登录会话和模型凭据加密都依赖它。','Run once at the project root if no .env exists. Back up STORAGE_SECRET for sessions and credential encryption.'],
    ['将 .env 中的 MYSQL_PASSWORD 设为上面的数据库密码，再启动应用。','Set MYSQL_PASSWORD in .env to the password you used above, then start the application.']
  ]
  const container = $('#steps')
  container.replaceChildren()
  steps.forEach(([zh, en], i) => {
    const p = document.createElement('p')
    p.textContent = text(zh, en)
    const block = document.createElement('div')
    block.className = 'command'
    const pre = document.createElement('pre')
    pre.textContent = commands[i + method * 4]
    pre.tabIndex = 0
    const button = document.createElement('button')
    button.textContent = text('复制','Copy')
    button.onclick = () => copy(button, pre)
    block.append(pre,button)
    container.append(p,block)
  })
}
function render() {
  document.documentElement.lang = lang
  document.title = 'NiceTool Open · ' + text('面向团队工具的 AI Harness','AI Harness for team tools')
  document.querySelectorAll('[data-en]').forEach(node => {
    node.dataset.zh ??= node.textContent
    const content = text(node.dataset.zh, node.dataset.en)
    if (node.tagName === 'H1') {
      node.replaceChildren(...content.split('|').map(line => {
        const span = document.createElement('span')
        span.textContent = line
        return span
      }))
    } else node.textContent = content
  })
  $('#prev').ariaLabel = text('上一张','Previous screenshot')
  $('#next').ariaLabel = text('下一张','Next screenshot')
  $('#close').ariaLabel = text('关闭','Close')
  show(view)
  deploy(method)
}
$('#language').onclick = () => {
  lang = text('en','zh-CN')
  try { localStorage.setItem('nicetool-site-lang',lang) } catch {}
  const url = new URL(location.href)
  url.searchParams.set('lang',lang)
  if (location.protocol !== 'file:') history.replaceState(null,'',url)
  render()
}
render()
