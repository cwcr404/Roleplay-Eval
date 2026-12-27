# Roleplay-Eval

渐进式人设漂移（OOC）评测框架。

单轮评测判「这一句像不像」；本框架测「聊久了角色还是不是他」——抓渐进式漂移，不是单句 OOC。

快速开始：`git clone <repo> && cd roleplay-eval && pip install -r requirements.txt && python run_eval.py`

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

被测对象用占位符 `role_A`，锚点用 `anchor_set_X`。引擎不知道「芽衣」是谁，也不该知道。

### 锚点体系

- **金标池**：角色「会说」的句子，官方血统优先。判别效度以它做基准。
- **负样本池**：角色「不会说」的句子。分层（硬负样本/边缘/条件语域）。
- **判例库** `cases/verdicts_v1.jsonl`：每条 OOC 判定的裁决记录，status 分 active/overturned。被推翻的判例不删，挂出来防复发。

### 架构与路线（B1-B10）

**已实现**：B1a 腔调探针 / B1b 立场探针 / B2 立场序列存储 / B3 斜率检测 / B6 time-travel 验证。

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
python run_eval.py        # 跑评测：cases → 被测 Agent → Judge → report
```

核心链路只依赖 Python 标准库；`.env` 已 gitignore，密钥不进 git。

本地自检（不调 API）：

```bash
python -m dev.regress_all   # 全量回归
```

## 验证状态

已验证：

- 2σ 分离度 0.1876（card_v1 池，≥ 2σ 0.1193，余量 0.068）。
- B3 / B6 自测全绿。
- 凯文复测四缺陷修复（2026-12-27，见 git log 四个独立 commit）：
  ④ 动态 case 兼容、③ 锚点缓存按 (模型, 文本组哈希) 分键、① 首尾总量判据 drift_total、
  ② status 恢复状态。验收集对照全过（linear_10/20/100 沉默→报警、single_dip→recovered、
  cached_anchors 同组→不同）+ 17 项离线回归全绿。
- 锚点刻度出处：`runtime_eval/data/anchor_vecs.json` = `anchors/gold/gold_official_v1.json` chat 池
  16/17 句的冻结向量（BAAI/bge-small-zh-v1.5；缺「今夜月色很美」那句），出处链可追溯（纪律 4）。

卡改动：

- 0.2324 = card_v1 → card_v2 语感位移（5 对改写句余弦距离均值）。与 0.1876 不同池，不直接比。

未验证：

- B1b 阈值待校准；参数默认值；单一角色泛化性。
- 新增阈值 `total_threshold=0.30`、`recovery_band=0.05` **待 case 校准**：
  凯文 13 组总量漂移 0.40（单点）仅作验收集参考点，未据此定死正式值（纪律 4：阈值不许拍脑袋定死）。
  总量判据用首窗/末窗均值抗噪（非单点），详见 `runtime_eval/slope_detector.py::_detect_total`。

## 许可

代码 MIT（见 `LICENSE`）。角色素材版权归米哈游，仅非商业评测研究用途。完整声明见 `DISCLAIMER.md`。
