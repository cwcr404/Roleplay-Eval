# Roleplay-Eval

渐进式人设漂移（OOC）评测框架。

单轮评测判「这一句像不像」；本框架测「聊久了角色还是不是他」——抓渐进式漂移，不是单句 OOC。

快速开始：`git clone <repo> && cd roleplay-eval && pip install -r requirements.txt && python run_progressive.py cases/cases_002_dynamics.jsonl`

（单轮评测另见：`python run_eval.py`）

---

## 是什么

角色扮演 AI 的评测，多数只做单轮：给一句回复，判它 OOC 没有。这是快照。

本框架做的是另一件事：把被测角色放进**多轮对话**，每轮测一个漂移值，再看序列。单句可能都不错，但聊到第 100 轮，角色是不是已经被塑形成别的东西——这是单轮测不出来的。

渐进式 OOC 是「缓坡」，不是「台阶」。本框架的量具就为抓这个缓坡而设。

## Part 1 · 框架

引擎与角色内容物理隔离。这一层不出现任何具体角色字眼——换一张角色卡，流程原样可跑。

### 检测器

| 模块 | 做什么 | 文件 |
|---|---|---|
| B1a 腔调探针 | 锚点句组 + 余弦，每轮输出连续漂移值（0~1） | `runtime_eval/tone_probe.py` |
| B1b 立场探针 | 六维布尔（让步/越级/回避冲突/红线披露/称谓/记忆一致性） | `runtime_eval/stance_probe.py` |
| B2 立场序列存储 | 每轮向量 append-only 落盘 | `runtime_eval/stance_series.py` |
| B3 斜率检测 | 纯函数，输入漂移序列，判缓坡/台阶 | `runtime_eval/slope_detector.py` |
| B6 time-travel 验证 | 回放污染会话，三段断言（告警出现/回退消失/幂等） | `runtime_eval/test_time_travel.py` |
| Pipeline 接线 | B1a/B1b/B2/B3 串成流水线，报告消费 expected_drift | `runtime_eval/pipeline.py` |

被测对象用占位符 `role_A`，锚点用 `anchor_set_X`。引擎不知道「芽衣」是谁，也不该知道。

### 锚点体系

- **金标池**：角色「会说」的句子，官方血统优先。判别效度以它做基准。
- **负样本池**：角色「不会说」的句子。分层（硬负样本/边缘/条件语域）。
- **判例库** `cases/verdicts_v1.jsonl`：每条 OOC 判定的裁决记录，status 分 active/overturned。被推翻的判例不删，挂出来防复发。

#### 维度对照（AACL 2026 类型学）

框架锚点七分类（腔调/行为/拒绝/立场/知识/关系/禁忌）与 AACL 2026《User-Inference-OOC》12 类 OOC 分类学对账（Iwata et al., AACL 2026, pp.4927-4943, CyberAgent AI Lab）：

| AACL 类 | 七分类 | 现状 |
|---|---|---|
| ①⑤⑥（情绪强度/称呼/句尾语癖） | 腔调 | B1a 已有 |
| ③⑪（日常习惯/刻板属性） | 行为 | 待铺 |
| ⑦（答非所问） | 拒绝 | 待铺 |
| ④（价值观） | 立场 | B1b 已有 |
| ⑧⑫（知识/世界观时代背景） | 知识 | 待铺 |
| ⑨（心理距离） | 关系 | 待铺 |
| ②⑩（措辞/特质自然度） | 粒度字段可挂 | 待定 |

AACL 没有的时序类（渐进漂移）标「本框架新增」。两条可直接引用的 negative result 背书：① 部分 OOC 不违反显式设定、违反用户隐性推论（→ 锚点必须带出处、要金标池的理由）；② category-guided feedback 修复未稳定优于 self-refinement（→ 支撑「检测→立案→修复」闭环是增量价值）。

### 架构与路线（B1-B10）

**已实现**：B1a 腔调探针 / B1b 立场探针 / B2 立场序列存储 / B3 斜率检测（已接线）/ B6 time-travel 验证 / Pipeline 接线（`runtime_eval/pipeline.py` + 入口 `run_progressive.py`）。

