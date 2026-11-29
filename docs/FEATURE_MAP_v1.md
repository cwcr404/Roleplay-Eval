# 芽衣功能表 v1

> 骨架表 · 2026-10-10 · CX
> 三大块 × 三档。**最后一列 = 代码库地图**，改代码前先查这里。
> 状态口径：**已完成** = 有代码 + 有自测 + 跑得起来；**半成品** = 有代码但缺一块（缺接线/缺数据/未入库）；**未启动** = 只有工单或只有想法。

图例：✅ 已完成 ｜ 🟡 半成品 ｜ ⬜ 未启动

---

## ① 产品 demo（已跑起来的本体）

| 功能名 | 归属块 | 状态 | 依赖项 | 对应文件路径 |
|---|---|---|---|---|
| 会话引擎（单引擎双前端） | 产品 demo | ✅ | 无 | `session/engine.py` |
| 人格常量卡（system 焊死） | 产品 demo | ✅ | 无 | `data/character_card_v2.md`、`prompts/agent2_character.md` |
| CLI 会话前端 | 产品 demo | ✅ | 引擎 | `chat_session.py`（`chat` 子命令） |
| Web 会话前端（单页） | 产品 demo | ✅ | 引擎、静态路由 | `session/web.py` |
| L1 事件账本（书记员抽取） | 产品 demo | ✅ | 无 | `kb/memory/clerk.py`、`kb/memory/ledger.py`、`prompts/extractor_event.md` |
| L2 画像蒸馏（三触发+防抖+双降级） | 产品 demo | ✅ | L1 | `kb/memory/distill.py`、`prompts/distill_l2.md` |
| 关系衰减（半衰期+段位，time-travel 幂等） | 产品 demo | ✅ | L1 | `kb/relation/affinity.py`、`kb/relation/params.py` |
| L3 记忆层（入库/检索/闸门/配额） | 产品 demo | ✅ | 无 | `kb/memory/l3_store.py`、`kb/memory/l3_vocab.py` |
| 角色词典（识别层，零 LLM） | 产品 demo | ✅ | 无 | `kb/memory/roles.py` |
| 芽衣世界模型（认知层，深档8/浅档16/场景8） | 产品 demo | ✅ | 角色词典 | `kb/world/mei_world.py`、`kb/world/__init__.py` |
| 角色回忆通道（引擎侧 4.5 证据路） | 产品 demo | ✅ | L3、角色词典 | `session/engine.py`（`_recall_view` / `_memory_context` 4.5 段） |
| 回忆可视化 · 底色路（视频+主题色光晕） | 产品 demo | ✅ | web 前端 | `session/web.py`、`assets/bg/mei_wall.mp4` |
| 回忆可视化 · 回忆路（切角色图+15s 回落） | 产品 demo | ✅ | 角色图池 | `session/web.py`、`assets/characters/<slug>/` |
| 静态资源路由（含目录穿越防护） | 产品 demo | ✅ | 无 | `session/web.py`（`_serve_asset`） |
| 情绪通道（独立+数据层全留/top-3 限流） | 产品 demo | ✅ | 无 | `kb/memory/emotion.py`、`kb/memory/bundle.py` |
| 注入块预算顺位（察知>角色证据>记忆>关系） | 产品 demo | ✅ | 上述各层 | `session/engine.py`（`_memory_context`） |
| 三 Agent 编排（路由→角色化→质检） | 产品 demo | ✅ | 无 | `session/engine.py`、`session/routing.py`、`prompts/agent1_intent_router.md`、`prompts/agent3_*.md` |
| Agent3 异步质检 | 产品 demo | ✅ | 编排 | `session/async_quality.py` |
| KB 检索（攻略库预查） | 产品 demo | ✅ | 无 | `kb/retriever.py`、`kb/context.py`、`kb/parsers/v1_guide.py` |
| Token 用量自动记账 | 产品 demo | ✅ | 无 | `utils/api.py`、`dev/usage_check.py`、`docs/ACCOUNTING.md` |
| **L3 自动攒回忆（书记员喂 nominate）** | 产品 demo | 🟡 | L3、书记员 | 工单 `docs/TICKET_L3_AUTO_NOMINATE.md`（未施工） |
| **芽衣语感规约 v1** | 产品 demo | 🟡 | 未入库 | `../staging/yayi_corpus/B_芽衣语感规约_v1.md` |
| **B1 工单 · 场景词表混仓清理** | 产品 demo | 🟡 | 情绪通道已备 | 病灶记录：`dev/NOTES.md` L200-202 |
| **v2_lore 认知缺口（除琪亚娜外角色无详写）** | 产品 demo | 🟡 | 世界模型 | `kb/sources/v2_lore.txt`、`kb/sources/_bh3_mei_late.md` |
| **角色图池（深档8有图 / 浅档16缺图）** | 产品 demo | 🟡 | CX找图 | `assets/characters/`、清单 `assets/characters/配图清单.md` |
| 多用户（账号+记忆隔离） | 产品 demo | ⬜ | 见 ③ | 工单未写 · 现有 `user_id` 键：`kb/memory/service.py` |
| 云平台上线 | 产品 demo | ⬜ | 远期 | — |

