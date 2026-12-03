# 关键词与推荐词（草稿）

> 代号固定为 `single-cell`。记忆解耦放在 GitHub 仓库描述和 topics 里。

---

## GitHub 仓库描述（Description，≤350 字符）

**主选：**

```
为什么叫单细胞：一层膜，膜内只有这个项目自己的东西——没有别的项目的笔记、没有上一轮废弃的方案、没有无关文档串味。项目存磁盘不存记忆，段与段只通过产物交接。引擎不调模型，执行者四形态可插拔，领域无关。
```

**备选（更短）：**

```
Memory-decoupled production harness. One cell = one membrane: only this project's own files inside. No cross-contamination from other projects or stale notes. YAML stages, deterministic gates, no LLM in the engine.
```

---

## 名字释义（对外必讲，别省）

**单细胞 = 单纯，不是小。**

| 别人可能误解 | 实际意思 |
|---|---|
| 「把任务切得很细」 | 切细只是手段。重点是**边界**：膜内只放这个项目自己的东西 |
| 「比大项目小一号」 | 一个 cell 可以是一条六工序的生产线，规模不限 |
| 「生物学概念」 | 借它的本意——独立成体、互不沾染 |

**要避开的具体病**：同一个目录躺着三个项目的笔记，模型把 A 的需求当成 B 的约束；上一轮废弃的方案还在上下文里，这一轮又用上；某个文档的"推荐配置"其实属于另一个产品线。

⇒ 这不是模型笨，是**信息没有边界**。

---

## GitHub Topics（≤20 个，全部小写，连字符）

```
agent-harness          # 核心定位
context-rot            # 记忆退化，主问题
memory-decoupling      # 记忆解耦，主卖点
deterministic-workflow
pipeline-as-code
workflow-engine
agent-orchestration
llm-agents
yaml
python
acceptance-gates
human-in-the-loop
process-automation
no-llm-in-the-loop
stage-gating
```

⚠️ **不要用的词**：`single-cell`（生物学）、`bioinformatics`、`scrna-seq`、`sequencing`。
代号叫 single-cell，但 topics 里放它会把仓库推进生物学搜索结果里。

---

## 一句话推荐词（按场景）

| 场景 | 文案 |
|---|---|
| **GitHub subtitle** | 项目不该活在 agent 的记忆里。 |
| **HN / Reddit 标题** | Agent 不会突然变坏，它是慢慢变坏的——把项目搬到文件系统上 |
| **对做过长项目的人** | 你有没有遇到过：聊到第 80 轮，它把你第 3 轮定好的设计改了，还改得理直气壮？ |
| **对 harness 用户** | 现有 harness 管的是"agent 有没有跑偏"。这个管的是"项目还在不在"。 |
| **技术一句** | Engine 里没有任何模型调用。它只判断能不能开工。 |

---

## 三段式介绍（可直接用于 README 顶部或发布帖）

**问题**

长会话里的模型不会突然坏掉，它是慢慢变的。早期定好的设计被压缩掉、相似方案互相污染、改过的地方没同步到下游。最麻烦的是——它照样能流畅地回答你，你看不出它已经把某个要害的值弄丢了。

**做法**

把项目的状态从对话里拿出来，放到磁盘上。项目被切成若干小工序，每段只拿到它该知道的东西，做完的产出落成文件，下一段从那文件开始。段与段之间不靠"记住"交接。

**依据**

NeurIPS 2026 的 *Your Agents Are Aging Too* 把这套退化拆成四个机制（compression / interference / revision / maintenance aging），用 400 次运行、10 种记忆系统、50–200 会话测出来。另有一份独立核查：约 300 token 的聚焦提示，在所有模型上都优于约 113K 的完整历史。

---

## 和别人的区别（一句话版）

| 对象 | 差别 |
|---|---|
| popcorn / Stepgate / harnesswright / scafld / agent-gauntlet | 它们全只服务写代码；这个领域无关（示例里有一条短剧流水线，一行代码都不写） |
| fletch | 它是 IDE，带隔离工作区；这个是纯定义 + 校验 + 状态，不绑编辑器 |
| looper | 它是帮你**设计** loop；这个是让项目**脱离记忆**存在 |
| LangGraph / Airflow / Temporal | 它们编排服务；这个编排**智能体的一次性产出**，且判断权不给模型 |

---

## 注意事项

- **别再说"进场输入验收没人做"** —— edictum 有 entry conditions，Stepgate 每 step 有 gates。这条已撤回。
- **别把"领域无关"当唯一卖点** —— 它是形态差异，不是问题差异。主问题必须是记忆退化。
- **要老实说没做执行器分派** —— 引擎里没有 `subprocess`，只判能不能开工。
