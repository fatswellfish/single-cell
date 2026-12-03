# 单细胞 · single-cell

**把项目从 agent 的记忆里搬出来，存到文件系统上。**

<sub>Project codename: `single-cell` · Memory-decoupled production harness</sub>

---

## 为什么叫「单细胞」

名字说的**不是「小」，是「单纯」**。

细胞是一层膜。膜内只放一个目标产物、一条工序链、以及这条链自己的状态；膜外的东西——别的项目、上一轮的讨论、无关的参考文档、另一个失败的尝试——**进不来**。

取名那一刻想避开的就是这件事：**交叉污染的文档**。

同一个目录里躺着三个项目的笔记，模型读文件时会把 A 的需求当成 B 的约束；上一轮废弃的方案还在上下文里，这一轮它又用上了；某个文档里写的"推荐配置"其实属于另一个产品线。这些都不是模型笨，是**信息没有边界**。

单细胞的回答是：**每个 cell 一个独立目录，膜内只有它自己的东西。**
换项目就换一个 cell，不是换一个提示词；旧的细胞不会被新项目读到，新项目也不会继承旧细胞的假设。

> 顺带说一句：`single-cell` 在生物信息学里指单细胞测序。这个词我们用它的本意——**独立成体、互不沾染**——而不是它的领域。

---

## 问题：agent 会老

长会话里的模型不会突然坏掉，它是**慢慢变**的：早期定好的设计被压缩掉、两个相似的方案互相污染、改了的地方没同步到下游。最麻烦的是——**它照样能流畅地回答你**，你看不出它已经把某个要害的值弄丢了。

