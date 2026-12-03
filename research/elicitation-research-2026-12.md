# Elicitation 提问原则调研 — 2026-12

> 用途：为「需求访谈 / elicitation」模块的提问原则提供有据可依的依据。
> 调研范围：① 什么设计让受访者中途放弃（dropout/fatigue）② 对话式 LLM interviewer 的失败模式 ③ clarifying question 的度量 ④ Ambiguity 处理（ClarifyGPT 等）⑤ JTBD 原方法。
> 纪律：所有数字均来自下文标注的来源；查不到的一律写「未查到」。
> 关联文件：`questioning-principles-v0.1.md`（判据表）——本文件是它第 6 节「待补」的调查证据。

---

## 一、什么设计会让使用者放弃（每条带数据或论文）

> 本模块的「受访者」是拿一个模糊名字（如 "coding cell"）来的用户，交互形态更接近**对话式访谈**而非一次性问卷。dropout 的机制在两类场景里高度同源：**认知负担、重复、无进展感、被问开放式难题**。下面分「问卷量化数据」和「对话 agent 实测」两块。

### 1.1 问卷/量表侧：量化 dropout 数据

**长度 → 完成率的台阶效应（不是线性）**
- SurveyRock 基于 85,900 个真实回复的 benchmark：
  - 1–5 题 99.4%；6–10 题 97.4%；11–15 题 98.0%；**16–25 题 77.1%；26+ 题 80.3%**。
  - **15 题以下基本平坦，跨过 15 题完成率从 98% 一步掉到 77%（−21 个百分点）。台阶，不是缓坡。**
  - 来源：https://surveyrock.com/blog/survey-completion-rate-benchmarks 、https://surveyrock.com/blog/how-long-should-a-survey-be

**开放式问题 = 明确扣完成率**
- SurveyMonkey：以多选题开场的问卷完成率 89%，以开放式（comment box）开场只有 **83%**（每 100 人少 6 人，仅因开场题看起来太费劲）。开放式题放靠后位置伤害更小。
  - 来源：https://uk.surveymonkey.com/learn/survey-best-practices/tips-increasing-survey-completion-rates
- SurveyRock：含 ≥1 道开放式题的问卷完成率 90.8%，纯封闭题 95.1%（**−4.3 个百分点**）。
- Qualtrics：**超过 3 道开放式题，完成率开始下降**。开放式题的费劲（想→组织→打字）是 drop-off 的主因。
  - 来源：https://qualtrics.com/articles/strategy-research/4-tips-for-preventing-drop-offs-in-surveys

**时间阈值（Qualtrics）**
- 桌面 >12 分钟、移动 >9 分钟的问卷，drop-off 开始急剧上升。衡量问卷长短应按「预计耗时」而非题数。
  - 来源：同 Qualtrics 上条。

**开放式题的耗时放大（Survicate，7,677 份问卷基准）**
- 无开放式题：中位完成 41 秒；加 1 道开放式题 → 72 秒；3–5 道 → 184 秒；**6–10 道 → 404 秒（接近纯选择题的 10 倍）**。3–5 题到 6–10 题之间中位耗时 +120%。
  - 来源：https://survicate.com/reports/survey-completion-time-benchmarks

**重复/量表矩阵 → 疲劳**
- Kantar：同一格式反复出现、用同一量表打一堆陈述（large statement battery），会让受访者加速、走神或直线作答（straight-lining）。**14 条陈述 vs 6 条陈述，dropout 从 12% 降到 2%（差 10 个百分点），问卷享受度下降 9%**。
- Kantar 另发现：**>25 分钟的问卷流失的受访者数是 <5 分钟问卷的 3 倍以上**。
  - 来源：https://kantar.com/inspiration/research-services/why-arent-people-finishing-your-surveys-pf 、https://kantar.com/north-america/inspiration/research-services/3-common-questionnaire-design-mistakes-pf

**疲劳的根本驱动（McKinsey 对 20+ 研究的综述，经 Sprinklr 转引）**
- 第一大驱动不是长度或频率，而是**「受访者认为不会有人根据结果采取行动」**（perceived inaction / broken feedback loop）。用户觉得答案会石沉大海时，完成动机断崖式崩塌。
  - 来源：https://sprinklr.com/blog/survey-fatigue

