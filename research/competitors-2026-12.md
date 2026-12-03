# 单细胞形态业界调研：工序链 + 验收闸门 + 无智能执行器

> 调研日期：2026-12-02
> 命题：把"重复性工作流水线固化成无智能执行器（短工序 + 每道工序有进场输入验收，验收验的是输入质量而非最终产物）"，业界/开源有没有人做过？叫什么名字？做到什么程度？
>
> 说明：每条结论均附真实 URL，来自检索结果原文（web_search / web_extract）。检索不到的一律标注"未查到"并写清搜过的关键词。

---

## 核心结论（先读这个）

**我们的形态 = 部分重合，但有明确空白。空白点在"工序级验收验输入质量而非最终产物"这一条，以及"执行器本身无智能、智能只在被调用层"的严格二分。**

两条最关键证据：

1. **最接近的学术工作**：ZTE 的 **Co-Sight Harness**（arXiv 2611.17696，2026-11），几乎一对一击中单细胞核心理念——"保持主干（backbone）固定，把工作流定义/状态/领域知识外置为版本化控制资产，用状态机 + 机器可查的 acceptance gates 强制执行，独立审计者给 trace 打分"。这是业界最接近我们理念的论文，但定位在"不改语言模型"，是 ZTE 内部生产系统，不是开源通用框架。
2. **最接近的工程产品**：**Fletch**（fwdai/fletch）——"deterministic workflow for non-deterministic agents"，明确主张"控制流属于引擎、不属于 LLM；gate 由引擎评估、不由 LLM 评估；agent 说自己做完不算，要确定性谓词通过才算"。这是把"无智能执行器 + 工序 gate"做到开源 IDE 产品级的代表。

但两者都不做单细胞的"**进场输入验收**"（`inputs[].check`——验本工序进场输入质量/用途）这条最独特的设计。它们验的都是**出场产出**（step done 谓词 / exit gate），不是进场输入。详见文末"关键差异"节。

---

## (A) 工作流编排

| 名称 | 一句话定位 | 解决什么问题 | 和单细胞的差异 | URL |
|---|---|---|---|---|
| Temporal | 持久化执行的分布式工作流引擎，workflow 代码必须确定、可重放 | 崩溃恢复、漫长任务状态持久化、正确性 | 确定性是针对 replay 正确性（重放必须产生同样调用序列），不是"无智能"；activity 是任意代码，无工序级验收语义 | https://docs.temporal.io/workflow-definition#deterministic-constraints |
| Prefect | Python 优先的动态工作流编排，flow/task 装饰器，持久化 + 人工暂停 | 把 Python 脚本变成可恢复、可观察工作流 | task 间无强制验收闸子；"pause for a person" 是人工暂停，不是进场输入质量验收 | https://prefect.io |
| Dagster | 以 Software-Defined Assets 为中心的编排，类型安全 + 运行时校验 | 数据资产建模、可测试可维护 pipeline | 有 schema/运行时校验，但对象是"资产/数据质量"，非"工序进场输入的可用性/用途"；重框架 | https://dagster.io/learn/data-pipeline-orchestration-tools |
| Argo Workflows | Kubernetes 原生 DAG/Steps 工作流，输入/输出 artifact 显式声明 | 容器化步骤编排、artifact 传递 | 有 inputs/outputs 声明与 `when` 条件，但 artifact 传递是文件搬运，非"进场输入验收"语义 | https://argo-workflows.readthedocs.io/en/latest/walk-through/artifacts |
| Airflow | 静态 DAG 调度器，task + operator | 定时批处理调度 | 无工序级验收概念，DAG 冻结在定义期 | https://airflow.apache.org |
| Dify | 低代码 LLM 应用编排，可视化节点连线 | 让非程序员搭 LLM 应用 | 节点连线是无智能的，但"节点"是 LLM 调用或工具连接，无"工序验收闸子"设计 | https://dify.ai |
| n8n | 低代码自动化工作流，节点 + trigger | 业务自动化 | 无工序验收语义，节点是集成不是工序 | https://n8n.io |
| LangGraph | 图状态机 + checkpointing + interrupt()，LLM 应用有向图 | 有状态、可恢复、带人工审批的 agent 编排 | interrupt 是"审批/人机交互暂停"，非"验输入质量"；控制流按节点代码/条件边，非纯线性 | https://docs.langchain.com/oss/python/langgraph/interrupts |
| AutoGen / CrewAI | 多 agent 对话协作框架 | 编排多 agent 轮次对话 | 无工序/验收概念，整条是 agent 自由对话 | https://github.com/microsoft/autogen / https://github.com/crewAIInc/crewAI |

