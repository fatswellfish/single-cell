/**
 * 语言切换按钮 —— 共用逻辑（dashboard 与 desktop 各包一层各自的 UI 原语）
 *
 * 设计：不做成设置项，就放在标题栏右边一个小文字按钮，点了立刻切换并重绘。
 * 语言选择持久化在后端（POST /api/plugins/single-cell/lang），
 * 所以三套入口共用同一个选择，用户改一次全局生效。
 */

export const LANGS = ['zh', 'en']

/** 取整包文案，失败时返回空对象（调用方用 fallback 文案兜底） */
export async function loadCatalog(api) {
  try {
    const d = await api('/lang')
    return {
      lang: d.lang,
      catalog: d.catalog || {},
      endonyms: d.endonyms || {},
      supported: d.supported || LANGS
    }
  } catch (e) {
    return { lang: 'zh', catalog: {}, endonyms: {}, supported: LANGS }
  }
}

/** 切换语言并返回新的包 */
export async function switchLang(api, lang) {
  const r = await api('/lang', {
    method: 'POST',
    body: JSON.stringify({ lang })
  })
  return r.catalog || {}
}

/**
 * 从 catalog 取一条文案。
 * 缺 key 时回退到 fallback，再回退到 key 本身 —— 绝不静默返回空串。
 */
export function makeT(catalog, fallback) {
  return function t(key, vars) {
    let cur = catalog
    for (const part of key.split('.')) {
      if (!cur || typeof cur !== 'object' || !(part in cur)) {
        cur = undefined
        break
      }
      cur = cur[part]
    }
    let s = typeof cur === 'string' ? cur : (fallback && fallback[key]) || key
    if (vars) for (const k in vars) s = s.split('{' + k + '}').join(String(vars[k]))
    return s
  }
}

/** 按钮上显示的文案：当前语言的下一步 */
export function nextLang(cur, supported) {
  const list = supported && supported.length ? supported : LANGS
  const i = list.indexOf(cur)
  return list[(i + 1) % list.length]
}