**疲劳的分类（学术综述，PMC11833437）**
- 四类：over-surveying（被问太多）／question fatigue（同一问题换着法问 = 重复）／long surveys／disingenuous surveys（受访者认为答了也没用）。
- 明确把 **repetitive questions**、**more open-ended questions**、**extensive follow-up questions** 列为疲劳诱因——三条都直接对应本模块的对话式访谈场景。
  - 来源：https://pmc.ncbi.nlm.nih.gov/articles/PMC11833437

### 1.2 对话 agent 侧：真实/模拟访谈的 dropout 实测

**会话式商品搜索：重复探测同一/无关属性 → 直接弃用（显式 patience model）**
- D2D 论文显式建模「用户耐心」：每次不满意轮（无关问题/差推荐）扣耐心，有帮助的交互补耐心，耐心耗尽即弃用。
- 实测：Full-LLM baseline 的**会话弃用率 51.5%**，D2D 压到 45.3%（约 −12%）。作者写明弃用主因就是**「被反复探测同一属性或无关属性」**。
  - 来源：https://arxiv.org/html/2606.24194v1（Attribute-Aware Preference Elicitation for Conversational Product Search）

**客服 chatbot：一次 breakdown 后「立即弃用」率约一半**
- 保险客服随机场测（MISQ）：非协作式修复策略下，**首次 breakdown 后立即弃用率 50.95%**；协作式修复策略降为 41.68%（多给 chatbot 一次机会的比例 +18.9%）。绝大多数对话只有一次 breakdown（71.6%），**第一次 breakdown 决定生死**。
  - 来源：https://misq.umn.edu/misq/article/50/2/497/3250/

**无进展 → 放弃话题（会话分析）**
- 任务型 chatbot 真实日志：当用户「没取得进展」时，**71.5% 的用户行为是放弃当前话题**（换新问题/离开对话/转人工）；重试原话题仅 28.5%（改述 11%、加字 5.5%、原样重复 5.2% 等）。→ 胜负在「能不能推进」，不在措辞。
  - 来源：https://doi.org/10.1145/3338286.3344407（When There Is No Progress with a Task-Oriented Chatbot）

**LLM 助手在软件工程任务：坏回复 → 弃用概率 ×11**
- 26 名参与者的复杂 Web 开发任务：**无用的回复使弃用概率提高 11 倍**；每多发一次 prompt 弃用概率下降 17%。最终 **17/26 因持续失败弃用**。
- 认知过载（F2，占 24%：冗长、无结构、整段重写而非局部编辑）是重要诱因，用户原话「Parsing 这些代码找该改的地方时我就想放弃」。
  - 来源：https://arxiv.org/pdf/2411.09916v2（"Should I Give Up Now?" Investigating LLM Pitfalls in Software Engineering）

**Guidance chatbot 里的「重复提问」迷思**
- 用户对 bot 重复提问的第一反应是**疑惑而非顺从**：「它是没听懂我，还是网络断了？是深挖还是又问同一个？」——重复提问会破坏用户对 bot 意图的确定性，进而流失信任。
  - 来源：https://people.cs.nycu.edu.tw/~armuro/pubs/hsu-et-al-2025-ichec.pdf（Guidance Frequency in Task-Oriented Chatbots）

### 1.3 汇总：本模块场景下，什么会让用户放弃

按机制归并（每条都有上文 1.1/1.2 数据支撑）：

1. **重复提问（同义改写再问）** —— question fatigue 核心（PMC 综述）；Kantar（14 vs 6 条 dropout 12%→2%）；D2D 弃用主因；用户第一反应是怀疑 bot 坏了。
2. **把几问并进一轮** —— 受访者往往只答第一个子问题、其余丢包（见 §二 InterviewBot：28.7% 多问轮，参与者常只答前半）。= 认知负担 + 丢信息双杀。
3. **开放式/费劲的题在早期出现** —— SurveyMonkey 开场开放式 83% vs 多选 89%。
4. **无进展感 / 感知不会有人据此行动** —— McKinsey 综述第一大驱动；task-oriented chatbot 71.5% 弃话题。
5. **认知过载（一次倒太多、整段重述而非推进）** —— LLM 助手弃用 ×11 的主因之一。
6. **一次 breakdown 就弃用** —— chatbot 首次 breakdown 立即弃用 ~50%。

**对设计的原则性推论（供判据表引用，非本文实证结论）：**
- 单轮单问（对抗「打包多问」）。
- 锚定用户原话、明确推进方向（对抗「重复」与「无进展感」）——与 LadderTeam 的 STALL/LOOP 判定直接呼应。
- 费劲的开放式问题留到中后段，早期用轻量确认建立节奏。

