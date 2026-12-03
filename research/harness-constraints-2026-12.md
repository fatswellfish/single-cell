# Harness 硬约束调研：让 LLM 问题生成换模型不跑偏

> 调研日期：2026-12。目标：需求访谈模块里，LLM 生成的问题带可程序验证字段（anchor / slot / tactic），换模型也不跑偏。
> 纪律：每条结论带 URL，查不到写「未查到」。

---

## 0. TL;DR（先给结论）

1. **约束解码（CD）能消灭结构错误，但消灭不了语义错误。** 这是所有独立 benchmark 的一致结论：schema 合法性能从 78–92% 拉到 100%，但内容正确率提升有限，有的还下降。
2. **anchor（=用户原话子串）是"可程序判"的一类，判据实打实：子串是否出现在用户原话里。** 但注意——引文研究显示"引用对≠引用诚实"，子串匹配只能证明"截取正确"，不能证明"所指正确"，这是锚点方案的固有上限，不是 bug。
3. **冷启动死锁是真问题，有 3 种成熟解法**（见 §5），推荐 **方案 2（首问标注 anchor=null + 开放式缺省）**，依据是 funnel 方法论文献 + fsm_llm 的 message-free step 机制。
4. **过度约束确实让输出变差，但根因在 prompt 层不在 decoder 层**，且可通过"先推理自由、后约束收口"恢复大部分损失（"reason free, constrain late"）。

---

## 1. Schema-constrained generation 的可靠性数据

### 1.1 核心结论：CD 保障结构、不保障语义

**JSONSchemaBench（arxiv 2501.10868）** — 10K 真实 JSON schema 横评 Guidance / Outlines / llama.cpp / XGrammar / OpenAI / Gemini：
- 开源自研框架里 **Guidance 合规率最高**，Outlines 因 `minItems/maxItems/enum/Array` 编译超时（40s–10min）合规率偏低。
- LM-only（提示词约束，不用 decoder）合规率最低。开放引擎 vs 闭源：闭源实现覆盖窄但合规率高（供应商只实现自己可靠支持的 schema 子集）。
- CD 可比无约束解码**快约 50%**，且对下游任务（连 GSM8K 这种低结构化任务）**最多提升 4%**。
- URL: https://arxiv.org/abs/2501.10868 ；benchmark 仓库 https://github.com/guidance-ai/jsonschemabench

**Constrained Decoding Eliminates Structural Failures（arxiv 2609.23742）** — 0.6B–4B 小模型，14 个结构化任务，native / Outlines / XGrammar 三条件：
- CD 使 schema 合法性 78.6–92.9% → **100%**（结构错误清零）。
- 但内容准确率仍存在 scale-dependent 语义差：类型强制（type coercion）可被 CD 完全救回；指令语义错误（多步 function calling）**CD 救不了**。
- 原文：**"Schema conformance is necessary but not sufficient for semantic correctness; CD's reach ends exactly where schema conformance ends."**
- URL: https://arxiv.org/abs/2609.23742

**When JSON Is Not Enough（arxiv 2607.18261）** — 餐厅点单 agent OrderBench：
- 最强模型两种模式都 100% schema 合法，但**语义成功仍只在 ~80%**；弱模型里 schema 合法的"不安全接受"达两位数。
- 结论：**structured output 是必要接口层，不是领域验证和 fail-closed 执行的替代品。**
- URL: https://arxiv.org/html/2607.18261v1

**Empirical Study for Structured Output Control in LLMs for SE（arxiv 2606.09395）** — TTMG（模板驱动）几乎消灭语法错误，但结构和语义错误仍在。
- URL: https://arxiv.org/pdf/2606.09395

### 1.2 框架差异（工程选型参考）

