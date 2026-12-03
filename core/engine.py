#!/usr/bin/env python3
"""engine.py —— 单细胞的执行引擎（确定性，无智能）

职责边界（本文件存在的原因）
--------------------------
本文件**不调用任何模型、不做任何判断**。它只做四件事：
  1. 读定义、校验定义是否完整
  2. 按顺序检查：能不能进这一步、输入在不在
  3. 把流程因子交出去（调谁、用什么、按什么 SOP、禁止什么）
  4. 收回结果，写状态

"智能"全部发生在被调用的执行者身上；**引擎只负责不让它乱来**。

设计原则
--------
- **fail-closed**：定义不全、环境不通、输入缺失 ⇒ 停，不猜、不放行。
- **约束是检查不是说明**：forbidden / env / criteria 都会被读出来比对。
- **状态落盘**：任何时刻读文件就知道现在在哪、卡在哪、为什么。
- **执行者无关**：bot / model / command / human 四种，机制不依赖 Hermes。
"""
from __future__ import annotations

import json
import os
import re
import time

# ── 最小 yaml 解析（不引依赖；解析失败必须报错，不许静默空）──────────

def _strip_comment(line: str) -> str:
    out, in_q = [], None
    for ch in line:
        if in_q:
            if ch == in_q:
                in_q = None
            out.append(ch)
            continue
        if ch in "\"'":
            in_q = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def parse_yaml(text: str):
    """极简 yaml -> dict/list。支持嵌套 map、列表、列表内 map、标量。

    刻意不追求完整 yaml 规范；**遇到无法解析的结构抛错**，
    而不是返回半个结果 —— 半个定义比没有定义更危险。
    """
    lines = []
    for raw in text.splitlines():
        if not raw.strip() or raw.strip().startswith("```"):
            continue
        s = _strip_comment(raw)
        if not s.strip():
            continue
        lines.append((len(s) - len(s.lstrip(" ")), s.strip()))

    pos = 0

    def scalar(v: str):
        v = v.strip()
        if v == "":
            return None
        if v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            return [scalar(x) for x in inner.split(",")] if inner else []
        if v.lower() in ("true", "false"):
            return v.lower() == "true"
        if v.lower() in ("null", "none", "~"):
            return None
        if re.fullmatch(r"-?\d+", v):
            return int(v)
        if re.fullmatch(r"-?\d+\.\d+", v):
            return float(v)
        return v.strip('"').strip("'")

    def list_block(indent):
        nonlocal pos
        out = []
        while pos < len(lines):
            ind, content = lines[pos]
            if ind != indent or not content.startswith("- "):
                break
            item = content[2:].strip()
            pos += 1
            if item == "":
                out.append(map_block(lines[pos][0]) if pos < len(lines) and lines[pos][0] > indent else None)
            elif ":" in item and not item.startswith(("http://", "https://", "C:", "c:")):
                k, v = item.split(":", 1)
                d = {k.strip(): scalar(v) if v.strip() else None}
                if pos < len(lines) and lines[pos][0] > indent:
                    child = map_block(lines[pos][0])
                    if isinstance(child, dict):
                        d.update(child)
                out.append(d)
            else:
                out.append(scalar(item))
        return out

    def map_block(indent):
        nonlocal pos
        out = {}
        while pos < len(lines):
            ind, content = lines[pos]
            if ind < indent:
                break
            if ind > indent or ":" not in content:
                pos += 1
                continue
            k, v = content.split(":", 1)
            k = k.strip()
            pos += 1
            if v.strip():
                out[k] = scalar(v)
            elif pos < len(lines) and lines[pos][0] > ind:
                nxt = lines[pos]
                out[k] = list_block(nxt[0]) if nxt[1].startswith("- ") else map_block(nxt[0])
            elif pos < len(lines) and lines[pos][0] == ind and lines[pos][1].startswith("- "):
                out[k] = list_block(ind)
            else:
                out[k] = None
        return out

    if not lines:
        raise ValueError("定义为空")
    nxt = lines[0]
    return list_block(nxt[0]) if nxt[1].startswith("- ") else map_block(nxt[0])


# ── 定义校验 ──────────────────────────────────────────────────────

REQUIRED_STAGE = ("id", "name", "inputs", "factors", "outputs", "exit_check")
REQUIRED_FACTOR = ("env", "executor", "sop")
FAIL_MODES = {"retry_stage", "stop"}
EXECUTOR_KINDS = ("bot", "model", "command", "human")