---

## 二、换个模型会怎么崩（LLM 当 interviewer 的实测失败模式）

> 来源集中在 2026 年的 benchmark / 实测论文。核心结论：**LLM 说漂亮开场很容易，难在「策略选择」和「长程交互管理」；自由发挥越多，效率越差。**

### 2.1 MLLM 真人访谈实测（InterviewBot，N=15，428 轮）
- **acknowledgment-heavy 但 probe-light**：确认+复述占全部轮次 34.1%，真正**深化追问（deepening probe）只占 4.9%**（占带问题轮次的 9.1%）→ 系统很少就某一点逼用户具体展开。
- **多问打包是系统性的**：**28.7% 的带问题轮次把 ≥2 个问题塞进一轮**，直接违背「一次一问」指令；参与者常只答第一个、丢掉其余。
- 三类社会动力学：disclosure calibration（低社交压力 → 更浅展开）；institutional legitimacy（信任随「事多大/委托给 AI 意味着什么」走）；**conversational grounding（内容锚定的转述——而非泛泛社交填充——才是用户感受到的「你在听」）**。
- 四种 breakdown：information loss（打包→只答一部分）；premature termination（用户还投入 bot 就收尾）；latency（长停顿让用户不确定 bot 还活着）；interruption（barge-in 误触发打断用户）。
  - 来源：https://arxiv.org/html/2608.10412v1（When the Interviewer Is a Bot）

### 2.2 InterviewPlayground 仿真（验证 InterviewBot 行为 + 找崩溃原因）
- 仿真环境预测 AI interviewer 表现，与人评的跨 12 项指标平均 Pearson **0.86** → 「用仿真 agent 预先测 interviewer 失败模式」可行。
- **最普遍的失败 = 重复提问**。模拟用户："Uh, I've already answered this like five times now, so no." / 真人："This is the sixth time you've asked me the same question, and the answer is no."
  - 来源：https://arxiv.org/html/2610.12023v2（InterviewPlayground）

### 2.3 InterviewBench（23 个开源+闭源 LLM 当 interviewer 的系统评测）
- 四条核心发现：
  1. LLM 能产出**流利的 interviewer 话术**，但在**策略选择、明确证据引导（evidence elicitation）、长程交互管理、应对不配合受访者**上仍差。
  2. 模型**能问完要求的问题，却经常没从受访者嘴里掏出清晰的答案**。
  3. **给模型越大的自由主导访谈，访谈反而越没效率**。
  4. 干扰事件（误解/拒绝/矛盾）很少让访谈停下（完成率 99.94%→99.90%），但**明显拖低质量**——满意度平均跌 **8.9 分**，backfill 准确率只变 0.3 分 → 主要失败是**交互性的：模型不修复断裂，只顾往下走**。
- 关键数字：绝大多数模型达到 100% 问题覆盖率，但**「说出口的真值」（spoken truth / 目标信息实际被答出）只有约一半到三分之二**（Gemini-3.1-Pro 54.4%–65.4%；Gemma-3-27B 低至 39.1%）。瓶颈在 **elicitation**：问了、拿到含糊/部分回答、就跳走。
- 一旦受访者说出答案，强模型转写结构化记录准确率 >97% → **卡点在「掏出来」，不在「记下来」**。
- **「告诉它该做什么动作」vs「让它自己选动作」差距巨大**：指定 move 时能写好，**自己判断「此刻该不该追问」就差得多**。例：Gemini-3.1-Pro 在 response 任务 94.9，GPT-4o 12.8，Qwen3-max 12.0。
- Agentic 更自主 → 更糟：Structured 工作流效率约 85，Agentic 降到 61–72；DeepSeek-V4-Pro 在 Adaptive 工作流效率 32.9、spoken truth 20.0（作者归因：**浪费轮次、循环、过早停止**）。
  - 来源：https://aclanthology.org/2026.findings-emnlp.2141.pdf 、二手综述 https://qualitati.com/blog/interviewbench-ai-interviewer-llm-benchmark-2026

### 2.4 旧作（LLM-as-an-Interviewer）里的三个 feedback 失败模式
- ① 错误批评已答对的部分；② **跨多轮原样重复同一条 feedback**；③ 死板地把参考解当唯一正确答案。
  - 来源：https://arxiv.org/html/2412.10424

### 2.5 汇总：换模型 / 换自由度会怎么崩