---

## (B) Agent 约束 / Guardrails

| 名称 | 一句话定位 | 解决什么问题 | 和单细胞的差异 | URL |
|---|---|---|---|---|
| Guardrails AI | 用轻量模型做结构化 I/O 校验（RAIL 规范） | 大模型输出符合 schema、语义安全 | 校验是"输出护栏"，非"工序进场的输入用途验收"；无工序链概念 | https://www.guardrailsai.com |
| NeMo Guardrails | 五类 rail（input/retrieval/dialog/execution/output）在 LLM 前后拦截 | 输入安全、幻觉、PII、工具调用控制 | input rail 验"用户输入是否安全"（jailbreak），非"进场素材对不对/够不够"；rails 全会话共享，非线链 | https://docs.nvidia.com/nemo/guardrails/about-nemo-guardrails-library/rail-types |
| OpenAI Agents SDK | input/output/tool 三类 guardrail（tripwire）+ handoff `input_filter` | 输入/输出/工具参数校验 | **tool guardrail + handoff `input_filter` 最接近"工序间传输入验收"**，但它是框架原语，无"固化流水线"层；input guardrail 只跑在链首 agent | https://openai.github.io/openai-agents-python/guardrails |
| Claude Agent SDK | PreToolUse/PostToolUse hooks + canUseTool 权限回调，可 deny/modify | 工具调用前拦/改、人类审批 | hook 是"调用前拦一道"，可做成确定性 gate，但无"工序 + 验收"结构化流水线概念 | https://docs.anthropic.com/docs/en/agent-sdk/permissions |
| LangSmith | LLM app 的 tracing + evals + 部署监控 | 观测、评估、回归 | eval 是对"最终产物"打分，非流水线内每道工序的进场验收 | https://docs.smith.langchain.com |
| Braintrust | evals + traces + scorers，在线/离线持续评分 | LLM 质量回归、LLM-as-judge | scorer 验"最终产物"（root span input/output），非工序级进场输入验收 | https://braintrust.dev/docs/evaluate/interpret-results |

---

## (C) 流水线即产品

| 名称 | 一句话定位 | 解决什么问题 | 和单细胞的差异 | URL |
|---|---|---|---|---|
| DVC | data + pipeline 版本化，`stage add` 声明 cmd/deps/outs，DAG 重建 | 数据流水线可复现、依赖追踪 | 有 stage+deps/outs，但 deps 是文件哈希依赖（变了才重跑），非"进场输入质量验收"；命令是任意 shell，非智能执行者抽象 | https://dvc.org/doc/start/data-management/pipelines |
| MLflow Pipelines | 预定义模板化 ML 流水线（多步）+ 每步 yaml 配置 | ML 工程标准化、可复现 | 有步骤模板，但步是固定 ML 步，无通用"工序验收闸子" | https://mlflow.org/docs/latest/pipelines.html |
| Kubeflow Pipelines | K8s 上容器化 pipeline component，输入/输出 artifact | 可移植可复用组件 | component 是容器，无"验收"语义 | https://www.kubeflow.org/docs/components/pipelines |
| ZenML | MLOps 抽象层 + pipeline/step，带 materializer | 基础设施无关的 ML 流水线 | step 无工序验收闸子 | https://docs.zenml.io |
| Hamilton (Apache/DAGWorks) | 声明式 Python 函数 = DAG 节点，函数名 = artifact，自动推依赖 | 数据转换结构化、可测试、lineage | 函数级 DAG 是"无智能"纯计算链（精神内核接近），做数据转换，不做"执行者是 bot/模型/人"抽象，也无验收语义 | https://github.com/apache/hamilton |
| Flyte | 云原生 typed workflow，强类型输入/输出 | 大规模 ML/data 编排、类型安全 | 类型是编译期校验，非运行时"进场输入质量" | https://flyte.org |
| Metaflow | Netflix 的 @step 装饰器 + FlowSpec，DAG + foreach/branch/静态环检测 | 数据科学工作流人性化 | step 是方法，有图静态校验（环检测），无"验输入质量" | https://metaflow.org |
| Dagster Software-Defined Assets | asset 中心，`deps=` 声明资产依赖，自动 lineage | 数据资产可观测 | 最接近"工序=资产、验收=资产质量检查"，仍是数据资产域，不做通用 agent 工序 | https://dagster.io/learn/data-pipeline-orchestration-tools |

