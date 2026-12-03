# 提问原则的稳妥性判据（草稿 v0.1）

> 状态：待三路调研回收后修订。本文件是**判据表**，不是散文——每条都必须能机械回答"是/否"。
> 日期：2026-12-02

## 0. 为什么要这份文件

用户原话：「我们这样还是沿着 agent 以及模型的惯性在问问题，很可能没等使用者答完，就已经不耐烦的放弃了，因为收敛方向是不确定且无效的。」

拆成两个独立失败：
1. **不耐烦放弃** —— 提问方式让使用者累
2. **收敛方向不确定且无效** —— 收窄的方向本身是错的

第 2 条更致命：**方向错了，问得再舒服也是白问。**

---

## 1. harness 与 bot 的分界线（核心）

用户原话：「你要让这套系统保险，确保是harness而不是变成第二个bot。」

| | bot 逻辑 | harness 逻辑 |
|---|---|---|
| 可靠性来源 | 模型当场靠得住 | **程序卡住了什么** |
| 换模型 | 直接漂移 | 只能在格子里挪 |
| 该不该停 | 问模型"够了没" | 程序算：槽位齐了没、有无新增 |
| 有没有跑题 | 模型自己觉得没跑 | 程序比对已确认锚点 |
| 是否重复 | 模型自己记得 | 程序统计同策略连续次数 |

**判据：如果一个规则只能靠"提示模型注意"来生效，它就是 bot 逻辑，不是 harness。**

直接支撑（arXiv:2608.17029, LadderTeam）：
> "(2) **State Gate** where authoritative and **non-LLM programmatic logic** evaluates state completion, circularity, and stall conditions."

判定终止/循环/停滞的是**程序**，不是模型。

---

## 2. 已被证实的两种致命失败形态

来源：arXiv:2608.17029 §3.1.3

### STALL（停滞）—— 对应"使用者不耐烦"

> "The STALL behavior activates when an interviewer issues a **generic question without anchoring it in the user's words**, causing the user to **repeat a non-advancing response**."

- 成因：问题没有用使用者自己的词锚定
- 症状：使用者复述同一句话，不再推进
- **这正是我犯的错**——抛自己的 A/B 选项，让他反复解释

### LOOP（循环）

> "The LOOP behavior activates when a probe **fails to build upon a newly provided substantive answer**, prompting the user to **revert to earlier and more dismissive language**."

- 成因：使用者给了新信息，问题没跟上去
- 症状：退回更敷衍的说法（"随便""都行""你看着办"）

**两者症状不同**：STALL = 复述（我没给他能回答的点）；LOOP = 变敷衍（他觉得我没在听）。

---

## 3. 判据表（待调研补强）

### 3.1 每一问的自检

| # | 判据 | 怎么机械判 | 状态 |
|---|---|---|---|
| Q1 | 是否引用了使用者原话？ | `anchor` 是他发言的子串 | 待定（冷启动豁免） |
| Q2 | 是否只推进一个维度？ | `slot` 只有一个值 | 已有 |
| Q3 | 选项是否来自他自己说过的词？ | 选项文本 ∩ 他发言 | 待调研 |
| Q4 | 是否重复上 2 轮已用过的策略？ | `tactic` 连续计数 <3 | 待定 |
| Q5 | 答案能否写进工序定义？ | 槽位有 schema | 待定 |

### 3.2 每一轮之后的自检

| # | 判据 | 阈值 |
|---|---|---|
| R1 | 本轮是否产出新槽位？ | 连续 2 轮无新增 → 该收尾 |
| R2 | 回答是否变短/变敷衍？ | 字数连续下降 → LOOP 预警 |
| R3 | 是否偏离已确认主题？ | 待调研 |
| R4 | 总轮数是否超限？ | 待定（LadderTeam 记忆窗口 20 轮） |

---

## 4. 冷启动问题（未解决）

**死锁**：第一问时使用者还没说话，`anchor` 无从取。

用户原话（关键约束）：「**最好不要锁死问题**，但是要问的有水平有意义。」

不能简单加"第一问豁免"——那等于给模型开一个可任意发挥的口子。

候选解法（待调研验证）：
- A. 第一问豁免 anchor，但限死"必须是邀请式开放问句"（有模板）
- B. 第一问不给选项，但给"话题槽位"——只许问"这东西干什么用"
- C. 使用者进来时先填一个"一句话用途"字段，第一问锚定它

---

## 5. 从 NN/g 漏斗法得到的直接修正

来源：https://www.nngroup.com/articles/the-funnel-technique-in-qualitative-user-research/

| 原话 | 对我的修正 |
|---|---|
| "Avoids the researcher **priming** the participant" | 开场抛 A/B 选项 = priming，错 |
| "**With each new question in the guide, the funneling process repeats.**" | 漏斗不是整场一次，是每个话题各一轮 |
| "Most of your session should use **open** questions, with closed questions used deliberately to **pin down detail**" | 比例搞反了 |
| "there's always a chance that the participant will **simply make up an opinion** for the researcher" | 直接问某具体元素，人会为配合而编 |

**最后一条最要命**：我给出 A/B 选项，使用者可能为了配合而随便选一个——那不是他的需求，是配合产物。这和我自己"编造具体值"是同一类错误，只是发生在对方身上。

---

## 6. 待补（调研回收后）

- [ ] 放弃率的量化依据
- [ ] 换模型的具体崩溃差异
- [ ] clarifying question 的度量方法
- [ ] 冷启动三种解法的代价对比
- [ ] 哪些约束必须程序判、哪些必须模型判
