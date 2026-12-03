#!/usr/bin/env python3
"""把真实 pipeline.yaml 渲染成一个可视化演示页。

数据来源 = examples/*/pipeline.yaml（就是刚装进 cells 的那两份），
不是手写假数据。改 yaml 后重跑本脚本即可更新演示。
"""
from __future__ import annotations
import sys, os, json, html

# 以脚本自身位置为锚，任何目录克隆都能跑
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from core import engine

EX = os.path.join(ROOT, "examples")
OUT = os.path.join(EX, "demo.html")

KIND_LABEL = {"bot": "机器人", "model": "模型", "command": "命令", "human": "人工"}
VER_LABEL  = {"bot": "机器人", "model": "模型", "human": "人工"}


def load(name):
    p = os.path.join(EX, name, "pipeline.yaml")
    pl = engine.parse_yaml(open(p, encoding="utf-8").read())
    errs = engine.validate(pl)
    return pl, errs


def esc(s):
    return html.escape(str(s if s is not None else ""))


def stage_card(s, i):
    f = s.get("factors") or {}
    ex = f.get("executor") or {}
    ec = s.get("exit_check") or {}
    kind = ex.get("kind", "?")
    who = ex.get("profile") or ex.get("model") or ex.get("command") or "人"
    ver = ec.get("verifier", "?")

    inputs = "".join(
        f'<li><b>{esc(it.get("name"))}</b>'
        f'<span class="p">{esc(it.get("purpose"))}</span></li>'
        for it in (s.get("inputs") or []))
    forbidden = "".join(f"<li>{esc(x)}</li>" for x in (f.get("forbidden") or []))
    criteria = "".join(f"<li>{esc(x)}</li>" for x in (ec.get("criteria") or []))
    outputs = "".join(
        f'<code>{esc(o.get("path"))}</code>' for o in (s.get("outputs") or []))
    onfail = ec.get("on_fail", "")
    if str(onfail).startswith("back_to:"):
        onfail = "退回 " + str(onfail).split(":", 1)[1]
    elif onfail == "retry_stage":
        onfail = "重做本工序"
    elif onfail == "stop":
        onfail = "停下等人"

    return f'''
    <section class="stage">
      <div class="st-head">
        <span class="num">{i:02d}</span>
        <span class="st-name">{esc(s.get("name"))}</span>
        <span class="chip kind-{esc(kind)}">{esc(KIND_LABEL.get(kind, kind))}执行</span>
        <span class="chip ver-{esc(ver)}">{esc(VER_LABEL.get(ver, ver))}验收</span>
      </div>
      <div class="rows">
        <div class="r"><span class="k">输入</span><ul class="v">{inputs or "<li class='none'>无</li>"}</ul></div>
        <div class="r"><span class="k">禁止</span><ul class="v forbid">{forbidden or "<li class='none'>无</li>"}</ul></div>
        <div class="r"><span class="k">产出</span><div class="v">{outputs or "<span class='none'>无</span>"}</div></div>
        <div class="r"><span class="k">验收判据</span><ul class="v check">{criteria or "<li class='none'>无</li>"}</ul></div>
        <div class="r"><span class="k">不合格</span><div class="v">{esc(onfail)}</div></div>
      </div>
      <div class="who">执行：<code>{esc(who)}</code></div>
    </section>'''


def section(pl, errs, cls):
    stages = pl.get("stages") or []
    envs = pl.get("env") or {}
    env_html = "".join(
        f'<div class="env"><b>{esc(k)}</b><span>{esc(v.get("kind"))}</span>'
        f'<em>{esc(v.get("note",""))}</em></div>' for k, v in envs.items())
    body = "".join(stage_card(s, i) for i, s in enumerate(stages, 1))
    badge = ('<span class="ok">validate 通过</span>' if not errs
             else f'<span class="bad">{len(errs)} 个错误</span>')
    return f'''
  <div class="cell {cls}" data-cell>
    <div class="cell-head">
      <div>
        <h2>{esc(pl.get("pipeline"))}</h2>
        <div class="sub">{len(stages)} 道工序 · {len(envs)} 个环境 {badge}</div>
      </div>
    </div>
    <div class="envs">{env_html}</div>
    <div class="flow">{body}</div>
  </div>'''