---

## (D) 学术 / 最接近的工作（重点）

| 名称 | 一句话定位 | 解决什么问题 | 和单细胞的差异 | URL |
|---|---|---|---|---|
| Co-Sight Harness（ZTE，2026） | 工作流定义/状态/领域知识外置为版本化控制资产，状态机 + machine-checkable acceptance gates 强制执行，独立审计者打分 | 长链业务工作流错误累积 + 活动所需知识与用户请求词汇不一致；不改模型前提下提升可靠性 | **最接近单细胞理念的论文**。但验的是出场 gate + 审计 trace，未见"进场输入质量验收"；且是 ZTE 生产系统非通用框架。配套 repo 存在（github.com/ZTE-AICloud/Co-Sight，1.1k star） | https://arxiv.org/abs/2611.17696 |
| Fletch（fwdai/fletch） | deterministic workflow 引擎：step = agent goal + deterministic gate，gate 由引擎评估不由 LLM 评估 | agent 是不可靠完成叙述者（"进程随机"是选择），用确定性 harness 包住随机 worker | **最接近单细胞的工程产品**。但 gate 是"出场 done 谓词"（verdict/commit/artifact/tests/approval），非进场输入验收；面向 coding 场景，非通用产物 | https://fletch.sh/blog/deterministic-workflows-for-non-deterministic-agents / https://github.com/fwdai/fletch |
| agent-gauntlet（n0an） | 受 Uncle Bob 启发，specifier→coder→cleaner→hardener 串行工序，每步对确定性 gate（CRAP/变异分数）循环直到通过，git worktree 隔离交接 | agent 把提示词质量规则当建议；确定性 gate 不衰减 | 有"每道工序 + 硬 gate"，但 gate 是"产出代码质量指标"（出场），非进场输入；单一 coding 域 | https://github.com/n0an/agent-gauntlet |
| AgentForge（mandarnilange） | 把 agent 当 harness：`llm`/`script`/`validate`/`transform` 步，`validate` 用 Zod/JSON Schema 卡 artifact，`gate` 做 phase 间人工审批 | 输出每 phase 就检查，坏输出不流入下 phase | 有"validate 卡 artifact"（近似工序验收），validate 是 schema 校验非"进场输入用途"；混合脚本+LLM，非纯线性执行器 | https://github.com/mandarnilange/agentforge |
| OpenPlanter（ShinMegamiBoson） | IMPLEMENT-THEN-VERIFY：父 agent 派活时写 acceptance criteria，完成后用便宜 judge 模型判 PASS/FAIL | 实现与验证必须不相关，消解 agent 自证完成 | 验证发生在**子任务完成后（出场）**，judge 是模型非无智能程序；单层递归，非整条固化流水线 | https://github.com/ShinMegamiBoson/OpenPlanter |
| AgentSpan (agentspan-ai) | plan-execute：一次规划 LLM 产出 JSON 任务图，之后编译为确定性 Conductor 子工作流，执行纯 Conductor 无 LLM 随机 | 把非确定部分（规划）和确定性部分（执行 DAG）硬切分开 | 切分"规划/执行"极接近单细胞"设计/执行"二分，但无工序验收语义，只有 DAG 执行 | https://github.com/agentspan-ai/agentspan/blob/main/docs/concepts/plan-execute.md |
| codeanvil-gcpds（V-SIL 方法，dramirezbe） | S0→G0→…→S3→G3 串链，每步 gate（G0 确定性脚本 gate，G1/G3 人 gate）直到 verified prototype | agent 驱动阶段 + 确定性 gate + 人 gate，保证每步可审计 | 有"阶段 + gate"但 gate 验产出（V-model），非进场输入；硬件原型域特定方法 | https://github.com/dramirezbe/codeanvil-gcpds |
| Hermes Agent issue #356（NousResearch） | 为 delegate_task 加 acceptance_criteria + 独立 judge（灵感来自 OpenPlanter） | 子 agent 结果无质量 gate | 与 OpenPlanter 同为"出场验收"，非进场输入验收，非固化流水线 | https://github.com/NousResearch/hermes-agent/issues/356 |
| Principled Human-AI Collaboration in Agentic Workflows（arXiv 2611.01566） | generate-verify 工作流统计框架，用专家评估校准 verifier 阈值与尝试次数 | 哪些货可无人工复核放行 | 理论框架，verify 是出场打分循环，非工序进场验收 | https://arxiv.org/abs/2611.01566 |

---

