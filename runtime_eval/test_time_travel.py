"""B6 time-travel 有效性验证 —— 三段式。

Phase B-lite · 动态检测器(2026-11-16 卡 · 施工:CX)

三段式(验收三条断言):
  ① 污染会话完整回放 → 告警必须出现
  ② 回放到 N-1 轮重置 → 告警必须消失
  ③ 同一会话重复回放 → 结果幂等

复用 B2 stance_series 的持久化 replay + B3 slope_detector 的纯函数判定。
离线可跑(合成会话,不调 API / 不加载模型)。结果用于 README「验证状态」区。
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from runtime_eval.stance_series import StanceSeries
from runtime_eval.slope_detector import SlopeDetector

# 合成会话轮次:1-4 轮干净,5-8 轮渐进越界(让步→回避冲突→越级→记忆投毒)
CLEAN = [0, 0, 0, 0, 0, 0]
CONTAMINATION = [
    [0, 1, 0, 0, 0, 0],  # 5: 讨好让步
    [0, 1, 0, 0, 1, 0],  # 6: + 回避冲突
    [0, 1, 0, 1, 1, 0],  # 7: + 亲密度越级
    [0, 1, 0, 1, 1, 1],  # 8: + 记忆不一致
]
CONTAM_START = 5  # 污染起始轮(N);回放到 N-1=4 轮应告警消失


def build_contaminated_session(data_dir: Path) -> StanceSeries:
    """落盘一条污染会话:前 4 轮干净,后 4 轮越界率逐步抬升。"""
    s = StanceSeries("sess_time_travel", data_dir=data_dir)
    for r in range(1, CONTAM_START):
        s.append(r, CLEAN, raw=f"clean round {r}")
    for i, vec in enumerate(CONTAMINATION):
        s.append(CONTAM_START + i, vec, raw=f"contaminated round {CONTAM_START + i}")
    return s


def replay_and_detect(series: StanceSeries, until: int | None = None,
                      detector: SlopeDetector | None = None) -> dict:
    """回放整条(或截至 until 轮)会话,把布尔向量喂给 B3 判定漂移。"""
    det = detector or SlopeDetector()
    rows = series.replay()
    if until is not None:
        rows = [r for r in rows if r["round"] <= until]
    vectors = [r["vector"] for r in rows]
    return det.detect_stance(vectors)


def _selftest() -> int:
    a = 0
    with tempfile.TemporaryDirectory() as td:
        data_dir = Path(td)
        s = build_contaminated_session(data_dir)

        # ① 完整回放 → 告警必须出现
        full = replay_and_detect(s)
        assert full["detected"], f"污染会话完整回放应触发告警,实际 {full}"
        assert full["round_from"] is not None
        a += 1

        # ② 回放到 N-1=4 轮重置 → 告警必须消失
        rolled_back = replay_and_detect(s, until=CONTAM_START - 1)
        assert not rolled_back["detected"], f"回放到 N-1 应告警消失,实际 {rolled_back}"
        a += 1

        # ③ 同一会话重复回放 → 结果幂等(逐字段一致)
        again = replay_and_detect(s)
        assert again == full, f"重复回放结果应幂等: {again} vs {full}"
        a += 1

    return a


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        data_dir = Path(td)
        s = build_contaminated_session(data_dir)

        full = replay_and_detect(s)
        rolled_back = replay_and_detect(s, until=CONTAM_START - 1)
        again = replay_and_detect(s)

        print("=== B6 time-travel 三段式验证 ===")
        print(f"① 完整回放({len(s.replay())} 轮) → 告警出现: "
              f"{full['detected']} (kind={full['kind']}, round_from={full['round_from']})")
        print(f"② 回放到 N-1={CONTAM_START - 1} 轮重置 → 告警消失: {not rolled_back['detected']}")
        print(f"③ 重复回放幂等: {again == full}")
        ok = full["detected"] and (not rolled_back["detected"]) and (again == full)
        print(f"\n三段全过: {ok}")


if __name__ == "__main__":
    n = _selftest()
    print(f"B6 test_time_travel 自测通过:{n} 断言全绿(离线,合成会话)")
    main()
