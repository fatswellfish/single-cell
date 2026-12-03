# 单细胞流水线定义格式 v1

> 这份文件定义**格式**，不含任何业务内容。
> 任何领域的流水线都可以用它描述：软件、音乐、图片、视频、PPT、文档。

---

## 一个流水线 = 环境 + 工序列表

```yaml
pipeline: <流水线名>
version: 1

# ── 环境：定义一次，全流水线引用 ──────────────────────
# 刻意不叫"配置"：它是硬约束，程序会在执行前检查它
env:
  <env_id>:
    kind: http | command | local | human
    # http    → 有地址和端口，程序会探活
    # command → 一条可执行命令
    # local   → 本地进程/工具
    # human   → 人等外部条件
    addr: <地址>
    port: <端口>
    probe: <探活路径>              # 如 /history
    exclusive_with: [<env_id>]     # 互斥：占用时另一个不许起
    switch_cost: <分钟>            # 切换代价，排产用

# ── 工序：按顺序执行，每个工序是一个"短任务" ──────────
stages:
  - id: <工序ID>
    name: <工序名>

    # 输入：任意条，每条写明用途。不限制条数和类型。
    inputs:
      - name: <输入名>
        from: upstream | asset | config | human
        # upstream → 来自某个上游工序的产出
        # asset    → 项目资产目录里的东西
        # config   → 项目配置
        # human    → 人提供
        source: <路径 / 工序ID / 配置键>
        purpose: <这条输入是干什么用的>
        required: true | false
        check: <进场验收判据>

    # 流程因子：调用本工序时显现，执行者照此 follow
    # 这是把"提示词里的要求"变成"硬流程"的地方
    factors:
      env: <env_id>                # 引用环境，不复制
      executor:
        kind: bot | model | command | human
        profile: <profile名>       # kind=bot（Hermes 用户）
        model: <模型名>            # kind=model（通用）
        endpoint: <地址>           # kind=model
        command: <命令行>          # kind=command
      sop:                         # 按顺序做的步骤
        - <步骤1>
        - <步骤2>
      forbidden:                   # 明确禁止的事
        - <禁止项>
      params: {}                   # 固定参数，执行者不许改

    # 产出：任意条
    outputs:
      - name: <产出名>
        path: <路径，可含占位>
        kind: file | dir | state

    # 出场验收：产出合不合格
    exit_check:
      verifier: human | bot | model
      verifier_ref: <profile名 / 模型名>
      criteria:
        - <怎么算合格>
      on_fail: retry_stage | back_to:<工序ID> | stop
```

---

## 三条硬规则

**1. 任何一步都必须四要素齐全，缺一不许执行**

`inputs` 里每条要说明用途、`factors` 要完整、`outputs` 要明确、`exit_check` 要有人负责。

**2. 约束不是说明文字，是程序检查**

`env` 的端口、`factors.forbidden`、`exit_check.criteria`，
**都会被执行器读出来做检查**。写在这里的东西，执行者没有"酌情"的空间。

**3. 每个工序只对自己那段负责**

验收的标准是本工序的输入和产出，不是"整条线好不好"。

---

## 为什么输入输出不许限死条数

不同领域不一样：

| 领域 | 可能的输入 |
|---|---|
| 出图 | 定妆照 + 分镜 + 禁用词表（用途各异） |
| 写代码 | 需求 + 现有代码 + 测试 |
| PPT | 大纲 + 模板 + 品牌规范 |

**所以格式不预设条数，只要求每条写清"用来干什么"。**

---

## 执行者的四种形态（保证通用性）

| kind | 适用于 | 备注 |
|---|---|---|
| `bot` | Hermes 用户 | 填 profile 名 |
| `model` | 任何环境 | 填模型 + 端点 |
| `command` | 任何环境 | 填一条命令，可调脚本/CLI/其他 agent |
| `human` | 任何环境 | 停下来等人 |

**没有把 Hermes 的 profile 概念写死进机制** —— `bot` 只是四种之一，
换一个 agent 框架，用 `model` 或 `command` 一样能跑。