来自 JSONSchemaBench 的 maskbench 与 vLLM 讨论：
- **编译/速度**：llama.cpp 与 LLGuidance 编译近零延迟；XGrammar 快但复杂 schema 尾部（p95/p99）比 LLGuidance 慢 4–11×；Outlines 已大改、现在快于 XGrammar（功能覆盖另说）。
- **vLLM 默认后端 = xgrammar**，失败回退 guidance，再回退 outlines（源码 `_validate_structured_output`）。
- URL: https://github.com/guidance-ai/jsonschemabench/blob/main/maskbench ; https://discuss.vllm.ai/t/general-questions-on-structured-output-backend/1444

**对本项目的含义**：anchor/slot/tactic 字段都是简单枚举或子串引用，任何 CD 框架都能可靠约束。真正会掉链子的是**语义**（比如模型把 tactic / slot 填错值），这恰恰是 CD 覆盖不到、必须靠"模型判断 + 程序二次校验"分开处理的（见 §7）。

---

## 2. Semi-structured interview 的 open-first 原则（方法论依据）

**为什么第一问必须开放**——方法论依据明确，来自用户研究领域的漏斗法（funnel technique）：

**NN/g The Funnel Technique（Nielsen Norman Group）**：
- 访谈应从**宽泛开放式**问题开始（"Tell me about the last time…"），再逐步收窄到具体的开放式问题、最后到封闭式问题。
- 理由四条：让受访者放松开口 / 引导其讲故事 / 产出大量未预料的新信息 / **避免研究者 priming（诱导）受访者**。
- 先问封闭式问题会"泄露你关心什么，诱导受访者只给特定信息"。
- URL: https://www.nngroup.com/articles/the-funnel-technique-in-qualitative-user-research/

**NN/g Open-Ended vs. Closed Questions**：封闭式问题会 priming；因此访谈开场用开放式问题（伴随 open-question stems："Tell me about…" / "Walk me through…"）。
- URL: https://www.nngroup.com/articles/open-ended-questions/

**方法论映射到本案**：冷启动第一问时使用者还没说话，anchor 无处取——但**第一问本来就不该有 anchor**。开放式开场的目的就是"让使用者第一次开口"，第一次回答之后 anchor 才有原料。所以 anchor=null 不是死锁，是漏斗法的**正确初始状态**（详见 §5 方案 2）。

---

## 3. 哪些约束可程序化、哪些只能模型判断（Guardrails 边界 + 失败模式）

### 3.1 Guardrails 的验证流水线（framework 边界在哪）

**Guardrails AI** 的验证循环分四步：Call LLM → Parse（extraction + pruning + type coercion）→ Validate（schema 验证 + validator 执行）→ Reask（可选）。
- parse 阶段会**剪掉 schema 未声明的多余字段**、做类型强制（`"1"` → `1`），之后才跑 validator。
- on_fail 动作：`FILTER` / `REFRAIN` / `REASK` / `FIX` / `EXCEPTION` / `NOOP`。
- URL: https://guardrailsai.com/guardrails/docs/concepts/concurrency

**Pydantic AI harness 的三边 guardrail**：`InputGuardrail` / `OutputGuardrail` / `ToolGuardrail`，每个 guard 返回 allow / block / replace / retry / approve 五种结局之一。
- 关键不对称：input block 优雅拒绝（省 token）；output block 必须 raise（模型已产出不想暴露的内容）。
- URL: https://github.com/pydantic/pydantic-ai-harness/tree/main/pydantic_ai_harness/guardrails

### 3.2 "哪些能程序判、哪些只能模型判"的分界线——有直接论文

**LLMs Cannot Draw the Boundary of What an Agent Verifier Can Check（arxiv 2610.04699）** ——这是本调研最切题的一篇，给出"可判定性边界（decidability boundary）"：
- 规则分两类：**fixed check 能定死的** vs **需要 judge 的**。"日志保留 24 个月"几行代码就能判；"披露是否充分"任何代码都判不了。
- **模型无法自己判断哪条规则需要 judge**（作者称 self-decidability 不存在）：在监管文本上，模型分不清"可程序判"和"需人判"的边界。
- 解决办法（CoVer）：多模型交叉确认哪些谓词"可程序判"（对错方向不同的模型交叉，精确率 97–99%）；**且不信任标签，实际写出并执行那个 check**——读 agent 写不了的字段、干预其字段时检查会动、确定性重写时不误判。
- URL: https://arxiv.org/html/2610.04699v1