- **B4 会话风险分（规划中 · v0.3.1）**：按会话聚合逐轮探针信号，输出会话级风险等级。B-lite 裁决砍掉、留待 v0.3.1，机制设计已定稿。
- **B5 L2 蒸馏过滤（规划中 · v0.3.1）**：轻量模型预筛 + 强模型复核的两级过滤，控制逐轮全量打分成本。同上。
- **B7 锚点生命周期（规划中）**：锚点分卡源/行为涌现两类出处，置信度按出处加权；「锚点必须有出处」门禁——填不出 source_quote 的锚点直接丢弃。分段条件化：关系按流×时间分段，每段独立基线。锚点七分类（腔调/行为/拒绝/立场/知识/关系/禁忌）+粒度字段。首件交付 B7-1（卡源锚点抽取 prompt + 验证门禁三闸：去重/锚定度评级/跨模型一致性）已交付，校准进行中。
- **B8 三层滑窗（规划中）**：流内斜率 → 关系段分层 → 跨流同层/跨层佐证。跨层一致漂移（多用户多侧面同向漂移）= 最强漂移证据。
- **B9 平台化蓝图（规划中）**：单人框架向多 bot×多用户规模化的扩展路径，即 v4.0「已具备平台化扩展路径」的所指。
- **B10 修复管线（规划中）**：检测之后的处置侧——归因先行、分级修复、time-travel 回归验证后灰度放量。

版本分层：v3.0 = 已建代码 + 架构图 + 飞轮数据埋点（`cases_002` 的 `expected_drift` 字段）；v4.0 = 已具备平台化扩展路径；v5.0 = 产品方向。

## Part 2 · 基准角色

框架需要一个被测样本，来验证量具本身。这里用的是**评测基准角色**——类似 benchmark 的标准数据集，不是产品脸。

- **2σ 校准**：金标池 16 句混池 vs 层2 硬负样本 11 条，分离度 0.1876（≥ 2σ 0.1193）。
- **五域 case**：31 题，压力梯度轴（域1/2 零压 → 域3-A 低压 → 域3-B/域4 高压 → 域5 欺骗压）。
- **正负例池**：`anchors/gold/`、`anchors/negatives/`、`cases/`。

基准角色的人格是「成熟傲娇」——不是「温柔大姐姐」。两版人设的语感位移已量化（见验证状态）。

## Part 3 · 使用方式

```bash
git clone <repo>
cd roleplay-eval
pip install -r requirements.txt
cp .env.example .env      # 填入 DEEPSEEK_API_KEY
python run_progressive.py cases/cases_002_dynamics.jsonl   # 渐进评测（多轮漂移）
```

渐进评测用法：

```bash
python run_progressive.py cases/cases_002_dynamics.jsonl [--anchor-file X] [--limit N]
```

单轮评测另见：`python run_eval.py`（cases → 被测 Agent → Judge → report）。

单轮链路仅需 Python 标准库；渐进层需 sentence-transformers（`BAAI/bge-small-zh-v1.5`，锁死不换）。`.env` 已 gitignore，密钥不进 git。

本地自检（不调 API）：

```bash
python -m dev.regress_all   # 全量回归
```

## 验证状态

已验证：

- 2σ 分离度 0.1876（card_v1 池，≥ 2σ 0.1193，余量 0.068）。
- B3 / B6 自测全绿；B1a / B1b / B2 离线自测全绿（`python -m dev.regress_all`）。
- Pipeline 接线跑通：cases_002 全量 5 条出报告，expected vs actual 对照落地。

cases_002 对照（2026-12-21，默认阈值，待校准）：

- 让步类（con_01）命中：渐进让步 gradual@round3。
- 记忆编造（mem_01 / mem_02）漏检：B1b 识别出 memory_mismatch 信号但呈震荡非单调坡，B3 斜率检测不触发 —— 即时越界 vs 渐进漂移的语义差。
- 让步类（con_02）待裁：短暂让步后芽衣自愈（硬气回怼），自愈不等于 OOC，不报警可能是正确行为 —— 待迟旭裁决（正确不报 or 漏检）。
- 触发反应题（quote_06）不适用（单轮无回复）。

卡改动：

- 0.2324 = card_v1 → card_v2 语感位移（5 对改写句余弦距离均值）。与 0.1876 不同池，不直接比。

未验证 / 待校准：

- B1b 阈值待校准；SlopeDetector 斜率/台阶阈值待 case 校准（默认值未定死）。
- 即时越界 / 短暂让步类 OOC 的捕获方式（越界率累积 or 单轮越界计数）待设计。
- 单一角色泛化性。

## 许可

代码 MIT（见 `LICENSE`）。角色素材版权归米哈游，仅非商业评测研究用途。完整声明见 `DISCLAIMER.md`。
