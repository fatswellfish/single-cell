/**
 * 单细胞 —— Hermes Desktop 前端（native plugin）
 *
 * 与 dashboard 版本共用同一个后端：/api/plugins/single-cell/*
 * 关键差别：这里能用 host.composer.submit('new', text) 直接开一个新会话，
 * 用户的按钮点下去，agent 就在新会话里开始问，不需要复制粘贴。
 *
 * 能力检测而不是身份检测：没有 composer 的宿主自动降级，不写死"我是 desktop"。
 */
import { host, ROUTES_AREA, SIDEBAR_NAV_AREA } from '@hermes/plugin-sdk'
import { jsx, jsxs } from 'react/jsx-runtime'
import * as React from 'react'

const API = '/api/plugins/single-cell'

// ── 后端访问 ─────────────────────────────────────────────────
// 桌面 App 的页面是 file:/// 协议（打包版没有 dev server）：
//   · 相对路径 fetch('/api/...') 会被当成本地文件 → ERR_FILE_NOT_FOUND
//   · 直接 fetch 也不带网关凭据 → 401 Unauthorized
// 正确通道是 preload 暴露的 window.hermesDesktop.api()，走 Electron IPC 由主进程带凭据。
// 保留 fetch 兜底只为浏览器标签页形态（那种情况确实没有 hermesDesktop）。
async function api(path, opts = {}) {
  const { method = 'GET', body } = opts
  const bridge = globalThis.window && globalThis.window.hermesDesktop

  if (bridge && typeof bridge.api === 'function') {
    return bridge.api({ path: API + path, method, body: body === undefined ? undefined : JSON.parse(body) })
  }

  const r = await fetch(API + path, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body
  })
  if (!r.ok) throw new Error(r.status + ': ' + (await r.text()).slice(0, 200))
  return r.json()
}

// ── 投递指令 ─────────────────────────────────────────────────
// 关键：composer.submit('new', text) 只往「已存在且可见的空草稿」里提交，
// 它自己不开新会话。插件页面占着主区域时没有可见 composer，target 解析成 null
// → submit 返回 false（fail-closed），表现出来就是「宿主没有能力」。
// 正确顺序：host.newChat() 先开一个新草稿并跳回对话页，再 submit。
async function deliver(prompt) {
  const canNewChat = typeof host?.newChat === 'function'
  const canSubmit = typeof host?.composer?.submit === 'function'

  // 1) 最强：开新会话 + 送进去
  if (canNewChat && canSubmit) {
    try {
      host.newChat()
      // 新草稿要一帧才挂载，等它出现再提交（最多约 0.7s）
      for (let i = 0; i < 12; i++) {
        if (host.composer.submit('new', prompt)) {
          return { mode: 'new-chat', ok: true }
        }
        await new Promise(r => setTimeout(r, 60))
      }
    } catch (e) { /* 落到下一档 */ }
  }

  // 2) 次强：写进当前输入框（用户按回车即可）
  if (typeof host?.composer?.setDraft === 'function') {
    try {
      const ok = await host.composer.setDraft('new', prompt)
      if (ok) {
        host.composer.focus?.('new')
        return { mode: 'draft', ok: true }
      }
    } catch (e) { /* 落到下一档 */ }
  }
  // 3) 最弱：把指令交还给用户，别静默失败
  return { mode: 'none', ok: false, prompt }
}

// ── 取词 ─────────────────────────────────────────────────────
function makeT(catalog) {
  return function (key, vars) {
    let cur = catalog
    const parts = key.split('.')
    for (let i = 0; i < parts.length; i++) {
      if (!cur || typeof cur !== 'object' || !(parts[i] in cur)) { cur = undefined; break }
      cur = cur[parts[i]]
    }
    let s = typeof cur === 'string' ? cur : key
    if (vars) for (const k in vars) s = s.split('{' + k + '}').join(String(vars[k]))
    return s
  }
}

