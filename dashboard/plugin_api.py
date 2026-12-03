#!/usr/bin/env python3
"""单细胞插件后端 —— /api/plugins/single-cell/*

职责
----
1. **给 agent 读方法论**  GET  /methodology        → 返回 core/METHODOLOGY.md 全文
2. **给 agent 提交细胞**  POST /cell               → 校验并落盘 pipeline.yaml
3. **给人看状态**          GET  /cells             → 列出所有细胞及进度
                            GET  /cell/{name}      → 单个细胞详情 + 每道工序状态
                            POST /gate             → 人点一下放行（写四字段）
                            POST /open             → 开工（写 started_at）
                            GET  /sediment/{name}  → 回流沉淀扫描

设计约束
--------
- 本文件**不调模型**。智能发生在被调用的执行者身上。
- 请求处理立刻返回：长活丢线程，不阻塞网关事件循环。
- 一切状态落盘在 `<cell>/`，界面只读，不改语义。
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time

from fastapi import APIRouter, HTTPException

router = APIRouter()

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(PLUGIN_DIR, "core")
sys.path.insert(0, CORE)

try:
    import engine   # noqa: E402
    import i18n     # noqa: E402
    import prompt as prompt_mod  # noqa: E402
except Exception as e:  # pragma: no cover
    engine = None
    i18n = None
    prompt_mod = None
    _ENGINE_ERR = str(e)


def _data_root() -> str:
    """细胞都放在这里；可用环境变量覆盖。"""
    return os.environ.get("SINGLE_CELL_ROOT") or os.path.join(
        os.path.expanduser("~"), "single-cells")


def _cell_dir(name: str) -> str:
    if not name or "/" in name or "\\" in name or ".." in name:
        raise HTTPException(status_code=400, detail="非法细胞名")
    return os.path.join(_data_root(), name)


def _read_text(p: str) -> str:
    with open(p, encoding="utf-8") as f:
        return f.read()


def _require_engine():
    if engine is None:
        raise HTTPException(status_code=500, detail=f"engine 加载失败：{_ENGINE_ERR}")


# ── 1. 方法论（agent 读这个）──────────────────────────────────
@router.get("/methodology")
async def get_methodology():
    p = os.path.join(CORE, "METHODOLOGY.md")
    if not os.path.exists(p):
        raise HTTPException(status_code=404, detail="方法论文件不存在")
    return {"path": p, "content": _read_text(p)}


# ── 2. 提交细胞（agent 造完往里放）────────────────────────────
@router.post("/cell")
async def create_cell(body: dict):
    """body: {name, pipeline_yaml}

    先校验再落盘：**校验不过直接拒，不落半成品。**
    """
    _require_engine()
    name = (body or {}).get("name") or ""
    text = (body or {}).get("pipeline_yaml") or ""
    if not name or not text.strip():
        raise HTTPException(status_code=400, detail="需要 name 和 pipeline_yaml")

    try:
        pipeline = engine.parse_yaml(text)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"YAML 解析失败：{e}")

    errs = engine.validate(pipeline)
    if errs:
        # 不落盘：定义不完整的东西不许变成细胞
        return {"ok": False, "errors": errs,
                "message": "定义不完整，未创建。请按方法论补齐后重交。"}

    d = _cell_dir(name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "pipeline.yaml"), "w", encoding="utf-8") as f:
        f.write(text)

    stages = [s.get("id") for s in (pipeline.get("stages") or []) if isinstance(s, dict)]
    return {"ok": True, "name": name, "path": d, "stages": stages,
            "message": f"细胞已创建，共 {len(stages)} 道工序。"}


# ── 3. 列细胞 ────────────────────────────────────────────────
@router.get("/cells")
async def list_cells():
    _require_engine()
    root = _data_root()
    out = []
    if not os.path.isdir(root):
        return {"root": root, "cells": []}
    for n in sorted(os.listdir(root)):
        d = os.path.join(root, n)
        p = os.path.join(d, "pipeline.yaml")
        if not os.path.isfile(p):
            continue
        try:
            pl = engine.parse_yaml(_read_text(p))
        except Exception as e:
            out.append({"name": n, "error": f"解析失败：{e}"})
            continue
        st = engine.load_state(d)
        stages = [s for s in (pl.get("stages") or []) if isinstance(s, dict)]
        done = sum(1 for s in stages
                   if ((st.get("stages") or {}).get(s.get("id")) or {}).get("state") == "done")
        out.append({
            "name": n,
            "pipeline": pl.get("pipeline"),
            "stages_total": len(stages),
            "stages_done": done,
            "progress": f"{done}/{len(stages)}",
        })
    return {"root": root, "cells": out}


SKILL_HINT = "single-cell-builder"


def build_prompt(name: str, lang: str | None = None) -> str:
    """转发到 core/prompt.py —— 唯一真源，三套入口共用。"""
    return prompt_mod.build_prompt(name, lang)


@router.get("/prompt")
async def get_prompt(name: str = "", lang: str = ""):
    """返回启动指令。前端拿到后自己决定怎么投递（新会话/剪贴板）。"""
    lg = lang if (i18n and lang in i18n.SUPPORTED) else i18n.current_lang()
    n = (name or "").strip() or prompt_mod.unnamed(lg)
    return {"name": n, "prompt": build_prompt(n, lg), "lang": lg}


# ── 3.5 语言 ──────────────────────────────────────────────────
@router.get("/lang")
async def get_lang():
    """给前端：当前语言 + 支持列表 + 整包文案。"""
    cur = i18n.current_lang()
    return {
        "lang": cur,
        "supported": list(i18n.SUPPORTED),
        "endonyms": {k: i18n.t(f"lang.{k}", lang=k) for k in i18n.SUPPORTED},
        "catalog": i18n.catalog(cur),
    }


@router.post("/lang")
async def set_lang(body: dict):
    """切语言。这是插件里那个小按钮调用的接口。"""
    lang = ((body or {}).get("lang") or "").strip().lower()
    if lang not in i18n.SUPPORTED:
        raise HTTPException(status_code=400, detail=f"不支持的语言：{lang}")
    ok = i18n.set_lang(lang)
    return {"ok": ok, "lang": i18n.current_lang(),
            "catalog": i18n.catalog(lang)}



# ── 4. 单个细胞详情（给人看）──────────────────────────────────
@router.get("/cell/{name}")
async def cell_detail(name: str):
    _require_engine()
    d = _cell_dir(name)
    p = os.path.join(d, "pipeline.yaml")
    if not os.path.isfile(p):
        raise HTTPException(status_code=404, detail="细胞不存在")
    try:
        pl = engine.parse_yaml(_read_text(p))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"定义解析失败：{e}")

    stages_detail = []
    for s in (pl.get("stages") or []):
        if not isinstance(s, dict):
            continue
        info = engine.stage_status(pl, d, s)
        ec = s.get("exit_check") or {}
        gate_ok = None
        if ec.get("verifier") == "human":
            ok, msg = engine.read_gate(d, s.get("id"))
            gate_ok = ok
            info["gate"] = msg
        f = s.get("factors") or {}
        info["env"] = f.get("env")
        info["executor"] = (f.get("executor") or {}).get("kind")
        info["verifier"] = ec.get("verifier")
        info["need_gate"] = gate_ok is False
        stages_detail.append(info)

    st = engine.load_state(d)
    return {
        "name": name,
        "pipeline": pl.get("pipeline"),
        "path": d,
        "started_at": st.get("started_at"),
        "env": pl.get("env") or {},
        "stages": stages_detail,
    }


# ── 5. 放行（人点一下）───────────────────────────────────────
@router.post("/gate")
async def approve(body: dict):
    _require_engine()
    name = (body or {}).get("name") or ""
    stage = (body or {}).get("stage") or ""
    by = (body or {}).get("by") or os.environ.get("USERNAME", "user")
    note = (body or {}).get("note") or ""
    if not name or not stage:
        raise HTTPException(status_code=400, detail="需要 name 和 stage")
    d = _cell_dir(name)
    if not os.path.isfile(os.path.join(d, "pipeline.yaml")):
        raise HTTPException(status_code=404, detail="细胞不存在")
    path = engine.write_gate(d, stage, by, note)
    ok, msg = engine.read_gate(d, stage)
    return {"ok": ok, "path": path, "message": msg}


# ── 6. 开工 ──────────────────────────────────────────────────
@router.post("/open")
async def open_cell(body: dict):
    _require_engine()
    name = (body or {}).get("name") or ""
    d = _cell_dir(name)
    if not os.path.isfile(os.path.join(d, "pipeline.yaml")):
        raise HTTPException(status_code=404, detail="细胞不存在")
    st = engine.load_state(d)
    st["started_at"] = time.time()
    engine.save_state(d, st)
    return {"ok": True, "started_at": st["started_at"]}


# ── 7. 回流沉淀 ──────────────────────────────────────────────
@router.get("/sediment/{name}")
async def sediment(name: str):
    _require_engine()
    d = _cell_dir(name)
    p = os.path.join(d, "pipeline.yaml")
    if not os.path.isfile(p):
        raise HTTPException(status_code=404, detail="细胞不存在")
    pl = engine.parse_yaml(_read_text(p))
    # 扫目录可能慢，丢线程等结果，但这里只是文件遍历，直接做
    findings = engine.sediment(d, pl)
    return {"name": name, "findings": findings}


# ── 8. 健康 ──────────────────────────────────────────────────
@router.get("/status")
async def status():
    return {
        "ok": engine is not None,
        "engine": "loaded" if engine else _ENGINE_ERR,
        "root": _data_root(),
        "core": CORE,
    }