| 崩法 | 证据 | 与 LadderTeam 对照 |
|---|---|---|
| 重复/同义再问 | InterviewPlayground 最普遍失败；InterviewBench DeepSeek 循环 | 对应 LOOP（未跟进新信息→用户敷衍）|
| 打包多问 | InterviewBot 28.7% | 违反「一次一问」，直接丢信息 |
| 只确认不深挖（probe-light 4.9%）| InterviewBot | 对应 STALL（未锚定原话→复述不推进）|
| 问到了没掏出答案（拿半句跳走）| InterviewBench spoken truth ~50–67% | elicitation 瓶颈 |
| 自主度越高越差（浪费轮/循环/早停）| InterviewBench Agentic 效率崩 | 支持「程序化 State Gate」而非让模型自由发挥 |
| 坏回复 → 弃用 ×11、重复 → 弃用 | §1.2 | 崩塌 = 「重复 + 无进展」组合 |

---

## 三、怎样衡量「一个提问好不好」（clarifying question 度量）

> 共识：**不单评测单条问题的措辞，要评「整段对话的策略」**（问没问对时机、该不该停、掏没掏出来）。

### 3.1 多维度问题质量指标（AGENT-CQ / CrowdLLM）
- 7 个问题质量维度：**clarification（弄清原查询、不跑题）、on-topic、specificity（具体锁定而非泛泛）、usefulness（回答它能在多大程度上改善响应）、clarity（用户能否一眼看懂）、question complexity（是否引入原查询没有的术语/领域知识，越低越好）、overall**。
- 关键实证：**Usefulness 与总体质量关联最强（τ=0.80，ρ=0.90）**，之后 clarification（τ=0.76）、clarity（τ=0.75）、on-topic（τ=0.71）、specificity 中等（τ=0.63），**query complexity 几乎无关（τ=0.07）**。
- → **判断一个提问好不好，最重要的单一维度是「答了它能不能真正推进理解」**，而非措辞优雅或术语。
  - 来源：https://arxiv.org/html/2410.19692（AGENT-CQ）

### 3.2 完整澄清评测框架（Tri-Agent；QCA/RA/EA，LLM-as-judge）
- 三 agent（提问 agent / 模拟受访者 / 评判 agent）合成对话打分，五组维度：
  - **Ambiguity Handling**：Detection Accuracy（是否识别出歧义）、Completeness of Clarification（是否把缺失实体/维度问全，漏一处扣 1 分）。
  - **Question Quality**：Relevance（直击歧义源头）、Clarity & Conciseness（清晰无歧义简短）。
  - **Dialogue Efficiency**：轮次数。
  - **Final Question Alignment**：Semantic Fidelity（澄清后忠实不歪曲不幻觉）、Precision（不塞进原查询没有的实体/值）。
  - **Overall Task Success**：二值。
- 样例评分（200 对话均值，量级参考）：AH-DA 0.92，QQ-Rel 4.48/5，QQ-CC 4.25/5，平均 4.83 轮，Semantic Fidelity 4.38/5，OTS 0.87。
  - 来源：https://arxiv.org/pdf/2609.02054v1

### 3.3 把澄清当「策略」而非「单题质量」（RegretBench）
- 核心论点：**只评单条澄清题是否相关、歧义是否被检测、固定轮数后答案对不对——都错过主要问题**：**助手有没有在不过度交互的前提下识别用户目标**。模型可以问一句「听起来合理但没用」的问题；意图已清后继续问；过早收手；只在干净回复下表现好——per-turn 指标抓不到。
- **regret（后悔）目标**：相对参考澄清策略，模型损失了多少价值；同时报 intent resolution（意图解决率）、interaction cost、ineffective clarification（无效澄清惩罚）、平均轮数。
- 结论：**有效澄清 = 在对的时间问对的问题，意图一清就停**。最终成功率高 ≠ 澄清质量好。
  - 来源：https://arxiv.org/html/2607.21143v2（One More Turn, Less Regret）

### 3.4 多轮澄清 benchmark（ClarifyMT-Bench）
- 五维歧义分类：linguistic / intent / contextual / epistemic / interactional。
- 两个互补任务：① **clarification accuracy**（该问还是该直接答）；② clarifying question quality（LLM-as-judge + 人工，0–5 分，评 context appropriateness / relevance / helpfulness）。
- 结论：**模型在「显式信息缺失」（目标没写清、缺实体、属性缺口）上可靠，在「抽象歧义」（高层意图、隐性偏好）上质量明显下降**。人评与 LLM 评 Pearson 0.658（中等但对齐）。
  - 来源：https://arxiv.org/html/2512.21120

