---
name: single-cell-builder
description: "Use when 要把目标产物做成可执行的工序链/建细胞/用单细胞harness。"
version: 1.0.0
category: workflow
tags: [harness, pipeline, cell, sop, constraint]
author: Martin
license: private
metadata:
  hermes:
    tags: [harness, pipeline, cell]
    related_skills: [single-cell-app, pipeline-stage-gating]
---

# 搭建一个单细胞（给 agent 的操作手册）

## When to Use

- 使用者说「我要做 X」「把这个过程固化」「做成流水线」
- 要把一个目标产物的生产过程变成可执行、可验收的工序链
- 已经装了 `single-cell` 插件，需要往里建细胞

## 你要做的事

**你不是执行工序，你是设计工序。** 执行由程序按定义线性推进。

拿到的目标产物 → 按方法论拆 → 写成 `pipeline.yaml` → 提交 → 使用者用和看。

## 第一步：读方法论原文（不许凭记忆）

```bash
curl -s "http://127.0.0.1:<gateway端口>/api/plugins/single-cell/methodology"
```

或用插件后端的 `get_methodology()`。

**方法论文件在磁盘上**：`C:\dev\software-projects\single-cell\core\METHODOLOGY.md`

**为什么必须重读**：它是这份 skill 的上游，会更新；凭记忆会漏掉最新要求。

## 六步法（方法论摘要，细节以原文为准）

1. **锁定目标产物** —— 必须具体到能检查。说不清怎么判断"完成"就回去问。
2. **倒推工序** —— 从产物往回推，不从开头往前编。每道工序要短。
3. **每道工序四要素** —— 输入（写 purpose）/ 流程因子（env+executor+sop+forbidden）/ 产出 / 验收。
4. **每步问一次「谁验收」** —— `human` / `model` / `bot`。**必须问使用者，不许自己定。**
5. **检查完整性** —— 交给引擎校验（`POST /cell`，或直接 import `core/engine.py` 的校验函数），别等跑到一半才报。
6. **跑一道验一道** —— 不许攒着跑。

## 定义模板

```yaml
pipeline: <名字>
version: 1
env:
  <env_id>:
    kind: http | command | local | human
    addr: <地址>
    port: <端口>
    probe: <探活路径>
    exclusive_with: [<env_id>]
stages:
  - id: <工序ID>
    name: <工序名>
    inputs:
      - name: <输入名>
        from: upstream | asset | config | human
        source: <路径或上游工序>
        purpose: <这条输入用来干什么>     # 必填
        required: true
        check: <进场判据>
    factors:
      env: <env_id>
      executor:
        kind: bot | model | command | human
        profile: <名>        # bot
        model: <名>          # model
        endpoint: <地址>     # model
        command: <命令>      # command
      sop:
        - <步骤>
      forbidden:
        - <禁止项>
      params: {}
    outputs:
      - name: <产出名>
        path: <路径>
        kind: file | dir | state
    exit_check:
      verifier: human | bot | model
      verifier_ref: <profile 或模型>
      criteria:
        - <怎么算合格>
      on_fail: retry_stage | back_to:<工序ID> | stop
```

## 入口（三种，共用同一后端）

| 环境 | 怎么开始 | 行为 |
|---|---|---|
| **Hermes Desktop** | 侧栏「单细胞」→ 新建细胞 → 填名字 → 开始 | **直接开新会话**，agent 立刻开始问 |
| **Web dashboard** | 同页签 → 新建细胞 | 指令进剪贴板，粘到对话里 |
| **CLI** | `python <插件>/cell_cli.py new "名字"` | 打印指令，喂给 agent |

用户说"帮我建个细胞"时，你直接按方法论开始问，**不需要他去点按钮**。按钮只是让不知道怎么开口的人有个起点。

**三入口必须共用同一套接口和同一份措辞**：`GET /api/plugins/single-cell/prompt?name=X` 返回启动指令，前端只负责投递，不自己拼话术。
指令措辞有两处副本（`dashboard/plugin_api.py: build_prompt` 和 `cell_cli.py: build_prompt`），
验证脚本 D3 会比对两处是否一致。**改一处必须同步改另一处。**

## 提交方式

```bash
curl -s -X POST "http://127.0.0.1:<端口>/api/plugins/single-cell/cell" \
  -H "Content-Type: application/json" \
  -d '{"name":"<细胞名>","pipeline_yaml":"<yaml 全文>"}'
```

**校验不过会返回 `ok:false` + errors 列表，且不落盘。** 按报错补齐再交。

## 提交前自查（14 条，程序会报错）

| 检查 | 不修会怎样 |
|---|---|
| 每道工序 id 唯一 | 报错 |
| inputs 每条写了 purpose | 报错 |
| factors 有 env / executor / sop | 报错 |
| env 引用的 env_id 在顶层定义过 | 报错 |
| executor.kind 与必填字段匹配 | 报错 |
| exit_check.verifier 是 human/bot/model | 报错 |
| criteria 非空 | 报错 |
| on_fail 的 back_to 目标存在 | 报错 |

## 硬规则（违反就是设计错了）

**1. 约束是程序检查，不是说明文字**
`forbidden` / `env` 端口 / `criteria` 都会被引擎读出来比对。**不许写成"请注意…"。**

**2. 不许替使用者决定谁验收**
到每道工序问一次，一次只问一个。

**3. 不许把环境写成每步重复**
`env` 定义一次，工序用 `env: <id>` 引用。重复写会冲突。

**4. 一道工序只干一件短任务**
要干半小时以上、要思考好几轮 = 太大，继续拆。

**5. 输入形式不限**
可以是文件夹、一个 `.md`、一批文件、上游产出。**只要每条写清 purpose。**

## 什么时候不该做细胞

- 目标是"探索""想清楚" → 拆不了，产不出可验收的东西
- 只有一步且不可再分 → 不需要细胞
- 某一步产出无法判断对错 → 链会断在那，**直说，不要硬套**

## 做完之后

校验通过（提交返回 `ok:true`）→ 告诉使用者几道工序、每道谁验收 → `pipeline.yaml` 落在项目里 → 界面会读它显示状态。

## 这份 skill 有两份副本，改完必须同步

- `$HERMES_HOME/skills/workflow/single-cell-builder/SKILL.md`（agent 从技能库加载的这一份）
- `$HERMES_HOME/plugins/single-cell/skills/single-cell-builder/SKILL.md`（随插件走的那一份）

**改哪一份都要拷到另一份**，否则同一套方法论在两个入口说法不一致——而「两处各说各的」正是这套东西要消灭的病。
插件的 Python 代码同理：改仓库、重跑安装、再验；直接改宿主副本会被下次安装覆盖。