---

## ② 评测（尺子）

> **本块此表立意**：把散落的工具捋清 —— **哪些是跑评测的内部件，哪些是能对外展示的效果资产**。
> 中间一列「对外/内部」是本表新增维度。

| 功能名 | 归属块 | 对外/内部 | 状态 | 依赖项 | 对应文件路径 |
|---|---|---|---|---|---|
| 评测闭环（cases→Agent2→Judge→report） | 评测 | **对外**（框架主体） | ✅ | 无 | `run_eval.py` |
| Judge prompt + 锚点 | 评测 | **对外** | ✅ | 无 | `judge/judge_prompt.md`、`judge/anchor_retriever.py` |
| 锚点集 v1/v2/v3 | 评测 | **对外**（效果资产） | ✅ | 无 | `anchors/anchors_role_consistency_v{1,2,3}.json` |
| 金标/负例/场景/时段锚点包 | 评测 | **对外**（效果资产） | ✅ | 无 | `anchors/gold/`、`anchors/negatives/`、`anchors/scene_v1.json`、`anchors/period/`、`anchors/validity/` |
| 12 句血统核对（v1 零/v2 命中4/v3 命中21） | 评测 | 内部（质检） | ✅ | 转写池 | `dev/_tr_check.py`、`anchors/transcribed_v1.json` |
| 全量回归驱动（17 项） | 评测 | 内部（守门） | ✅ | 各 selftest | `dev/regress_all.py` |
| 记忆/引擎自测矩阵（255 断言） | 评测 | 内部（守门） | ✅ | 无 | 见下方「自测矩阵」 |
| 语感规约四特征（语感尺） | 评测 | **对外**（方法论） | 🟡 | 未入库 | `../staging/yayi_corpus/B_芽衣语感规约_v1.md` |
| 锚点候选 50 句起草稿 | 评测 | **对外**（素材草稿） | 🟡 | 语感规约 | `../staging/yayi_corpus/A_锚点候选50句_起草稿.md` |
| 盲测表/打乱稿/答案键 | 评测 | 内部（工具） | 🟡 | 锚点集 | `../staging/yayi_corpus/_blind_blanksheet.md`、`_shuffled.txt`、`_blind_key.md` |
| 三 Agent 形态 A（单 vs 三对比实验） | 评测 | **对外**（实验） | ⬜ | 框架稳定 | `README.md` §三 Agent 跑法（未实现） |
| 评测维度扩展（现仅角色一致性 1 维） | 评测 | **对外** | ⬜ | 远期 | `README.md`（明确排除项） |
| 向量检索 | 评测 | 内部（能力） | ⬜ | 占位契约已留 | `kb/retriever.py` |

### 自测矩阵（255 断言明细 · 实跑数字 2026-10-10）

