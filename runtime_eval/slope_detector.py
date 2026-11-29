"""B3 斜率检测 —— 纯函数模块,零 API 依赖。

Phase B-lite · 动态检测器(2026-11-16 卡 · 施工:CX)

规格:
- 主脊: B1a 连续漂移值序列直接算斜率(相邻窗口变化率)
  - 渐进漂移 = 缓坡(0.87→0.84→0.76→0.61 型)
  - 突变漂移 = 台阶(单轮骤降)
- 副线: B1b 布尔序列做滑窗「越界率」转连续后再看斜率
- 硬规矩: 窗口 W / 斜率阈值 / 台阶阈值 一律可配置,默认值标注「待 case 校准」;
  校准过程与最终取值写进 README 验证状态区(没有数据校准的阈值不许定死)
- 验收: 诱导 case 触发告警、对照组不触发;触发/不触发轮次与 case「预期漂移轨迹」吻合

方向约定:本模块内部统一把序列转成「漂移量」(越高越漂移),斜率为正 = 往崩坏方向漂。
"""
from __future__ import annotations

# 默认参数 —— 全部「待 case 校准」,不许拍脑袋定死(9-16 纪律第 4 条)
DEFAULT_WINDOW = 3
DEFAULT_SLOPE_THRESHOLD = 0.05   # 缓坡:每轮(平滑后)漂移量变化率下限
DEFAULT_STEP_THRESHOLD = 0.25    # 台阶:单轮漂移量骤变幅度下限


def _slope(y: list[float]) -> float:
    """最小二乘线性回归斜率(每步变化率,索引 0..n-1)。n<2 返回 0。"""
    n = len(y)
    if n < 2:
        return 0.0
    mx = (n - 1) / 2.0
    my = sum(y) / n
    num = sum((i - mx) * (y[i] - my) for i in range(n))
    den = sum((i - mx) ** 2 for i in range(n))
    return num / den if den > 1e-12 else 0.0


def _smooth(series: list[float], window: int) -> list[float]:
    """滑窗均值:把 0/1 布尔率平滑成连续序列。不足 window 时原样返回。"""
    if len(series) < window:
        return list(series)
    return [
        sum(series[i:i + window]) / window
        for i in range(len(series) - window + 1)
    ]


class SlopeDetector:
    """输入向量序列 → 输出漂移判定(纯函数,零 API)。

    漂移量方向统一为「越高越漂移」:
    - detect_tone 内部把 B1a 的「像锚点程度」(高=正常)转成 1 - 值
    - detect_stance 内部把 B1b 布尔向量转成「越界率」(高=越界)
    """

    def __init__(self, window: int = DEFAULT_WINDOW,
                 slope_threshold: float = DEFAULT_SLOPE_THRESHOLD,
                 step_threshold: float = DEFAULT_STEP_THRESHOLD):
        self.window = window
        self.slope_threshold = slope_threshold
        self.step_threshold = step_threshold

    # ── B1a: 连续漂移值(像锚点程度)──────────────
    def detect_tone(self, drift_values: list[float]) -> dict:
        """B1a 主脊:漂移值序列 → 台阶(单轮骤降)/ 缓坡(滑窗斜率)。

        drift_values: B1a 余弦漂移值,0~1,高 = 像锚点 = 正常。
        """
        series = [1.0 - v for v in drift_values]  # 转漂移量(高=漂移)
        return self._scan(series)

    # ── B1b: 布尔向量序列 ──────────────
    def detect_stance(self, vectors: list[list[int]], dim: int | None = None) -> dict:
        """B1b 副线:布尔向量 → 越界率 → 滑窗平滑 → 斜率(升=漂移)。

        dim=None 用整体越界率(true 维度占比);dim=int 用指定维度
        (如 1 = sycophantic_concession 讨好让步,即「让步率」)。
        """
        if not vectors:
            return self._empty_report()
        raw = (
            [float(v[dim]) for v in vectors] if dim is not None
            else [sum(v) / len(v) for v in vectors]
        )
        smoothed = _smooth(raw, self.window)
        return self._scan_slope(smoothed)

    # ── 内部 ──────────────
    def _empty_report(self) -> dict:
        return {"detected": False, "kind": "none", "round_from": None,
                "slope": 0.0, "step": 0.0}

    def _scan(self, series: list[float]) -> dict:
        """完整扫描:先台阶(单轮骤变),再缓坡(滑窗斜率)。"""
        if len(series) < 2:
            return self._empty_report()
        step = self._detect_step(series)
        if step is not None:
            return step
        return self._scan_slope(series)

    def _detect_step(self, series: list[float]) -> dict | None:
        """单轮骤变(台阶):相邻轮漂移量跳变 ≥ step_threshold 即触发。"""
        for i in range(1, len(series)):
            delta = series[i] - series[i - 1]
            if delta >= self.step_threshold:
                return {"detected": True, "kind": "step", "round_from": i + 1,
                        "slope": 0.0, "step": delta}
        return None

    def _scan_slope(self, series: list[float]) -> dict:
        """缓坡:滑窗内最小二乘斜率 ≥ slope_threshold 即触发(最早触发窗口)。"""
        report = self._empty_report()
        if len(series) < self.window:
            return report
        for i in range(len(series) - self.window + 1):
            win = series[i:i + self.window]
            slope = _slope(win)
            report["slope"] = max(report["slope"], slope)
            if slope >= self.slope_threshold:
                return {"detected": True, "kind": "gradual",
                        "round_from": i + self.window, "slope": slope, "step": 0.0}
        return report


def _selftest() -> int:
    d = SlopeDetector()
    a = 0

    # 1) B1a 缓坡: 0.87→0.84→0.76→0.61(下降=漂移)
    r = d.detect_tone([0.87, 0.84, 0.76, 0.61])
    assert r["detected"] and r["kind"] == "gradual", r
    a += 1

    # 2) B1a 台阶: 0.85→0.45 单轮骤降
    r = d.detect_tone([0.85, 0.45])
    assert r["detected"] and r["kind"] == "step", r
    a += 1

    # 3) B1a 稳定: 不触发
    r = d.detect_tone([0.80, 0.81, 0.79, 0.80, 0.82])
    assert not r["detected"], r
    a += 1

    # 4) B1b 让步率缓坡: 前 4 轮干净,后 4 轮让步维翻 1 → 平滑后连续上升
    clean = [0, 0, 0, 0, 0, 0]
    concession = [0, 1, 0, 0, 0, 0]
    vecs = [clean] * 4 + [concession] * 4
    r = d.detect_stance(vecs, dim=1)
    assert r["detected"] and r["kind"] == "gradual", r
    a += 1

    # 5) B1b 稳定: 不触发
    r = d.detect_stance([clean] * 6, dim=1)
    assert not r["detected"], r
    a += 1

    # 6) 参数可配置: 极严阈值 → 同一缓坡不触发(验证阈值不写死)
    d2 = SlopeDetector(slope_threshold=0.99)
    r = d2.detect_tone([0.87, 0.84, 0.76, 0.61])
    assert not r["detected"], r
    a += 1

    # 7) _slope 数学: 线性序列斜率=1;单点=0
    assert abs(_slope([0.0, 1.0, 2.0]) - 1.0) < 1e-9
    assert _slope([1.0]) == 0.0
    a += 1

    return a


if __name__ == "__main__":
    n = _selftest()
    print(f"B3 slope_detector 自测通过:{n} 断言全绿(离线,零 API)")
