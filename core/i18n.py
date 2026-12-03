"""单细胞 i18n —— 三套 UI 共用的取词模块

设计
----
- 语言包在 locales/<lang>.yaml，中文是基准
- 缺 key 时回退中文，中文也缺就回显 key 本身（不静默变成空字符串）
- 用户的选择存在 <数据根>/language.json，插件的小按钮改它
- 优先级：显式传入 > 用户选择 > 环境变量 SINGLE_CELL_LANG > Hermes display.language > zh

为什么不用 Hermes 自带的 ctx.register_locale：
那个机制是给 Hermes 自身界面用的（5,665 个 desktop key 全是外壳文案），
覆盖不到本插件自己的页面。这里自成一套，但沿用相同的"分层+部分覆盖"思路。
"""
from __future__ import annotations

import json
import os

_LOCALES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "locales")

_cache: dict[str, dict] = {}
_warned: set[str] = set()

SUPPORTED = ("zh", "en")
DEFAULT = "zh"


def _data_root() -> str:
    return os.environ.get("SINGLE_CELL_ROOT") or os.path.join(
        os.path.expanduser("~"), "single-cells")


def _load(lang: str) -> dict:
    if lang in _cache:
        return _cache[lang]
    p = os.path.join(_LOCALES, f"{lang}.yaml")
    if not os.path.isfile(p):
        _cache[lang] = {}
        return {}
    try:
        import yaml  # PyYAML
        with open(p, encoding="utf-8") as f:
            d = yaml.safe_load(f) or {}
    except Exception:
        # 没有 PyYAML 就用 engine 里那个轻量解析器
        import sys
        sys.path.insert(0, os.path.dirname(_LOCALES))
        try:
            import engine
            with open(p, encoding="utf-8") as f:
                d = engine.parse_yaml(f.read()) or {}
        except Exception:
            d = {}
    _cache[lang] = d
    return d


def current_lang() -> str:
    """当前生效语言。"""
    # 1) 用户在本插件里点选过的
    p = os.path.join(_data_root(), "language.json")
    if os.path.isfile(p):
        try:
            v = json.load(open(p, encoding="utf-8")).get("lang")
            if v in SUPPORTED:
                return v
        except Exception:
            pass
    # 2) 环境变量
    v = (os.environ.get("SINGLE_CELL_LANG") or "").strip().lower()
    if v in SUPPORTED:
        return v
    # 3) Hermes 的全局语言设置
    try:
        import sys
        home = os.path.expandvars(r"%LOCALAPPDATA%\hermes")
        cfg = os.path.join(home, "config.yaml")
        if os.path.isfile(cfg):
            import re
            txt = open(cfg, encoding="utf-8").read()
            m = re.search(r"^\s*language:\s*['\"]?([\w-]+)", txt, re.M)
            if m:
                g = m.group(1).lower()
                return "zh" if g.startswith("zh") else "en"
    except Exception:
        pass
    return DEFAULT


def set_lang(lang: str) -> bool:
    """持久化用户选择。返回是否落盘成功。"""
    if lang not in SUPPORTED:
        return False
    d = _data_root()
    os.makedirs(d, exist_ok=True)
    try:
        with open(os.path.join(d, "language.json"), "w", encoding="utf-8") as f:
            json.dump({"lang": lang}, f)
        return True
    except Exception:
        return False


def _get(d: dict, key: str):
    cur = d
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def t(key: str, lang: str | None = None, **kw) -> str:
    """取一条文案。

    key: 'list.empty_title' 之类
    缺英文回退中文；两者都缺就返回 key 本身（并只警告一次）
    """
    lg = lang or current_lang()
    d = _load(lg)
    v = _get(d, key)

    if v is None and lg != DEFAULT:
        v = _get(_load(DEFAULT), key)

    if v is None:
        if key not in _warned:
            _warned.add(key)
            print(f"[single-cell i18n] 缺 key：{key}（lang={lg}）", flush=True)
        return key

    s = str(v)
    for k, val in kw.items():
        s = s.replace("{" + k + "}", str(val))
    return s


def catalog(lang: str | None = None) -> dict:
    """整包返回，给前端一次性取走（避免前端逐条请求）。缺的 key 用中文补。"""
    lg = lang or current_lang()
    base = _load(DEFAULT)
    if lg == DEFAULT:
        return base
    cur = _load(lg)

    def merge(a: dict, b: dict) -> dict:
        out = dict(a)
        for k, v in b.items():
            if isinstance(v, dict) and isinstance(out.get(k), dict):
                out[k] = merge(out[k], v)
            else:
                out[k] = v
        return out

    return merge(base, cur)