### 3.5 歧义检测 + 避免无谓澄清的代价度量
- SemRec-SV / CLAM 提出 **Adjusted Accuracy = Accuracy − λ·Unnecessary Clarification Rate**（λ=0.8）：**对本来已清楚的查询还去问澄清，要扣分**——提问质量含「不该问时闭嘴」这条负向约束。
- 歧义检测用 AUROC/Precision/Recall/F1（FTGate：all-MiniLM-L6-v2 + 分类头，AUROC >0.92）；澄清题质量用 ROUGE-L 对人工参考题打分。
  - 来源：https://nature.com/articles/s41598-026-60688-3

### 3.6 汇总：可落地的提问质量度量（供模块设计）

**单题维度（手工/LLM-judge，1–5 或 0–5）：** 有用性（权重最高）、澄清力（直击歧义不跑题）、清晰简洁、相关性。

**对话策略维度（必须整体评，不能逐题）：** intent resolution、interaction cost（平均/冗余轮数）、ineffective/unnecessary clarification（该闭嘴还问→扣分）、regret（相对参考策略亏损）、停止决策（意图一清是否及时停）。

---

## 四、Ambiguity 处理（ClarifyGPT 等）

**ClarifyGPT（FSE 2024）——「代码一致性检查」判歧义**
- 四段：① 测试输入生成 ② **code consistency check（判歧义）**：对同一需求采样 n 份代码，产出不一致 → 判定有歧义需澄清；③ reasoning-based 问题生成（先让 LLM 分析「歧义从哪来」再据此出针对性问题）；④ 增强代码生成。
- 效果：GPT-4 Pass@1 70.96%→80.80%（MBPP-sanitized）；人工评估确认能检测歧义并生成高质量澄清题。
- **借鉴价值**：歧义不是靠「猜用户意图」判的，是靠**多解不一致这个客观信号**判的（对「怎么做」类歧义尤其适用）。
  - 来源：https://arxiv.org/html/2310.10996 、https://github.com/ClarifyGPT/ClarifyGPT

**ReqClarifyBench（2026）——「问得好」≠「文档写得好」**
- 341 个仓库级任务，LLM 用户模拟器带多样人格。
- 结论：**澄清有效性更强 ≠ 需求文档质量更高**；LLM 跨不同用户人格表现差异巨大。
  - 来源：https://arxiv.org/pdf/2610.13022（Don't Guess, Just Ask）

**其他（同检索命中，未展开）**：ClarQ-LLM（Success Rate + Average Query Discrepancy）；APA（Alignment with Perceived Ambiguity，引导模型自消歧）；InfoQuest（多轮信息寻求需澄清）。需要时按关键词「ClarQ-LLM」「APA perceived ambiguity」追。
  - 来源线索：https://arxiv.org/pdf/2609.02054v1 的 related work 综述。

---

## 五、JTBD（Ulwick/Christensen）访谈原方法

> 两派：Christensen/Moesta 的「switch interview」（叙事、定性），Ulwick/Strategyn 的 Outcome-Driven Innovation（ODI，可测量、定量）。「拿名字收敛成工序定义」更接近 ODI 的「job map + desired outcome」一条线。

### 5.1 两派分野
| | Christensen/Moesta | Ulwick/ODI |
|---|---|---|
| 主要产出 | 「为什么切换」的故事 + 背后 job | job map + 按 underserved 排名的 desired outcomes |
| 主要方法 | 最近一次真实购买的访谈 | 先访谈 → 再定量问卷 |
| 优势 | 发现没预料到的 job 和竞争者 | 告诉先修哪个需求、差多少 |
| 风险 | 难量化 | 只跟「你列出的 outcome 列表」一样好 |
- 来源：https://lean-stack.io/guides/jobs-to-be-done

### 5.2 ODI 核心：opportunity score
- **Opportunity = Importance + max(Importance − Satisfaction, 0)**。
- 每个 desired outcome 用两个 1–10 分（重要性、满意度）。>10 分 = underserved（高重要低满意），<5 分 = over-served，优先打 10+ 簇。
- desired outcome 标准句式：**方向 + 度量 + 控制对象 + 情境修饰语**，例 "Minimize the time it takes to identify the correct drill bit size for the material being drilled"。
- Universal Job Map 把任何功能性 job 拆 8 步：define / locate / prepare / confirm / execute / monitor / modify / conclude。
  - 来源：https://uxcrush.com/jobs-to-be-done-template 、https://dovetail.com/customer-research/jobs-to-be-done-outcome-driven-innovation-scoring 、https://strategyn.com/jobs-to-be-done-template/