def main():
    soft, e1 = load("software")
    dram, e2 = load("drama")

    page = f'''<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>单细胞 · 两个流水线示例</title>
<style>
  *{{box-sizing:border-box}}
  body{{margin:0;font-family:var(--font-ui,system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif);
        color:var(--foreground,#e6e6e6);background:transparent;font-size:13px;line-height:1.55}}
  .tabs{{display:flex;gap:6px;margin-bottom:14px;flex-wrap:wrap}}
  .tab{{padding:6px 14px;border-radius:8px;border:1px solid var(--border,#333);
        background:transparent;color:var(--muted-foreground,#999);cursor:pointer;font-size:13px}}
  .tab.on{{color:var(--foreground,#fff);border-color:var(--accent,#4a9eff);
           box-shadow:inset 0 0 0 1px var(--accent,#4a9eff)}}
  .cell{{display:none}} .cell.on{{display:block}}
  h2{{margin:0 0 3px;font-size:16px;font-weight:600}}
  .sub{{color:var(--muted-foreground,#999);font-size:12px}}
  .ok{{color:#3fb950;margin-left:8px}} .bad{{color:#d9534f;margin-left:8px}}
  .envs{{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 16px}}
  .env{{border:1px solid var(--border,#333);border-radius:8px;padding:6px 10px;
        display:flex;gap:8px;align-items:baseline;font-size:12px}}
  .env b{{color:var(--foreground,#fff)}} .env span{{color:var(--accent,#4a9eff)}}
  .env em{{color:var(--muted-foreground,#999);font-style:normal}}
  .flow{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));
        gap:12px;padding:2px;align-items:start}}
  .stage{{border:1px solid var(--border,#333);border-radius:10px;
          padding:11px 12px;background:var(--card,rgba(255,255,255,.02));position:relative;
          overflow-wrap:break-word;word-break:break-word}}
  .st-head{{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px}}
  .num{{font-size:11px;color:var(--muted-foreground,#999);font-variant-numeric:tabular-nums}}
  .st-name{{font-weight:600;font-size:13px;flex:1 1 auto}}
  .chip{{font-size:10px;padding:1px 6px;border-radius:9px;border:1px solid}}
  .kind-human{{color:#e3b341;border-color:#e3b341}}
  .kind-model{{color:#a371f7;border-color:#a371f7}}
  .kind-command{{color:#4a9eff;border-color:#4a9eff}}
  .kind-bot{{color:#3fb950;border-color:#3fb950}}
  .ver-human{{color:#e3b341;border-color:#e3b341}}
  .ver-model{{color:#a371f7;border-color:#a371f7}}
  .ver-bot{{color:#3fb950;border-color:#3fb950}}
  .rows{{display:flex;flex-direction:column;gap:5px}}
  .r{{display:flex;gap:6px;align-items:flex-start}}
  .k{{flex:0 0 52px;color:var(--muted-foreground,#999);font-size:11px;padding-top:1px;
      white-space:nowrap}}
  .v{{flex:1 1 auto;min-width:0;margin:0;padding:0;list-style:none;font-size:11.5px}}
  .v li{{margin-bottom:2px}} .v li b{{font-weight:600}}
  .v .p{{color:var(--muted-foreground,#999);display:block;font-size:11px}}
  .forbid li{{color:#d9534f}} .check li{{color:#3fb950}}
  .forbid li::before{{content:"✕ ";font-size:9px}}
  .check li::before{{content:"✓ ";font-size:9px}}
  .none{{color:var(--muted-foreground,#666)}}
  code{{font-family:ui-monospace,Consolas,monospace;font-size:11px;
        color:var(--accent,#4a9eff);background:rgba(74,158,255,.08);
        padding:0 4px;border-radius:3px}}
  .who{{margin-top:8px;padding-top:7px;border-top:1px dashed var(--border,#333);
        font-size:11px;color:var(--muted-foreground,#999)}}
  .note{{margin-top:16px;padding:10px 12px;border-left:2px solid var(--accent,#4a9eff);
         color:var(--muted-foreground,#999);font-size:11.5px}}
  .note b{{color:var(--foreground,#fff)}}
</style></head><body>

<div class="tabs">
  <button class="tab on" data-t="software">软件流水线 · 需求到上线</button>
  <button class="tab" data-t="drama">短剧流水线 · 产品推广竖屏</button>
</div>

{section(soft, e1, "software on")}
{section(dram, e2, "drama")}

<div class="note">
  <b>这两份是真定义，不是示意图。</b>页面上每个工序的输入、禁止项、产出路径、验收判据，
  都从 <code>examples/*/pipeline.yaml</code> 直接读出来渲染，并且已经过 <code>validate()</code>。
  <br>执行者四形态（人工 / 模型 / 命令 / 机器人）在两条线上都出现了 —— 换任何 agent 框架都不影响。
  <br>颜色即责任人：<span style="color:#e3b341">黄=人</span> ·
  <span style="color:#a371f7">紫=模型</span> ·
  <span style="color:#4a9eff">蓝=命令</span> ·
  <span style="color:#3fb950">绿=机器人</span>。
</div>

<script>
  document.querySelectorAll('.tab').forEach(function (b) {{
    b.addEventListener('click', function () {{
      var t = b.dataset.t;
      document.querySelectorAll('.tab').forEach(function (x) {{
        x.classList.toggle('on', x === b);
      }});
      document.querySelectorAll('.cell').forEach(function (c) {{
        c.classList.toggle('on', c.classList.contains(t));
      }});
    }});
  }});
</script>
</body></html>'''

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(page)
    print("写出:", OUT, len(page), "字符")
    print("software 错误:", e1 or "无")
    print("drama 错误:   ", e2 or "无")


if __name__ == "__main__":
    main()