**The Verifier is the Curriculum（arxiv 2607.09709）**：确定性、无 judge 的过滤器（"工程是否 headless 干净启动"）比 learned judge 更能选出真正改进产物的候选；recall 几乎免费，但**搜索只在精确 gate 后才有收益**。
- URL: https://arxiv.org/abs/2607.09709

### 3.3 结构化输出的失败模式

- **语法错误**：CD 基本消除。
- **结构错误**：CD 大幅减少但仍存在（复杂 schema）。
- **语义错误**：CD 不触及，是主要残留（见 §1 各文）。
- **引用/锚点的两类隐性失败**（本项目 anchor 字段直接相关）：
  - **Attribution hallucination**：答对但引错出处（CiteVQA：最强系统 Strict Attributed Accuracy 只有 76.0，最强开源 MLLM 22.5）。URL: https://arxiv.org/html/2605.12882v1
  - **Disagreement collapse / citation-faithfulness illusion**：答案可能被完美引用但仍歪曲证据（引一个支持己方的源，静默丢掉对立方源）；entailment 和 attribution 指标全过，但结论不忠实。URL: https://aclanthology.org/2026.groundlm-1.17.pdf

> **对本项目的直接警示**：anchor 做"子串存在于用户原话"校验，只能保证"引用与原文字面一致"，**不能保证"问题真正指向用户关心的点"**。这是 anchor 方案的上限，必须由另一层（模型语义判断或人工）兜底，不能把 anchor 校验通过当成"问题合格"。

---

## 4. 现成对话状态机框架 + slot-filling 如何处理第一个问题

### 4.1 Rasa / Rasa Pro Forms（slot filling 的经典实现 + 已知坑）

**Forms 机制**（https://rasa.com/docs/rasa/forms ；https://rasa.com/docs/rasa-pro/nlu-based-assistants/business-logic）：
- form 激活后**逐个提示下一个未填 slot**（`utter_ask_<form>_<slot>`），全填满则 submit。
- slot mapping 三种：`from_entity`（任何 utterance 只要抽到实体就填，**不受意图限制**）、`from_intent`（可加 `conditions: active_loop + requested_slot` 限定只在被问时填）、`from_text`。
- **第一个问题的处理**：Rasa 的 form 本身就是"冷启动"设计——form 一激活就主动 `utter_ask_` 第一个 required_slot，不需要用户先说话。这等价于"第一问是开放式 seed 问题"。

**已知坑（社区反复踩，与本项目 slot-filling 直接等价）**：
- **全局 slot 自动填充污染**：`affirm`/`deny` 这种通用意图会**在错误位置提前填满 slot**（用户答上一题，却把下一个 slot 填了）。社区共识解法是**只用 form + `auto_fill: false` + `conditions` 限定 requested_slot**，或给 slot 造唯一实体。
- URL: https://forum.rasa.com/t/slot-form-intent-affirm-deny-get-filled-with-the-first-recognized-intent-affirm-deny-at-the-wrong-places/54311 ; https://forum.rasa.com/t/how-to-prevent-slot-filling-from-previous-intent-if-the-intent-is-the-same/54622 ; https://forum.rasa.com/t/how-to-circumvent-automatic-slot-filling-in-rasa-3/54510

> **映射到本案**：slot-filling 的"通用枚举值填充污染" = 本方案的 **tactic/slot 枚举值错误赋值**问题。解法同构：用"当前请求的槽位"这个状态变量限定哪个字段此时可被填，而不是让模型全局自由填——这正是硬校验要锁的。

### 4.2 状态机强制框架（比 Rasa 更硬，更贴"换模型不跑偏"目标）

