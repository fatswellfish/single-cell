#!/usr/bin/env python3
"""单细胞 CLI —— 给不用桌面 app 的人

三种入口之一（另两种：desktop 原生面板、web dashboard 页面）。
三者共用同一个 backend 概念：这里直接读磁盘，不需要 gateway 在跑。

用法
----
    python cell_cli.py list                 列出所有细胞
    python cell_cli.py new "宝宝周岁照片"   打印启动指令（喂给 agent）
    python cell_cli.py show "名字"          看某细胞进度
    python cell_cli.py methodology          打印方法论全文
    python cell_cli.py gate "名字" <工序id> 放行
"""
from __future__ import annotations

import json
import os
import sys

CORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "core")
sys.path.insert(0, CORE)
import engine  # noqa: E402
import i18n    # noqa: E402
import prompt as prompt_mod  # noqa: E402

LANG_HELP = "--lang {zh|en}"


def root() -> str:
    return os.environ.get("SINGLE_CELL_ROOT") or os.path.join(
        os.path.expanduser("~"), "single-cells")


def cell_dir(name: str) -> str:
    if not name or "/" in name or "\\" in name or ".." in name:
        sys.exit(i18n.t("cli.illegal_name"))
    return os.path.join(root(), name)


def build_prompt(name: str, lang: str | None = None) -> str:
    """转发到 core/prompt.py —— 与 desktop/dashboard 同一份，不另写副本。"""
    return prompt_mod.build_prompt(name, lang)


def cmd_list():
    T = i18n.t
    r = root()
    if not os.path.isdir(r):
        print(T("cli.list_empty", root=r))
        return
    found = 0
    for n in sorted(os.listdir(r)):
        p = os.path.join(r, n, "pipeline.yaml")
        if not os.path.isfile(p):
            continue
        found += 1
        try:
            pl = engine.parse_yaml(open(p, encoding="utf-8").read())
            st = engine.load_state(os.path.join(r, n))
            stages = [s for s in (pl.get("stages") or []) if isinstance(s, dict)]
            done = sum(1 for s in stages
                       if ((st.get("stages") or {}).get(s.get("id")) or {}).get("state") == "done")
            print(f"  {n:24s} {pl.get('pipeline') or ''}   {done}/{len(stages)}")
        except Exception as e:
            print(f"  {n:24s} " + T("cli.parse_failed", error=e))
    if not found:
        print(T("cli.list_empty", root=r))


def cmd_new(name: str, lang: str | None = None):
    print(build_prompt(name, lang))


def cmd_show(name: str):
    T = i18n.t
    d = cell_dir(name)
    p = os.path.join(d, "pipeline.yaml")
    if not os.path.isfile(p):
        sys.exit(T("cli.not_found", name=name))
    pl = engine.parse_yaml(open(p, encoding="utf-8").read())
    print(f"\n{pl.get('pipeline') or name}   ({d})\n")
    for i, s in enumerate(pl.get("stages") or [], 1):
        if not isinstance(s, dict):
            continue
        info = engine.stage_status(pl, d, s)
        f = s.get("factors") or {}
        ec = s.get("exit_check") or {}
        gate = ""
        if ec.get("verifier") == "human":
            ok, _msg = engine.read_gate(d, s.get("id"))
            gate = "  [" + T("stage.approved" if ok else "stage.need_gate") + "]"
        flag = "" if not info.get("blocked") else "  ⚠ " + "; ".join(info["blocked"])
        state = info.get("state") or T("stage.state_pending")
        print(f"  {i}. {s.get('name') or s.get('id'):20s} "
              f"{state:10s} "
              f"{T('stage.executor')}={((f.get('executor') or {}).get('kind')) or '?':8s} "
              f"{T('stage.verifier')}={ec.get('verifier') or '?'}{gate}{flag}")


def cmd_methodology():
    p = os.path.join(CORE, "METHODOLOGY.md")
    if not os.path.isfile(p):
        sys.exit(i18n.t("cli.no_methodology"))
    print(open(p, encoding="utf-8").read())


def cmd_gate(name: str, stage: str):
    d = cell_dir(name)
    if not os.path.isfile(os.path.join(d, "pipeline.yaml")):
        sys.exit(i18n.t("cli.not_found", name=name))
    by = os.environ.get("USERNAME") or os.environ.get("USER") or "user"
    path = engine.write_gate(d, stage, by, "cli")
    ok, msg = engine.read_gate(d, stage)
    print(msg)
    print(i18n.t("cli.gate_marker", path=path))
    sys.exit(0 if ok else 1)


def cmd_lang(lang: str | None):
    """查/设语言。不带参数就打印当前语言。"""
    if lang:
        if not i18n.set_lang(lang):
            sys.exit(f"unsupported: {lang} (supported: {', '.join(i18n.SUPPORTED)})")
    print(i18n.current_lang())


USAGE = __doc__

if __name__ == "__main__":
    args = sys.argv[1:]

    # --lang 可以出现在任意位置：抽出来当全局设置
    lang_opt = None
    if "--lang" in args:
        i = args.index("--lang")
        if i + 1 < len(args):
            lang_opt = args[i + 1]
            del args[i:i + 2]
        else:
            del args[i:i + 1]

    if not args or args[0] in ("-h", "--help", "help"):
        print(USAGE)
        sys.exit(0)
    cmd, rest = args[0], args[1:]
    if cmd == "list":
        cmd_list()
    elif cmd == "new":
        if not rest:
            sys.exit(i18n.t("cli.usage_new"))
        cmd_new(rest[0], lang_opt)
    elif cmd == "show":
        if not rest:
            sys.exit(i18n.t("cli.usage_show"))
        cmd_show(rest[0])
    elif cmd == "methodology":
        cmd_methodology()
    elif cmd == "lang":
        cmd_lang(rest[0] if rest else lang_opt)
    elif cmd == "gate":
        if len(rest) < 2:
            sys.exit(i18n.t("cli.usage_gate"))
        cmd_gate(rest[0], rest[1])
    else:
        sys.exit(i18n.t("cli.unknown_cmd", cmd=cmd) + "\n\n" + USAGE)