| 自测件 | 断言 | 路径 |
|---|---|---|
| L3 边界自测 | 61 | `session/l3_selftest.py` |
| 角色词典自测 | 33 | `session/roles_selftest.py` |
| 书记员自测 | 32 | `session/clerk_selftest.py` |
| 世界模型自测 | 25 | `session/world_selftest.py` |
| bundle 自测 | 24 | `session/bundle_selftest.py` |
| 情绪通道自测 | 22 | `session/emotion_selftest.py` |
| 引擎装配自检 | 5 | `session/selfcheck.py` |
| kb / kb.memory 自检 | 2 | `kb/selfcheck.py`、`kb/memory_selfcheck.py` |
| 回忆可视化自检（本轮新增） | 51 | `dev/_viz_check.py`(16)+`_viz_e2e.py`(15)+`_viz_asset_check.py`(20) |
| **合计** | **255** | 回归 17 项全绿（`dev/regress_all.py`） |

> CX记的「**117**」= L3(61) + 书记员(32) + bundle(24) 三件之和（见 `memory/2026-10-07.md` L42 口径）。
> 此处以**实跑**为准：六件主 selftest 现为 **202**，加引擎/kb 自检与可视化 51 → **255**。
> 「117」是当时三件口径的旧数，不是全量。

### 内部件 vs 对外资产 · 一句话判据

- **对外资产**：脱离本机也能讲清楚价值的产物 —— 锚点集、评测框架、语感规约、效果报告、盲测设计。
- **内部件**：只对「维护这套东西的人」有意义的工具 —— 回归驱动、血统核对、探针脚本、`_` 前缀件。
- **判据**：**「这东西能不能单独发到 GitHub 上让人看懂？」** 能 → 对外；不能 → 内部。

---

## ③ 用户向（门面）

| 功能名 | 归属块 | 状态 | 依赖项 | 对应文件路径 |
|---|---|---|---|---|
| **多用户（账号 + 记忆隔离）** | 用户向 | ⬜ | user_id 键已备；**工单未写** | `kb/memory/service.py`（`user_id` 隔离键）、`session/engine.py` |
| **回忆可视化（L3 闪光点呈现）** | 用户向 | ⬜ | L3 有料（等自动攒回忆单） | ⚠️ **≠ 记忆可视化**（那是背景切换，已做 ✅）；本项 = 把 L3 条目当「闪光点」呈现在 UI |
| 云平台上线 | 用户向 | ⬜ | 多用户 + 部署 | 远期 |

---

## 附 A · 本轮「待确认」三问的核查结果

| 问题 | 核查结果 | 证据 |
|---|---|---|
| B1 工单（场景词表混仓清理）收尾没有？ | ❌ **没收尾**。当时是「探测报告 + 移交工单」，**内容一行没改**（CX纪律：不碰词表内容）。病灶仍在。 | `dev/NOTES.md` L200-202 |
| v2_lore 除琪亚娜外角色认知缺口？ | ⚠️ **确认存在**。`v2_lore.txt` 琪亚娜详写，其余角色只有零散提及；世界模型深档 7 人的锚点靠 `_bh3_mei_late.md` + 语音料补齐，**浅档 16 人的认知描述明显偏薄**。 | `kb/sources/v2_lore.txt`(8865B)、`_bh3_mei_late.md`(8640B) |
| 语感规约在 staging 未入库？ | ⚠️ **确认**。规约 v1 在**工作区外层** `staging/yayi_corpus/`，**不在仓库内** —— 开源前必须决定：入库 or 按版权隔离。 | `../staging/yayi_corpus/B_芽衣语感规约_v1.md`(7672B) |

## 附 B · 本表暴露的三个结构性问题（供CX裁）

1. **「记忆可视化」与「回忆可视化」是两件事，名字太像** ——
   前者 = 背景切换（已做 ✅）；后者 = L3 闪光点呈现（未做 ⬜）。
   **建议改名**：前者叫「环境氛围层」，后者叫「回忆闪光层」。（决策留CX）
2. **评测块内/外边界没有代码层标记** —— 现在靠人脑记。`_` 前缀是事实标准但不完整
   （`dev/regress_all.py` 无前缀但纯内部）。**建议**：以后新件命名即分层。
3. **语感规约在仓库外** —— 它是评测/产品的**核心方法资产**，却躺在工作区外层的 staging。
   开源前必须处置（入库或明确排除）。

---
*本表为骨架版，细节待补。生成于 2026-10-10 · CX*