### 5.3 访谈结构
- **ODI 招募**：12–20 名「最近 30–90 天内做过该 job」的人（要具体记忆不是抽象偏好）。样本问卷 180–3000 人。
- **访谈弧线（45–60 分钟）**：① 设语境（角色/环境/频率）② 走时间线（重建一次最近具体执行：从哪开始、哪几步、用了什么工具/变通）③ 每步追问 desired outcome（想达成什么、哪步难、可能出什么错、怎么判断做得好）④ 探索切换与取舍（试过什么、为何换、妥协什么）。
- **Switch interview（Moesta）六阶段（60 分钟）**：first thought（「你意识到旧法不行那天发生了什么？」）→ active looking（搜了什么问了谁）→ decision（什么让你试用 X）→ anxieties（担心什么差点放弃）→ first use（第一次怎么用、意外在哪）→ new normal（现在有何不同）。招募 10–12 名最近 90 天内购买/切换者。
  - 来源：https://dovetail.com/customer-research/jobs-to-be-done-outcome-driven-innovation-scoring 、https://uxcrush.com/jobs-to-be-done-template 、https://productmasterynow.com/blog/tei-106-jobs-to-be-done-with-tony-ulwick

### 5.4 与「coding cell」场景的对照
- **job statement vs desired outcome 分离**（lean-stack）：job 是「要完成什么」（prepare priorities for a client review），desired outcome 是「怎么判断做得好」（minimize time to find open issues）。
- → 收敛模糊名字时：先锚 job（它要完成的功能性任务），再把「怎么算做完」拆成 8 步 job map 逐条问 desired outcome，最后用 opportunity score 排优先级。
- Christensen 原话（转引自产品播客）：JTBD 关注用户的**底层过程**而非用户画像或产品。

---

## 六、未查到 / 需注意的缺口

- **「1 对 1 结构化访谈」专用的 dropout 量化数字**：未查到统一 benchmark。现有数据来自问卷（§1.1）和 chatbot/LLM 助手（§1.2），两条线机制一致，但「moderated interview drop-off rate」的专用量化未找到。如需可再按关键词 `moderated interview drop off rate qualitative` / `interview fatigue qualitative research` 追。
- **澄清题质量度量的天花板**：ClarifyMT-Bench 报人评与 LLM-judge Pearson 0.658（中等），LLM-judge 打分有天花板——模块若自评提问质量，把它当「相对排序信号」而非绝对分数。
- **ClarQ-LLM、APA、InfoQuest 的细节**：只记名称与作用，未展开指标，需要时单独追。

---

## 附：可直接引用的关键数字速查

| 事实 | 数字 | 来源 |
|---|---|---|
| 问卷跨 15 题完成率台阶 | 98% → 77% | SurveyRock (85.9k responses) |
| 开场开放式题 vs 多选完成率 | 83% vs 89% | SurveyMonkey |
| 含 ≥1 开放式题 vs 纯封闭完成率 | 90.8% vs 95.1% | SurveyRock |
| 6–10 道开放式题中位耗时 | 404s（vs 无开放 41s）| Survicate (7677 问卷) |
| 14 vs 6 条量表陈述 dropout | 12% vs 2% | Kantar |
| >25 分钟问卷流失 vs <5 分钟 | >3× | Kantar |
| LLM 访谈「真值说出口率」 | ~50–67%（按模型）| InterviewBench |
| LLM 访谈深化追问占比 | 4.9% 轮次 | InterviewBot |
| 多问打包轮次占比 | 28.7% | InterviewBot |
| 干扰事件导致满意度跌幅 | −8.9 分 | InterviewBench |
| 最自主工作流 vs 结构化效率 | 32.9 vs ~85 | InterviewBench（DeepSeek 极端例）|
| 坏回复 → 弃用概率 | ×11 | LLM-SE 任务研究 |
| 客服首次 breakdown 立即弃用 | ~50%（非协作）/ 41.7%（协作）| MISQ 场测 |
| 澄清题质量最强单一维度 usefulness | τ=0.80 / ρ=0.90 | AGENT-CQ |
| ClarifyGPT 提升 | GPT-4 70.96→80.80 Pass@1 | FSE 2024 |
| ODI opportunity 公式 | Imp + max(Imp−Sat, 0) | Ulwick/Strategyn |