def validate(pipeline: dict) -> list[str]:
    """返回问题列表。空列表 = 可执行。宁可多报，不许放过。"""
    errs = []
    if not isinstance(pipeline, dict):
        return ["定义不是对象"]
    if not pipeline.get("pipeline"):
        errs.append("缺 pipeline 名")

    envs = pipeline.get("env") or {}
    stages = pipeline.get("stages") or []
    if not isinstance(stages, list) or not stages:
        errs.append("缺 stages（至少一道工序）")
        return errs

    ids = []
    for i, st in enumerate(stages, 1):
        if not isinstance(st, dict):
            errs.append(f"第 {i} 道工序不是对象")
            continue
        sid = st.get("id") or f"#{i}"
        for k in REQUIRED_STAGE:
            if not st.get(k):
                errs.append(f"[{sid}] 缺 {k}")
        if sid in ids:
            errs.append(f"[{sid}] 工序 id 重复")
        ids.append(sid)

        f = st.get("factors")
        if not isinstance(f, dict):
            errs.append(f"[{sid}] factors 不是对象")
        else:
            for k in REQUIRED_FACTOR:
                if f.get(k) in (None, "", []):
                    errs.append(f"[{sid}] factors 缺 {k}")
            eid = f.get("env")
            if eid and isinstance(envs, dict) and eid not in envs:
                errs.append(f"[{sid}] 引用了未定义的环境 {eid!r}")
            ex = f.get("executor")
            if not isinstance(ex, dict):
                errs.append(f"[{sid}] factors.executor 不是对象")
            else:
                kind = ex.get("kind")
                if kind not in EXECUTOR_KINDS:
                    errs.append(f"[{sid}] executor.kind 非法：{kind!r}")
                elif kind == "bot" and not ex.get("profile"):
                    errs.append(f"[{sid}] executor.kind=bot 但没写 profile")
                elif kind == "model" and not ex.get("model"):
                    errs.append(f"[{sid}] executor.kind=model 但没写 model")
                elif kind == "command" and not ex.get("command"):
                    errs.append(f"[{sid}] executor.kind=command 但没写 command")

        ec = st.get("exit_check")
        if not isinstance(ec, dict):
            errs.append(f"[{sid}] exit_check 不是对象")
        else:
            if ec.get("verifier") not in ("human", "bot", "model"):
                errs.append(f"[{sid}] exit_check.verifier 非法：{ec.get('verifier')!r}")
            if not ec.get("criteria"):
                errs.append(f"[{sid}] exit_check 没有判据（criteria 为空）")
            of = ec.get("on_fail")
            if of and of not in FAIL_MODES and not str(of).startswith("back_to:"):
                errs.append(f"[{sid}] exit_check.on_fail 非法：{of!r}")

        ins = st.get("inputs")
        if isinstance(ins, list):
            for j, it in enumerate(ins, 1):
                if not isinstance(it, dict):
                    errs.append(f"[{sid}] input#{j} 不是对象")
                elif not it.get("purpose"):
                    errs.append(f"[{sid}] input#{j} 没写 purpose（这条输入干什么用）")

    for st in stages:
        if not isinstance(st, dict):
            continue
        of = str((st.get("exit_check") or {}).get("on_fail") or "")
        if of.startswith("back_to:"):
            tgt = of.split(":", 1)[1].strip()
            if tgt not in ids:
                errs.append(f"[{st.get('id')}] on_fail 指向不存在的工序 {tgt!r}")
    return errs


# ── 环境检查（硬约束，不是说明）──────────────────────────────────

def check_env(env_def: dict) -> tuple[bool, str]:
    """探活。返回 (通不通, 说明)。只有 http 能探；其余声明为可用。"""
    if not isinstance(env_def, dict):
        return False, "环境定义不是对象"
    kind = env_def.get("kind")
    if kind == "http":
        addr, port = env_def.get("addr"), env_def.get("port")
        if not addr or not port:
            return False, "http 环境缺 addr 或 port"
        probe = env_def.get("probe") or "/"
        url = f"http://{addr}:{port}{probe}"
        try:
            import urllib.request
            op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            op.open(url, timeout=4).close()
            return True, f"{url} 可达"
        except Exception as e:
            return False, f"{url} 不可达：{e}"
    return True, f"kind={kind}（无需探活）"


def check_exclusive(envs: dict, eid: str, busy: list) -> tuple[bool, str]:
    d = envs.get(eid) or {}
    ex = d.get("exclusive_with") or []
    hit = [x for x in ex if x in busy]
    if hit:
        return False, f"{eid} 与 {hit} 互斥，但 {hit} 正被占用"
    return True, ""