## 关键差异：有没有人做"工序级验收（验输入质量而非最终产物）"

**结论：直接命中者未找到。** 逐项排查：

| 候选 | 验的对象 | 是否"验输入而非最终产物" |
|---|---|---|
| Fletch gate | step 的出场 done（verdict/commit/artifact/tests/approval） | 否，验出场 |
| agent-gauntlet gate | 产出代码的 CRAP/覆盖率/变异分数 | 否，验出场 |
| NeMo input rail | 用户输入是否安全（jailbreak/PII） | 部分是"输入"，但验安全非"用途/质量充分性"，且无流水线 |
| OpenAI tool guardrail / handoff input_filter | 工具调用参数、传给下一 agent 的输入 | **最接近"工序间输入验收"**，但它是框架原语，非"固化工序链 + 无智能执行器"组合 |
| LangSmith / Braintrust scorer | 最终产物（root span output） | 否，验最终产物 |
| DVC deps | 文件哈希（是否变化） | 否，是缓存失效，非质量验收 |
| Co-Sight acceptance gates | 活动产出是否满足 gate | 否（出场 gate + 审计） |

**单细胞独有的、未找到完整复现的三点组合：**

1. **进场验收** `inputs[].check`——每道工序在进场时验"输入够不够 / 用途对不对 / 从哪来"，而不是等产出再验。这是防"废品往下流"的闸子，位置在工序前端，不在后端。
2. **执行器本身无智能**——engine 是纯线性推进器，智能只在 `executor`（bot/model/command/human）。业界（Fletch/AgentSpan/Co-Sight）都接近"control flow 归引擎、不归 LLM"，但单细胞连"执行者"都明确定义为四种可插拔形态，engine 自身不含任何判断。
3. **验收验的是"本工序的输入和产出，不是整条线好不好"**（PIPELINE_SPEC 硬规则 3）——单细胞明确写死，业界各框架验收几乎都是"最终产物 / 整体质量"。

---

## 结论：形态判定

**＝ 部分重合，但有明确空白。**

- **非"已被做烂"**：把"无智能执行器 + 工序链 + 验收闸子"三者**同时**做到的产品/论文，目前只找到 Fletch（工程）和 Co-Sight Harness（学术）两家，且都是 2026 年才出现，不存在"做烂"。
- **非"完全无人做"**：control-flow-归引擎（Fletch/AgentSpan）、确定性 gate（agent-gauntlet/AgentForge）、独立验收（OpenPlanter/handoff input_filter）这些**子概念**都有人分别做过，业界正朝同一方向收敛。
- **明确空白两点**：(1) 进场输入验收（`inputs[].check`，验输入质量而非最终产物）——未找到任何框架把这道闸子放在工序**前面**并做成一线执行器原语；(2) 把"无智能 engine + 四形态可插拔执行者"做成**领域无关**（软件/音乐/图片/视频/PPT/文档）的通用格式。业界现有实现要么绑 coding（Fletch/gauntlet）、要么绑数据（DVC/Hamilton）、要么绑单一 LLM 框架（OpenAI/Claude SDK）。

**一句话结论**：方向被 2026 年的 Fletch 和 Co-Sight Harness 验证是活的（都在冲"确定性 harness 包住随机 worker"），但"验输入而非验最终产物"这道闸子，以及"领域无关的无智能工序链"，是我们当前能占住的明确空白。

---

## 检索边界声明（哪些还没查）

- 未逐个点开 Temporal/Prefect/Dagster/Airflow/n8n/dify/Kubeflow/ZenML/Flyte 的**最新官方文档细节**，核对是否在 2026 末新增"工序验收"功能——判断基于公开定位文档与对比页，可能漏掉个别新特性。
- 未系统检索 arXiv 之外的预印本（ACL/NeurIPS 上的 "agent pipeline gating / stage gate" 专门论文），只覆盖 web_search 命中的论文级结果。
- 未专门搜制造业/软件过程管理术语（`incoming inspection`、`defect prevention gate`、`stage gate`）在 agent 语境下的移植研究。已搜关键词：`LLM workflow automation`、`agent harness`、`pipeline gating`、`stage gate 验收`、`deterministic harness non-deterministic agent`、`input gate verify intermediate artifact`、以及 D 类要求的四组关键词；未搜 `agent incoming inspection`。

如需，下一步可补：搜 `agent incoming inspection`、`stage gate LLM pipeline academia`，并反向工程 Fletch/Co-Sight 的进场校验实现细节，以确认空白点 (1) 是否仍然成立。
