// Shared by the platform and two-file tools. No provider credentials reach the page.
window.NiceToolChat = {
  props: { language: String, context: Object, instructions: String, suggestions: Array, title: String },
  setup(props) {
    const t = (cn, en) => (props.language === 'en-US' ? en : cn)
    const turns = Vue.ref([]),
      draft = Vue.ref(''),
      busy = Vue.ref(false),
      history = Vue.ref()
    function newThread() {
      return Array.from(crypto.getRandomValues(new Uint8Array(16)), (x) =>
        x.toString(16).padStart(2, '0'),
      ).join('')
    }
    let id = newThread(),
      controller
    function stop() {
      controller?.abort()
    }
    Vue.onUnmounted(stop)
    function clear() {
      if (!busy.value) {
        id = newThread()
        turns.value = []
        draft.value = ''
      }
    }
    function scroll() {
      Vue.nextTick(() => history.value?.scrollTo(0, history.value.scrollHeight))
    }
    async function send(question) {
      const prompt = (question || draft.value).trim()
      if (!prompt || busy.value) return
      controller = new AbortController()
      busy.value = true
      draft.value = ''
      const item = Vue.reactive({ prompt, answer: '' })
      turns.value.push(item)
      scroll()
      try {
        const body = JSON.stringify({
          conversation: id,
          prompt,
          context: props.context,
          instructions: props.instructions,
        })
        const response = await fetch(
          window.NiceTool ? '/api/_nicetool/chat' : '__ROOT__/api/web/conversation',
          {
            method: 'POST',
            body,
            signal: controller.signal,
            headers: { 'Content-Type': 'application/json' },
          },
        )
        if (!response.ok) throw Error((await response.json()).detail || response.status)
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
        let buffer = ''
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          const lines = (buffer + value).split('\n')
          buffer = lines.pop()
          for (const line of lines) {
            const data = JSON.parse(line)
            if (data.error) throw Error(data.error)
            item.answer = data.text
            scroll()
          }
        }
      } catch (error) {
        item.error = controller.signal.aborted ? t('已停止', 'Stopped') : error.message
      } finally {
        busy.value = false
        scroll()
      }
    }
    return { t, turns, history, busy, draft, send, clear, stop }
  },
  template: `<div>
 <div style="display:flex;align-items:center;gap:8px"><strong>{{title||t('AI 对话','AI chat')}}</strong><small style="flex:1">{{turns.length?t('对话轮次','Turns')+' '+turns.length:t('新对话','New chat')}}</small><el-button text :disabled="busy" @click="clear">{{t('清空对话','Clear chat')}}</el-button></div>
 <div ref="history" style="height:clamp(160px,34dvh,300px);overflow:auto;border-block:1px solid #e6eaf0;margin:8px 0;padding:8px;white-space:pre-wrap;overflow-wrap:anywhere">
 <div v-if="!turns.length" style="text-align:center;margin-top:clamp(8px,4vh,32px)"><h3>{{t('想了解什么？','What would you like to know?')}}</h3><div v-for="q in suggestions"><el-button link type="primary" @click="send(q)">{{q}}</el-button></div></div>
 <template v-for="turn in turns"><div style="margin:12px 0 12px auto;background:#eff5ff;padding:9px 14px;border-radius:10px;width:fit-content;max-width:85%">{{turn.prompt}}</div>
 <div>{{turn.answer||(!turn.error?'…':'')}}</div><div style="color:#bd4032">{{turn.error}}</div></template>
 </div>
 <div style="display:flex;gap:10px;align-items:center"><el-input v-model="draft" :disabled="busy" :placeholder="t('输入问题，按回车发送','Type a question and press Enter')" @keyup.enter="send()"></el-input><el-button v-if="busy" @click="stop">{{t('停止生成','Stop')}}</el-button><el-button v-else type="primary" @click="send()">{{t('发送','Send')}}</el-button></div>
 </div>`,
}
