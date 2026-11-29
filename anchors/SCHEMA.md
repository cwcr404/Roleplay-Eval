# anchors/ SCHEMA 规范（2026-11-28 统一）

## canonical 键 = `items`

消费方（探针 / Judge / 检索器）只认顶层键 **`items`**。其余键为历史键，语义映射如下，**不删文件、只挂 deprecated 标记**。

## 键映射

| 键 | 语义 | 状态 |
|---|---|---|
| `items` | canonical 档案条目 | active |
| `anchors` | ≡ items（role_consistency v1/v2/v3、scene_v1 的历史键名） | deprecated → 映射 items |
| `edge_samples` | ≡ items 子集（validity_pack 的边缘样本） | deprecated → 映射 items |

## 消费方约定

- 读锚点 / 金标 / 负样本：一律读 `items`；兼容层可映射 `anchors`、`edge_samples`。
- deprecated 键的文件保留原样，仅在本表登记映射，不迁移、不删除。

## 卡版本（2026-11-28 起，元数据三件套 → 四件套）

- 元数据四件套：**模型版本 / temperature / 时间戳 / 卡版本**
- `gold_official_v1.json` 挂 `card_version = card_v1`（旧卡「温柔大姐姐」时代金标，封存）
- 新卡「成熟傲娇」另采 `gold_v2` 挂 `card_v2`，**两池不混**
- 两池对比 = 「卡改动多大」的量化读数（白捡的验证）
- README 里的 0.1876 / 2σ 是旧卡旧池的数，引用时必须标卡版本

## 账目纪律（2026-11-28）
- 0.1876 是含 11 条硬负例的旧池(card_v1)数；「手下留情」改判迁出后，v2 负例池少一条，
  重跑出的数不许跟 0.1876 直接对比（池子变了 = 两把不同的尺子）。
- README 引用数字旁挂卡版本戳。