> 一次措辞良好的回复，可能掩盖记忆已经不再提供的值。
> —— *Your Agents Are Aging Too*, NeurIPS 2026 ([arXiv 2605.26302](https://arxiv.org/abs/2605.26302))

该论文用 **400 次运行 / 10 种记忆系统 / 6 个模型 / 50–200 会话**，把退化拆成四个机制：

| 机制 | 什么意思 | 单细胞怎么解 |
|---|---|---|
| **compression aging** | 改写记忆时，丢掉了将来才用得上的细节 | 工序定义写进 `pipeline.yaml`，不进对话记忆 |
| **revision aging** | 派生状态随更新累积而崩塌 | 每道工序的产出是磁盘实体，不靠「记住」 |
| **interference aging** | 相似记忆堆积，把目标事实挤出去 | 每个 cell 一个独立目录，互不串味 |
| **maintenance aging** | 换个模型就静默回退 | 执行者四形态可插拔，换模型不动流程 |

独立的对抗性核查还给出了更直接的数：**约 300 token 的聚焦提示，在所有模型家族上都优于约 113K 的完整历史**；有效上下文通常只有宣传窗口的一半不到（13 个宣称 ≥128K 的模型里，11 个在 32K 时已跌破基线 50%）。

**所以「切短、走短交接」不是风格偏好，是绕开一个被测量过的失败机制。**

---

## 做什么

一个 cell = **一个目标产物 + 一条工序链 + 一套磁盘上的状态**。

```
目标产物 ← 倒推 ← 工序 N ← 工序 N-1 ← … ← 手上已有的东西
```

段与段之间**只通过磁盘产物交接**，不通过对话记忆。
每段只拿到它自己该知道的输入、该守的禁止项、该过的验收——**不给它看后面的事**。

```yaml
# 只写你真正要约束的东西，其余交给执行者
pipeline: 短剧流水线-产品推广竖屏
env:
  comfy: { kind: local }

stages:
  - id: keyframe
    name: 首帧出图
    inputs:
      - name: 分镜表
        from: upstream
        source: script
        purpose: 每镜按分镜表里的画面描述生成首帧
        check: 分镜表已通过 script 验收
      - name: 产品外观参考
        from: asset
        source: assets/product_ref.png
        purpose: 锁定产品外形与配色，不许生成走样的产品
    factors:
      env: comfy
      executor: { kind: command, command: python tools/gen_keyframe.py }
      forbidden:
        - 不许改动产品外形与配色
        - 不许跳过首张验证直接跑全部
      params: { first_shot_gate: true }
    outputs:
      - { name: 首帧图, path: work/keyframes/, kind: dir }
    exit_check:
      verifier: human
      criteria:
        - 产品外形与参考图一致
        - 每镜都有一张对应的首帧
      on_fail: retry_stage
```

---

## 三条设计原则

### 1. 引擎无智能，智能只在执行者身上

`core/engine.py` **不调用任何模型**。它只做四件事：读定义、校验定义、检查能不能进这一步、收回结果写状态。

判断「做没做完」的权力不在模型手里。模型说做完了不算，程序的检查通过才算。

### 2. 执行者是四种形态，不绑定任何框架

| kind | 用于 | 填什么 |
|---|---|---|
| `human` | 停下来等人 | — |
| `model` | 任何模型端点 | model + endpoint |
| `command` | 任意脚本/CLI/别的 agent | 一条命令 |
| `bot` | 具名 agent | profile |

**没把任何一家 agent 框架的概念写死进机制。** 换框架，用 `model` 或 `command` 一样跑。

### 3. 约束是检查，不是说明

`env` 的端口会被探活；`forbidden` 会被逐条比对；`exit_check.criteria` 为空就等于没验收，直接拒绝开工。
**写在定义里的话，执行者没有「酌情」的空间。**

---

## 它不属于 coding 领域

这一点和目前多数 agent harness 不一样。仓库里两个示例：

| 示例 | 工序 | 执行者分布 |
|---|---|---|
| **[软件流水线](examples/software/pipeline.yaml)** | 需求定性 → 方案拆分 → 实现 → 独立审查 → 预发 → 上线 | 人 2 / 模型 1 / 机器人 2 / 命令 1 |
| **[短剧流水线](examples/drama/pipeline.yaml)** | 卖点 → 分镜 → 首帧 → 图生视频 → 配音字幕 → 拼合 | 人 1 / 模型 1 / **命令 4** |

第二条**一条代码都不写，一个 bot 都不用**。同一个引擎、同一份格式。

---

## 快速开始

```bash
git clone <this-repo>
cd single-cell

# 看示例能不能过校验（不需要任何外部服务）
python -c "from core import engine; \
  pl=engine.parse_yaml(open('examples/software/pipeline.yaml').read()); \
  print(engine.validate(pl) or 'OK')"

# 建一个自己的 cell
python cell_cli.py new "我的流水线"     # 打印一段给 agent 的启动指令
```

定义完整后：

```bash
python cell_cli.py list          # 列出所有 cell
python cell_cli.py show "名字"    # 看每道工序能不能跑、卡在哪
```

---

## 状态在哪

```
~/single-cells/<cell名>/
  pipeline.yaml          # 定义（唯一的真相）
  .cell/state.json       # 每道工序当前状态
  .cell/gates/<id>.json  # 放行标记（stage/decision/by/at 缺一无效）
```

**随时清空对话，进度不会丢。** 这就是「把项目从记忆里搬出来」的具体形态。

---

## 校验强度

完整性不靠自觉：

- 缺工序名 / 缺输入 / 缺流程因子 / 缺产出 / 缺验收 → 拒绝开工
- `env` 引用了没定义的环境 → 拒绝
- `executor.kind=bot` 却没写 profile → 拒绝
- `verifier` 不是 human/bot/model → 拒绝
- `criteria` 为空（等于没验收）→ 拒绝
- `on_fail: back_to:X` 指向不存在的工序 → 拒绝
- 输入没写 `purpose`（这条输入干什么用）→ 拒绝

---

## 状态

**早期项目，不是能用的一键工具。** 说清楚边界，免得你白花时间：

| 现在有 | 现在没有 |
|---|---|
| 定义格式与解析器 | **执行器分派** —— 引擎不会替你调用 `command` / `model` / `bot` |
| 完整性校验（缺一不开工） | 自动推进（跑完一步自动进下一步） |
| 状态落盘与放行闸门 | 与具体 agent 框架的对接层 |
| 环境探活 | 失败自动重试 |
| CLI 三命令 + 定义生成 | |

`core/engine.py` 一行 `subprocess` 都没有 —— 它**只判断能不能开工，不负责把活派出去**。
这一点是刻意的（判断权和执行权分开，模型说自己做完不算数），但也意味着：
现在是「定义 + 校验 + 状态机」，不是「开箱即用的执行器」。

**`implemented: false` 的能力不会对外声称可用。**

## 许可证

待定（MIT / Apache-2.0 / AGPL-3.0）。

## 相关

- [PIPELINE_SPEC.md](core/PIPELINE_SPEC.md) — 定义格式
- [METHODOLOGY.md](core/METHODOLOGY.md) — 怎么把一个模糊目标问成可执行的工序链
- [research/](research/) — 竞品与证据