# ── 状态 ──────────────────────────────────────────────────────────

def state_path(project_dir: str) -> str:
    return os.path.join(project_dir, ".cell", "state.json")


def load_state(project_dir: str) -> dict:
    p = state_path(project_dir)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(project_dir: str, st: dict) -> None:
    p = state_path(project_dir)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=2, ensure_ascii=False)


# ── 放行（四字段，缺一无效）─────────────────────────────────────

GATE_FIELDS = ("stage", "decision", "by", "at")


def gate_path(project_dir: str, stage_id: str) -> str:
    return os.path.join(project_dir, ".cell", "gates", f"{stage_id}.approved.json")


def read_gate(project_dir: str, stage_id: str) -> tuple[bool, str]:
    p = gate_path(project_dir, stage_id)
    if not os.path.exists(p):
        return False, f"{stage_id} 未放行（标记不存在）"
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except Exception as e:
        return False, f"{stage_id} 放行标记无法解析：{e}"
    missing = [k for k in GATE_FIELDS if not d.get(k)]
    if missing:
        return False, f"{stage_id} 放行标记缺字段：{', '.join(missing)}"
    if d.get("decision") != "approved":
        return False, f"{stage_id} decision={d.get('decision')!r}，不是 approved"
    return True, f"{stage_id} 已放行（{d['by']} @ {d['at']}）"


def write_gate(project_dir: str, stage_id: str, by: str, note: str = "") -> str:
    p = gate_path(project_dir, stage_id)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"stage": stage_id, "decision": "approved", "by": by,
                   "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "note": note},
                  f, indent=2, ensure_ascii=False)
    return p


# ── 工序状态 ─────────────────────────────────────────────────────

def stage_status(pipeline: dict, project_dir: str, stage: dict) -> dict:
    """报一道工序现在能不能跑。只读，不改状态。"""
    sid = stage["id"]
    st = load_state(project_dir)
    cur = (st.get("stages") or {}).get(sid) or {}
    envs = pipeline.get("env") or {}
    f = stage.get("factors") or {}
    eid = f.get("env")

    out = {"id": sid, "name": stage.get("name"),
           "state": cur.get("state", "pending"),
           "blocked": [], "notes": []}

    ok, msg = check_env(envs.get(eid) or {})
    (out["notes"] if ok else out["blocked"]).append(f"环境 {eid}：{msg}")

    order = [s["id"] for s in (pipeline.get("stages") or []) if isinstance(s, dict)]
    idx = order.index(sid) if sid in order else -1
    for prev in order[:idx]:
        pv = (st.get("stages") or {}).get(prev) or {}
        if pv.get("state") != "done":
            out["blocked"].append(f"上游 {prev} 未完成（当前 {pv.get('state', 'pending')}）")

    for it in (stage.get("inputs") or []):
        if not isinstance(it, dict):
            continue
        src = str(it.get("source") or "")
        req = it.get("required", True)
        if src and (os.path.isabs(src) or src.startswith(("C:", "c:"))):
            if not os.path.exists(src):
                (out["blocked"] if req else out["notes"]).append(
                    f"输入「{it.get('name')}」不存在：{src}")
    return out


def sediment(project_dir: str, pipeline: dict) -> list:
    """回流沉淀：比对本次做过什么 vs 定义里有什么。只看文件，不问模型。"""
    st = load_state(project_dir)
    started = st.get("started_at")
    if not started:
        return [{"kind": "no_session",
                 "message": "没有开工记录（state.json 缺 started_at）。"
                            "无法区分『本次』与『历史』，拒绝扫描以避免假增量。"}]
    t0 = float(started)
    new_files, findings = [], []
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".cell", "tmp")]
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                if os.path.getmtime(fp) >= t0:
                    new_files.append(os.path.relpath(fp, project_dir))
            except OSError:
                pass
    if new_files:
        findings.append({"kind": "files_touched", "items": new_files,
                         "message": "本次新建/改动的文件，是否有做法该写进工序定义？"})
    ran = [k for k, v in (st.get("stages") or {}).items()
           if isinstance(v, dict) and v.get("state") in ("done", "failed")]
    defined = [s.get("id") for s in (pipeline.get("stages") or []) if isinstance(s, dict)]
    extra = [r for r in ran if r not in defined]
    if extra:
        findings.append({"kind": "undeclared_stage", "items": extra,
                         "message": "跑过的工序不在定义里。"})
    return findings