**Concordat: Typed Sessions for LLM Agents（arxiv 2610.37461）** ——最贴题的一篇：
- 把 agent 当"接口是有限状态协议的类"，**每个 turn 只给模型看当前状态下合法的工具**，state 外的调用在产生副作用前就拒绝。
- 协议在定义时检查；子类若绕过父类协议则被拒（Liskov 型）。
- **关键做法：靠"扣留非法工具"而非"请求模型别用"来约束**——这跟"程序校验 anchor/slot/tactic"是同一种思路：不是让模型自律，而是让模型客观上做不到。
- URL: https://arxiv.org/html/2610.37461v1

**OpenAI Realtime Voice Bot（工程实践）**：8 阶段 FSM，工具调用是**唯一的状态跃迁方式**（模型无法靠生成文本跳阶段）；turn-count watchdog 在工具必须的 stage 连续两轮无工具调用时强制注入要求工具调用的系统消息；参数校验用 state-of-record 而非信任 LLM 参数。
- URL: https://dhaines.dev/projects/openai-realtime-voice-bot

**fsm_llm（开源工程框架，直接解决冷启动）** ——最关键的工程发现：
- 纯 Python FSM + LLM 混合，JsonLogic 转移规则（可单测、可预测），**仅当最低优先级规则并列时才对模型提问**。
- **`advance()` / `run_until_terminal()`：Steps without a user message**——即**没有用户消息也能推进一轮 turn**。这是冷启动死锁的标准解法：FSM 初始态→主动 seed 一个开放问题→返回等用户，不依赖用户先说第一句。
- URL: https://github.com/NikolasMarkou/fsm_llm

**LangChain / OpenAI Agents SDK 的 tool_choice**：`required` 强制模型必须调用工具、`特定工具名` 强制调用指定工具、强制 function calling 保证结构化。也是"程序强制替代模型自律"的原语（但注意其代价，见 §6）。
- URL: https://openai.github.io/openai-agents-python/agents ; https://developers.openai.com/api/docs/guides/function-calling

---

## 5. 冷启动死锁的 3 种解法（重点）+ 各自代价 + 推荐

**问题定义**：第一问时使用者还没说话，anchor（=使用者原话子串）无从取，而硬校验又要求 anchor 可取。

### 方案 A：撤回约束（首问豁免校验）

- 做法：第一问不校验 anchor（anchor 字段设 null/optional），或首问走"无 anchor 的开放问题"通道。
- **代价**：校验逻辑出现一处分叉（首问 vs 后续），"换模型不跑偏"的保证在首问失效——而首问恰恰定调整个访谈方向，是最不该失控的一环。
- 依据：违反 funnel 法的开放式开场原则（§2），且首问的重要性让"免检"风险放大。

### 方案 B：开放式缺省 + anchor=null 显式标注（推荐）

- 做法：**第一问仍带完整 schema，但 anchor 字段显式填 null，tactic 填 `open`（枚举里的开放式策略）**。anchor=null 是一个**合法的、被程序确认的状态值**，不是"没填"。程序校验通过 anchor 是否为 null 来区分"首问"与"后续"，后续问题若 anchor=null 则报警。
- 依据（方法论）：funnel 法——开放式开场让用户首次开口，第一问**本来就不该有 anchor**（NN/g §2）。没有 anchor 不是 bug 而是正确初始状态。
- 依据（工程）：fsm_llm 的 `advance()` message-free step 证明"无用户消息也推进一轮"是成熟机制（§4.2）；Rasa form 主动 `utter_ask_` 第一个 slot 同理。
- **代价**：最小。只需在 schema 里给 anchor 定义"null = 首问"语义，校验器对首问/后续区别对待。首问的"跑偏"风险仍在，但被 `tactic=open` + 开放性 prompt 约束，且首问本来就该开放。
- **风险残留**：第二问起 anchor 就必须非 null，若模型第二问仍不引用用户原话，程序会报警——这是要的行为，不是误报。

### 方案 C：注入种子（伪造一个"初始输入"）

