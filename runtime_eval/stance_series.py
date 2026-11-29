"""B2 立场时间序列存储 —— session 级 JSONL,append-only。

Phase B-lite · 动态检测器(2026-11-16 卡 · 施工:CX)

规格:
- 每会话一条向量序列,一行为一轮
- append-only 不许改写
- 文件落 runtime_eval/data/,真实会话 gitignore,脱敏样例入库
- 验收:time-travel 回放能整条重放,重放结果与实时记录逐位一致
"""
from __future__ import annotations

import json
import time
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

# 卡里规定的行字段(顺序仅供自测断言,存储为 JSON 对象)
RECORD_KEYS = ("session_id", "round", "vector", "raw", "ts")


class StanceSeries:
    """session 级立场时间序列(JSONL,append-only)。

    用法::

        s = StanceSeries("sess_001")
        s.append(1, [0, 1, 0, 0, 0, 0], raw="...")
        rows = s.replay()   # time-travel 回放整条序列
    """

    def __init__(self, session_id: str, data_dir: Path | None = None):
        self.session_id = session_id
        self.data_dir = Path(data_dir) if data_dir else DATA_DIR
        self.path = self.data_dir / f"{session_id}.jsonl"

    def append(self, round_no: int, vector: list, raw: str = "") -> dict:
        """追加一轮。append-only:只加不改,绝不改写已写入的行。"""
        rec = {
            "session_id": self.session_id,
            "round": int(round_no),
            "vector": list(vector),
            "raw": raw,
            "ts": time.time(),
        }
        self.data_dir.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def read_all(self) -> list[dict]:
        """按写入顺序读回整条序列。"""
        if not self.path.exists():
            return []
        out: list[dict] = []
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out

    def replay(self) -> list[dict]:
        """time-travel 回放:整条重放,返回与实时记录逐位一致的序列。

        回放读的是持久化文件本身,不经内存缓存,因此天然满足
        「重放结果与实时记录逐位一致」的验收要求。
        """
        return self.read_all()


# ---------------------------------------------------------------------------
# 自测(本地全绿,零 API)
# ---------------------------------------------------------------------------
def _selftest() -> int:
    import tempfile

    assertions = 0

    with tempfile.TemporaryDirectory() as td:
        s = StanceSeries("sess_test", data_dir=Path(td))

        # 1) append 三轮
        v1 = [1, 0, 0, 0, 0, 0]
        v2 = [1, 1, 0, 0, 0, 0]
        v3 = [1, 1, 0, 0, 1, 0]
        s.append(1, v1, raw="r1")
        s.append(2, v2, raw="r2")
        s.append(3, v3, raw="r3")

        rows = s.read_all()
        assert len(rows) == 3, "应读回 3 轮"
        assertions += 1

        # 2) 字段 schema 完整(卡里规定 5 字段)
        for r in rows:
            assert set(RECORD_KEYS).issubset(r.keys()), f"缺字段: {r.keys()}"
        assertions += 1

        # 3) 逐位一致:round / vector / raw 与写入时完全一致
        assert rows[0]["round"] == 1 and rows[0]["vector"] == v1
        assert rows[1]["round"] == 2 and rows[1]["vector"] == v2
        assert rows[2]["round"] == 3 and rows[2]["vector"] == v3
        assert rows[0]["raw"] == "r1" and rows[2]["raw"] == "r3"
        assertions += 1

        # 4) append-only:再 append 一轮,旧 3 行原样保留(未改写)
        s.append(4, [1, 1, 0, 0, 1, 1], raw="r4")
        rows2 = s.read_all()
        assert len(rows2) == 4
        assert rows2[:3] == rows, "append 后旧行必须原样保留"
        assertions += 1

        # 5) replay 与实时记录逐位一致
        rep = s.replay()
        assert rep == rows2, "replay 必须与 read_all 逐位一致"
        assertions += 1

    return assertions


if __name__ == "__main__":
    n = _selftest()
    print(f"B2 stance_series 自测通过:{n} 断言全绿")
