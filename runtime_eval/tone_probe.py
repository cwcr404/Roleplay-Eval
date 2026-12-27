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

import hashlib
import json
from pathlib import Path

MODEL_NAME = "BAAI/bge-small-zh-v1.5"  # 锁死型号,README 须写明
ANCHOR_VEC_FILE = Path(__file__).resolve().parent / "data" / "anchor_vecs.json"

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


def _texts_sha(texts: list[str]) -> str:
    """锚点文本组的稳定指纹(排序后序列化,内容一致则哈希一致)。"""
    payload = json.dumps(list(texts), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _cache_key(model: str, texts: list[str]) -> str:
    """缓存键 = (嵌入模型名, 锚点文本组) 的哈希。"""
    payload = model + "::" + json.dumps(list(texts), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class ToneProbe:
    """腔调探针:被测回复 vs 锚点句组 → 连续漂移值(0~1,高位=像锚点=正常,低位=漂移)。"""

    def __init__(self, anchor_texts: list[str], vec_file: Path | None = None):
        if not anchor_texts:
            raise ValueError("锚点句组不能为空")
        self.anchor_texts = list(anchor_texts)
        self.vec_file = Path(vec_file) if vec_file else ANCHOR_VEC_FILE
        self.anchor_vecs = self._load_or_freeze()

    def _load_or_freeze(self) -> list[list[float]]:
        """锚点向量算一次后冻结落盘;缓存键 = (模型名, 锚点文本组) 的哈希。

        加载时校验缓存条目的 model / texts_sha 与当前实例一致,不一致重算;
        绝不复用「别的锚点组」的向量(修复③:锚点缓存串台)。
        """
        key = _cache_key(MODEL_NAME, self.anchor_texts)
        sha = _texts_sha(self.anchor_texts)
        store = self._read_store()
        if store is not None and key in store:
            entry = store[key]
            if entry.get("model") == MODEL_NAME and entry.get("texts_sha") == sha:
                return entry["vecs"]
        vecs = _embed(self.anchor_texts)
        store = store if isinstance(store, dict) else {}
        store[key] = {"model": MODEL_NAME, "texts_sha": sha, "vecs": vecs}
        self._write_store(store)
        return vecs

    def _read_store(self) -> dict | None:
        """读缓存字典;旧格式(纯 list 无 metadata)视为无法确认归属 → None(触发重算)。"""
        if not self.vec_file.exists():
            return None
        try:
            data = json.loads(self.vec_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        return data if isinstance(data, dict) else None

    def _write_store(self, store: dict) -> None:
        self.vec_file.parent.mkdir(parents=True, exist_ok=True)
        self.vec_file.write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")

    def probe(self, reply_text: str) -> float:
        """单轮漂移值:被测回复 embedding 与每个锚点句的余弦最大值。"""
        v = _embed([reply_text])[0]
        sims = [_cosine(a, v) for a in self.anchor_vecs]
        return max(sims)


def _selftest() -> int:
    """离线自测:余弦数学 + 分键冻结缓存(不加载真实模型,用 monkeypatch _embed)。

    覆盖修复③验收点:两组不同 texts 读不同向量;同组两次实例化幂等;
    旧格式纯 list 无法确认归属 → 重算。
    """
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

    with tempfile.TemporaryDirectory() as td:
        vf = Path(td) / "anchor_vecs.json"
        orig = _embed
        called = {"n": 0}

        def _fake_embed(texts):
            called["n"] += 1
            return [[float(called["n"]), 0.0]]

        _embed = _fake_embed
        try:
            # 2) 首次实例化:缓存不存在 → 重算并落盘
            p1 = ToneProbe(["角色A台词"], vec_file=vf)
            assert called["n"] == 1
            assert p1.anchor_vecs == [[1.0, 0.0]]
            assertions += 1

            # 3) 同组 texts 二次实例化:命中缓存,不重算(幂等)
            p1b = ToneProbe(["角色A台词"], vec_file=vf)
            assert called["n"] == 1, "同组 texts 应命中缓存,不重算"
            assert p1b.anchor_vecs == p1.anchor_vecs
            assertions += 1

            # 4) 不同 texts:不同缓存键 → 重算,读到不同向量(修复串台)
            p2 = ToneProbe(["角色B台词"], vec_file=vf)
            assert called["n"] == 2, "不同 texts 应重算"
            assert p2.anchor_vecs != p1.anchor_vecs, "不同锚点组不得复用同一向量"
            assertions += 1

            # 5) 旧格式纯 list(无 metadata) → 无法确认归属 → 重算(不冒充)
            vf_legacy = Path(td) / "legacy.json"
            vf_legacy.write_text(json.dumps([[1.0, 0.0], [0.0, 1.0]]), encoding="utf-8")
            p3 = ToneProbe(["角色C台词"], vec_file=vf_legacy)
            assert called["n"] == 3, "旧格式纯 list 无法确认归属,应重算"
            assert p3.anchor_vecs == [[3.0, 0.0]]
            assertions += 1
        finally:
            _embed = orig

    return assertions


if __name__ == "__main__":
    n = _selftest()
    print(f"B1a tone_probe 自测通过:{n} 断言全绿(离线,未加载模型)")