- 做法：给第一问注入一个人造的初始用户语句（如系统 prompt 里塞一段"用户尚未开口，询问其目标"作为伪 anchor 源），或把"访谈目标"本身当成锚点。
- **代价**：伪 anchor 会让"anchor=用户原话子串"的校验语义失真——校验通过的不再是真·用户原话，而是系统造的句子。长期会让 anchor 这个硬字段失去"可追溯用户真实意图"的意义，等于悄悄把锚点方案架空。
- 依据：Concordat 论文的教训——系统 prompt 层"请求模型遵守"会被模型视作建议，约束必须落到**模型客观上做不到**的层面；伪造锚源是反其道（给模型喂可引用的假源，削弱校验的可信度）。

### 推荐：方案 B

**理由链**：① 方法论上，第一问开放式是漏斗法的硬要求（NN/g），anchor 首问为 null 是正确语义而非妥协；② 工程上，fsm_llm `advance()` 与 Rasa form 主动首问证明"无用户输入主动推进"是成熟模式；③ 校验可信度上，方案 A 留分叉、方案 C 污染锚源，只有 B 在"不破坏 anchor 语义"与"不失控首问"之间代价最小。**核心配套**：把 `anchor=null` 定义成 schema 里的一等状态（而不是缺省/意外），用枚举 lock 住，这样换模型也不会把"首问"和"漏填 anchor"混为一谈。

---

## 6. 过度约束是否让 LLM 输出变差（研究结论）

**结论：会，但根因在 prompt 层，且可恢复。** 这组研究高度一致，且直接促成"reason free, constrain late"的实操原则。

**Let Me Speak Freely?（arxiv 2408.02442，Tam et al. 2024）** ——最早系统研究之一：
- 格式限制显著损害推理；**约束越严，推理任务降幅越大**；但对分类任务 JSON-mode 反而更好（限制答案空间）。
- 100% 的 GPT-3.5 JSON-mode 把 `answer` 放在 `reason` 前，导致直接作答而非 CoT。
- URL: https://arxiv.org/html/2408.02442v1

**The Format Tax（arxiv 2604.03616）**：
- JSON/XML/LaTeX/Markdown 结构化要求**显著降低**开放权重模型推理与写作表现。
- 关键诊断：**降损主导在 prompt（格式要求指令本身），不在 decoder（采样偏置只占小部分）**。
- 解法：**把推理与格式化解耦**——先自由生成再第二遍重排格式，或单次生成里开 extended thinking，即可恢复大部分损失。
- 最近闭源模型几乎无 format tax → tax 非结构化固有，是开放权重模型的未补齐缺口。
- URL: https://arxiv.org/html/2604.03616

**Capacity, Not Format（arxiv 2606.09410）**：
- 结构化格式是**容量依赖**的：有富余的模型（Sonnet）JSON 与 CoT 无显著差（88.7 vs 89.3）；逼近容量上限的模型（Haiku）JSON 掉 36.2pp、GPT-4o-mini 掉 28.0pp。
- 根因是 **premature serialization**（推理未完成就被迫产出 schema 合规 token）；**推理先于结构化提交，性能就恢复**。
- URL: https://arxiv.org/html/2606.09410v1

**Structure Tax（arxiv 2610.12056）**：
- tax 取决于 **schema 设计（字段顺序）而非结构本身**：reasoning-first 字段顺序匹配或超过自由格式，answer-first 陡降（尤其小模型）。
- 关键问题从"要不要结构化"重定义为"如何结构化以保推理"。
- URL: https://arxiv.org/abs/2610.12056

**The Constraint Tax（arxiv 2605.26128）**：
- 硬 answer-only schema 解码把 schema 合法率 61.5%→100%，但答案准确率 19.7%→11.0%，错误但 schema 合法的输出 49.5%→88.9%。
- 实用模式：**"reason free, constrain late"（延迟打包）**。
- URL: https://arxiv.org/pdf/2605.26128

**Constrained Decoding: Harmful or Beneficial?（arxiv 2610.35328）**：
- 从三约束分类（format / validity / reasoning）理论证明：当 prompt 与语法对齐时，CD **只排除非法生成，不应损害性能**；实验上在匹配 prompt+格式下，CD 持续优于无约束。
- 降损实源于 **prompt 层约束**而非 CD 本身。
- URL: https://arxiv.org/pdf/2610.35328v1