// ── 主面板 ────────────────────────────────────────────────────
function CellPanel() {
  const [cells, setCells] = React.useState(null)
  const [error, setError] = React.useState(null)
  const [creating, setCreating] = React.useState(false)
  const [name, setName] = React.useState('')
  const [detail, setDetail] = React.useState(null)
  const [notice, setNotice] = React.useState(null)
  const [lang, setLangState] = React.useState('zh')
  const [catalog, setCatalog] = React.useState({})
  const [supported, setSupported] = React.useState(['zh', 'en'])
  const [endonyms, setEndonyms] = React.useState({})

  const t = React.useMemo(() => makeT(catalog), [catalog])

  async function load() {
    try {
      const d = await api('/cells')
      setCells(d.cells || [])
      setError(null)
    } catch (e) {
      setError(e.message)
      setCells([])
    }
  }

  async function loadLang() {
    try {
      const d = await api('/lang')
      setLangState(d.lang || 'zh')
      setCatalog(d.catalog || {})
      setSupported(d.supported || ['zh', 'en'])
      setEndonyms(d.endonyms || {})
    } catch (e) { /* t() 会回显 key，不静默 */ }
  }

  React.useEffect(() => { loadLang(); load() }, [])

  function nextLang() {
    const i = supported.indexOf(lang)
    return supported[(i + 1) % supported.length]
  }

  async function toggleLang() {
    const next = nextLang()
    try {
      const r = await api('/lang', { method: 'POST', body: JSON.stringify({ lang: next }) })
      setLangState(r.lang || next)
      setCatalog(r.catalog || catalog)
    } catch (e) { return }
  }

  async function startCreate() {
    const n = name.trim()
    if (!n) return
    setNotice(null)
    try {
      const { prompt } = await api(
        '/prompt?name=' + encodeURIComponent(n) + '&lang=' + lang)
      const r = await deliver(prompt)

      if (r.mode === 'new-chat') {
        setCreating(false)
        setName('')
        setNotice(t('create.sent_new_chat'))
        return
      }
      if (r.mode === 'draft') {
        setCreating(false)
        setName('')
        setNotice(t('create.sent_draft'))
        return
      }
      setNotice(t('create.no_host_capability'))
    } catch (e) {
      setNotice(t('create.start_failed', { error: e.message }))
    }
  }

  async function openDetail(n) {
    try {
      setDetail(await api('/cell/' + encodeURIComponent(n)))
    } catch (e) {
      setDetail({ name: n, error: e.message })
    }
  }

  async function approve(n, stage) {
    try {
      await api('/gate', {
        method: 'POST',
        body: JSON.stringify({ name: n, stage })
      })
      openDetail(n)
    } catch (e) {
      setNotice(t('stage.approve_failed', { error: e.message }))
    }
  }

  // ── 样式（用宿主的主题变量，不自定义配色）──────────────────
  const S = {
    wrap: { padding: '12px', fontSize: '13px', display: 'flex', flexDirection: 'column', gap: '10px' },
    row: { display: 'flex', alignItems: 'center', gap: '8px' },
    muted: { color: 'var(--ui-text-secondary)', fontSize: '12px' },
    btn: {
      padding: '3px 10px', borderRadius: '6px',
      border: '1px solid var(--ui-stroke-secondary)',
      background: 'transparent', color: 'var(--ui-text-primary)',
      cursor: 'pointer', fontSize: '12px'
    },
    input: {
      flex: 1, padding: '6px 9px', borderRadius: '6px',
      border: '1px solid var(--ui-stroke-secondary)',
      background: 'transparent', color: 'var(--ui-text-primary)', fontSize: '13px'
    },
    card: {
      border: '1px solid var(--ui-stroke-secondary)', borderRadius: '8px',
      padding: '9px'
    },
    empty: {
      border: '1px dashed var(--ui-stroke-secondary)', borderRadius: '10px',
      padding: '28px 16px', textAlign: 'center'
    }
  }

  // ── 语言切换按钮：显示下一步语言的名字 ──
  const langBtn = jsx('button', {
    style: S.btn,
    title: t('lang.switch'),
    onClick: toggleLang,
    children: endonyms[nextLang()] || nextLang().toUpperCase()
  }, 'lang-btn')

  // ── 创建流程 ────────────────────────────────────────────────
  if (creating) {
    return jsx('div', {
      style: S.wrap,
      children: jsxs('div', {
        style: { ...S.card, padding: '16px' },
        children: [
          jsxs('div', {
            style: { ...S.row, marginBottom: '8px' },
            children: [
              jsx('div', {
                style: { flex: 1, fontSize: '14px', fontWeight: 600 },
                children: t('create.title')
              }),
              langBtn
            ]
          }),
          jsx('div', {
            style: { ...S.muted, marginBottom: '14px', lineHeight: 1.6 },
            children: t('create.desc')
          }),
          jsx('div', {
            style: { fontSize: '13px', marginBottom: '6px' },
            children: t('create.name_label')
          }),
          jsx('input', {
            type: 'text',
            value: name,
            placeholder: t('create.name_placeholder'),
            style: S.input,
            onInput: (e) => setName(e.target.value),
            onKeyDown: (e) => { if (e.key === 'Enter') startCreate() }
          }),
          jsxs('div', {
            style: { ...S.row, marginTop: '12px' },
            children: [
              jsx('button', {
                style: { ...S.btn, padding: '6px 16px' },
                onClick: startCreate,
                children: t('common.start')
              }),
              jsx('button', {
                style: { ...S.btn, border: 'none' },
                onClick: () => { setCreating(false); setNotice(null) },
                children: t('common.cancel')
              })
            ]
          }),
          notice
            ? jsx('div', {
                style: { ...S.muted, marginTop: '10px', lineHeight: 1.6 },
                children: notice
              })
            : null
        ]
      })
    })
  }

  // ── 详情 ────────────────────────────────────────────────────
  if (detail) {
    const stateText = (s) => s.state === 'done' ? t('stage.state_done')
      : s.need_gate ? t('stage.need_gate')
      : t('stage.state_pending')

    return jsx('div', {
      style: S.wrap,
      children: jsxs('div', {
        children: [
          jsxs('div', {
            style: S.row,
            children: [
              jsx('button', {
                style: S.btn,
                onClick: () => setDetail(null),
                children: t('common.back')
              }),
              jsx('div', {
                style: { flex: 1, fontWeight: 600 },
                children: detail.pipeline || detail.name
              }),
              langBtn
            ]
          }),
          detail.error
            ? jsx('div', {
                style: { color: '#d9534f', marginTop: '10px' },
                children: detail.error
              })
            : (detail.stages || []).map((s, i) =>
                jsxs('div', {
                  style: { ...S.card, marginTop: '8px' },
                  children: [
                    jsxs('div', {
                      style: S.row,
                      children: [
                        jsx('span', { style: S.muted, children: (i + 1) + '' }),
                        jsx('span', { style: { flex: 1, fontWeight: 500 }, children: s.name || s.id }),
                        jsx('span', { style: S.muted, children: stateText(s) })
                      ]
                    }),
                    jsx('div', {
                      style: { ...S.muted, marginTop: '4px' },
                      children: [
                        t('stage.executor') + ' ' + (s.executor || '?'),
                        ' · ' + t('stage.verifier') + ' ' + (s.verifier || '?'),
                        ' · ' + t('stage.env') + ' ' + (s.env || '?')
                      ].join('')
                    }),
                    (s.blocked || []).length
                      ? jsx('div', {
                          style: { color: '#d9534f', fontSize: '12px', marginTop: '4px' },
                          children: s.blocked.join('; ')
                        })
                      : null,
                    s.need_gate
                      ? jsx('button', {
                          style: { ...S.btn, marginTop: '8px' },
                          onClick: () => approve(detail.name, s.id),
                          children: t('stage.approve_action')
                        })
                      : null
                  ]
                }, s.id)
              )
        ]
      })
    })
  }

  // ── 列表 / 空状态 ──────────────────────────────────────────
  const list = cells === null
    ? jsx('div', { style: S.muted, children: t('common.loading') })
    : cells.length === 0
      ? jsx('div', {
          style: S.empty,
          children: jsxs('div', {
            children: [
              jsx('div', { style: { fontSize: '14px', marginBottom: '8px' }, children: t('list.empty_title') }),
              jsx('div', {
                style: { ...S.muted, marginBottom: '14px', lineHeight: 1.6 },
                children: t('list.empty_desc')
              }),
              jsx('button', {
                style: { ...S.btn, padding: '6px 18px' },
                onClick: () => setCreating(true),
                children: t('list.empty_action')
              })
            ]
          })
        })
      : cells.map((c) =>
          jsxs('div', {
            style: { ...S.card, cursor: 'pointer' },
            onClick: () => openDetail(c.name),
            children: [
              jsx('div', { style: { fontWeight: 500 }, children: c.name }),
              jsx('div', { style: S.muted, children: (c.pipeline || '') + '  ' + (c.progress || '') })
            ]
          }, c.name)
        )

  return jsx('div', {
    style: S.wrap,
    children: jsxs('div', {
      children: [
        jsxs('div', {
          style: S.row,
          children: [
            jsxs('div', {
              style: { flex: 1 },
              children: [
                jsx('div', { style: { fontSize: '14px', fontWeight: 600 }, children: t('meta.name') }),
                jsx('div', { style: S.muted, children: t('meta.tagline') })
              ]
            }),
            langBtn,
            jsx('button', {
              style: S.btn,
              onClick: () => setCreating(true),
              children: t('list.new_cell')
            }),
            jsx('button', { style: S.btn, onClick: load, children: t('common.refresh') })
          ]
        }),
        error
          ? jsx('div', { style: { color: '#d9534f' }, children: t('list.read_failed', { error }) })
          : null,
        notice
          ? jsx('div', { style: { ...S.muted, lineHeight: 1.6 }, children: notice })
          : null,
        list
      ]
    })
  })
}

// React 在文件顶部导入，供 hooks 使用

export default {
  id: 'single-cell',
  // 插件名在加载时就要确定，拿不到语言包 -> 用双语并列，两个用户都认得出
  name: 'Single Cell / 单细胞',
  defaultEnabled: true,
  register(ctx) {
    ctx.registerMany([
      {
        id: 'page',
        area: ROUTES_AREA,
        data: { path: '/single-cell' },
        render: () => jsx(CellPanel, {})
      },
      {
        id: 'nav',
        area: SIDEBAR_NAV_AREA,
        data: { path: '/single-cell', label: 'Single Cell', codicon: 'circuit-board' }
      }
    ])
  }
}
