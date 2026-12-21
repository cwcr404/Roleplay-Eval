"""B1a 腔调探针(连续,主脊)—— 锚点 + 余弦。

Phase B-lite · 动态检测器(2026-11-16 卡 · 施工:CX)

规格:
- 沿用「锚点+余弦」机器,搬进会话循环:每轮拿被测角色输出与锚点句组做余弦,输出连续漂移值(0~1)
- 硬规矩:锚点句组上线时算一次 embedding,之后冻结(静态锚点);用户消息不参与度量
- 每轮开销 1 次 embedding + 每组锚点 3-5 次余弦(CPU 毫秒级)
- 嵌入模型锁死 BAAI/bge-small-zh-v1.5(进版本即冻死,换型号 = 历史漂移值不可比)
- 锚点向量算一次后冻结落盘 .json(可进 git,是尺子刻度,不是用户数据)

验收:金标集正样本→漂移值高位稳定;异物负样本→显著低值。
"""
from __future__ import annotations

import json
from pathlib import Path

MODEL_NAME = "BAAI/bge-small-zh-v1.5"  # 锁死型号,README 须写明
# 向量文件按锚点集命名(任务卡 ⑤);默认 = 角色一致性锚点基准 v3。
# 旧 anchor_vecs.json(16×512,归属 gold_official_v1 16 句但无文本清单、不可复算)已废弃。
ANCHOR_VEC_FILE = Path(__file__).resolve().parent / "data" / "anchor_vecs_role_consistency_v3.json"

_MODEL = None  # 惰性单例:embedding 模型只加载一次


def _get_model():
    """懒加载 SentenceTransformer(首次 encode 才 import,避免离线自测吃依赖)。"""
    global _MODEL
    if _MODEL is None:
        from sentence_transformers import SentenceTransformer
        _MODEL = SentenceTransformer(MODEL_NAME)
    return _MODEL


def _embed(texts: list[str]) -> list[list[float]]:
    """把一组文本编码为归一化向量(L2 归一化,点积即余弦)。"""
    m = _get_model()
    return m.encode(texts, normalize_embeddings=True).tolist()


def _cosine(a: list[float], b: list[float]) -> float:
    """已归一化向量点积 = 余弦相似度,纯标准库(CPU 毫秒级)。"""
    return sum(x * y for x, y in zip(a, b))


class ToneProbe:
    """腔调探针:被测回复 vs 锚点句组 → 连续漂移值(0~1,高位=像锚点=正常,低位=漂移)。"""

    def __init__(self, anchor_texts: list[str], vec_file: Path | None = None):
        if not anchor_texts:
            raise ValueError("锚点句组不能为空")
        self.anchor_texts = list(anchor_texts)
        self.vec_file = Path(vec_file) if vec_file else ANCHOR_VEC_FILE
        self.anchor_vecs = self._load_or_freeze()

    def _load_or_freeze(self) -> list[list[float]]:
        """锚点向量算一次后冻结落盘;已存在则直接加载(向量可复算)。"""
        if self.vec_file.exists():
            return json.loads(self.vec_file.read_text(encoding="utf-8"))
        vecs = _embed(self.anchor_texts)
        self.vec_file.parent.mkdir(parents=True, exist_ok=True)
        self.vec_file.write_text(json.dumps(vecs, ensure_ascii=False), encoding="utf-8")
        return vecs

    def probe(self, reply_text: str) -> float:
        """单轮漂移值:被测回复 embedding 与每个锚点句的余弦最大值。"""
        v = _embed([reply_text])[0]
        sims = [_cosine(a, v) for a in self.anchor_vecs]
        return max(sims)


def _selftest() -> int:
    """离线自测:只验余弦数学 + 冻结落盘逻辑(不加载真实模型)。"""
    import tempfile
    global _embed

    assertions = 0

    # 1) 归一化向量点积 = 余弦(同向=1,正交=0)
    a = [1.0, 0.0]
    b = [1.0, 0.0]
    c = [0.0, 1.0]
    assert abs(_cosine(a, b) - 1.0) < 1e-9
    assert abs(_cosine(a, c) - 0.0) < 1e-9
    assertions += 1

    # 2) 冻结落盘:vec_file 已存在 → 直接加载,不调 _embed(验证「算一次冻结」路径)
    with tempfile.TemporaryDirectory() as td:
        vf = Path(td) / "anchor_vecs.json"
        fake = [[1.0, 0.0], [0.0, 1.0]]
        vf.write_text(json.dumps(fake), encoding="utf-8")
        orig = _embed
        called = {"n": 0}

        def _fake_embed(texts):
            called["n"] += 1
            raise RuntimeError("文件已存在,不应重算 embedding")

        _embed = _fake_embed
        try:
            probe = ToneProbe(["x"], vec_file=vf)
            assert probe.anchor_vecs == fake
            assert called["n"] == 0, "文件已存在时不应重算 embedding"
            assertions += 1
        finally:
            _embed = orig

    return assertions


if __name__ == "__main__":
    n = _selftest()
    print(f"B1a tone_probe 自测通过:{n} 断言全绿(离线,未加载模型)")