> **对本项目的实操结论**：anchor/slot/tactic 是**轻量字段**（子串 + 枚举），不是重型 schema，不会触发容量税。但要防两个坑：① 别把"限制答案空间"用过头——对分类/枚举（tactic/slot）有益，对开放推理有害；② 若某问需要模型"从用户原话里挑锚点 + 推理"，让字段顺序**先推理后填锚**（reasoning-first），并把"挑 anchor"这个动作与"给出开放问题"分开，别让 schema 逼模型在没想清楚前就锁定字符串。

---

## 7. 哪条必须程序判、哪条只能模型判（分界线专节）

综合 §1 / §3 / §6，本项目的分界线：

| 类别 | 判据 | 由谁判 | 依据 |
|---|---|---|---|
| **anchor 是否存在/是否为用户原话子串** | 机械子串匹配 | **程序判（硬）** | 可判定边界理论：词汇级、机械可判 |
| **anchor 是否指向用户真正关心的点** | 语义相关 | **模型判（软）+ 用户兜底** | 引文研究：字面正确≠所指正确（disagreement collapse / attribution hallucination）|
| **slot 是否在枚举内** | 枚举成员检查 | **程序判（硬）** | CD 对 enum 覆盖最可靠 |
| **slot 值选得对不对（语义上该归哪类）** | 语义归类 | **模型判（软）** | semantic gap 是 CD 覆盖不到的尾巴 |
| **tactic 是否连续 3 次相同（报警）** | 计数规则 | **程序判（硬）** | 纯机械计数 |
| **tactic 选得适不适合当前上下文** | 策略合理性 | **模型判（软）** | 策略选择是语义判断 |
| **字段类型 / schema 合法性** | schema 校验 | **程序判（硬，CD 可保证）** | §1 全组论文 |
| **问题本身问得好不好、开不开放** | 质量判断 | **模型判（软）+ 可能需用户拍板** | 过度约束损害生成质量（§6）|

**一句话分界线**：**"能否用一个不看内容的确定性函数判定"就是程序判 vs 模型判的分水岭。** 子串存在、枚举成员、类型、计数——能写死成 Python 函数 → 程序判。所指是否准确、归类是否正确、策略是否合适、问题是否开放——需要理解语义 → 模型判。来源支持：arXiv 2610.04699 的 decidability boundary（模型自己分不清这条线，故必须人在设计期把线画死，且用多模型交叉确认这条线，再实际执行写出的 check）。

---

## 附：主要来源索引（全部已内联 URL）

- Constrained decoding 可靠性：2501.10868, 2609.23742, 2607.18261, 2606.09395
- 框架速度/选型：jsonschemabench/maskbench, vLLM discuss 1444
- Open-first 方法论：NN/g funnel + open vs closed（nngroup.com）
- Guardrails 边界：guardrails-ai docs, pydantic-ai-harness, 2610.04699, 2607.09709
- 引用/锚点失败模式：2605.12882 (CiteVQA), 2026.groundlm-1.17 (disagreement collapse)
- 对话状态机：rasa.com forms, 2610.37461 (Concordat), dhaines.dev voice bot, github.com/NikolasMarkou/fsm_llm
- 过度约束：2408.02442, 2604.03616, 2606.09410, 2610.12056, 2605.26128, 2610.35328

**未查到 / 留白**：
- 没有单一权威文献直接研究"需求访谈 LLM 的 anchor 字段"这一特定设计——anchor=用户原话子串是本项目独有设计，上面引用的引文诚实性研究是最近的类比，不是同构结论。
- Botpress / Dialogflow 的 slot-filling "第一个问题"官方处理细节未逐条核实（本调研只核了 Rasa，因 Rasa 开源可查文档与社区帖）。若需 Botpress/Dialogflow 的机制级细节，需另行单独调研。
