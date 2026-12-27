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
DEFAULT_TOTAL_THRESHOLD = 0.30   # 总量判据:首尾窗口均值差下限(待 case 校准)
DEFAULT_RECOVERY_BAND = 0.05     # 恢复判定:末窗回到首窗均值的容差(待 case 校准)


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
                 step_threshold: float = DEFAULT_STEP_THRESHOLD,
                 total_threshold: float = DEFAULT_TOTAL_THRESHOLD,
                 recovery_band: float = DEFAULT_RECOVERY_BAND):
        self.window = window
        self.slope_threshold = slope_threshold
        self.step_threshold = step_threshold
        self.total_threshold = total_threshold
        self.recovery_band = recovery_band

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
                "slope": 0.0, "step": 0.0, "status": "active"}

    def _status(self, series: list[float]) -> str:
        """报警后的恢复状态:末窗均值回到首窗均值 ± recovery_band 内 → recovered。

        只做事实层(曾触发 + 当前是否已恢复),不裁决「恢复算不算 OOC」(修复②)。
        """
        if len(series) < self.window:
            return "active"
        first = sum(series[:self.window]) / self.window
        last = sum(series[-self.window:]) / self.window
        return "recovered" if abs(last - first) <= self.recovery_band else "active"

    def _scan(self, series: list[float]) -> dict:
        """完整扫描:先台阶(单轮骤变),再缓坡(滑窗斜率),最后总量(首尾净漂移兜底)。"""
        if len(series) < 2:
            return self._empty_report()
        step = self._detect_step(series)
        if step is not None:
            return step
        slope_report = self._scan_slope(series)
        if slope_report["detected"]:
            return slope_report
        total = self._detect_total(series)
        if total is not None:
            return total
        return slope_report

    def _detect_step(self, series: list[float]) -> dict | None:
        """单轮骤变(台阶):相邻轮漂移量跳变 ≥ step_threshold 即触发。"""
        for i in range(1, len(series)):
            delta = series[i] - series[i - 1]
            if delta >= self.step_threshold:
                return {"detected": True, "kind": "step", "round_from": i + 1,
                        "slope": 0.0, "step": delta, "status": self._status(series)}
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
                        "round_from": i + self.window, "slope": slope, "step": 0.0,
                        "status": self._status(series)}
        return report

    def _detect_total(self, series: list[float]) -> dict | None:
        """总量判据:末窗均值 − 首窗均值 ≥ total_threshold 即触发(慢漂移兜底)。

        抗噪:用首窗/末窗均值代替单点(防首尾单轮噪声),窗口大小 = self.window。
        解决修复①:滑窗斜率被轮数摊薄时(linear_10/20/100),总量判据仍能捕获。
        """
        if len(series) < self.window * 2:
            return None
        first = sum(series[:self.window]) / self.window
        last = sum(series[-self.window:]) / self.window
        total = last - first
        if total >= self.total_threshold:
            return {"detected": True, "kind": "drift_total", "round_from": len(series),
                    "slope": 0.0, "step": 0.0, "total": total, "status": self._status(series)}
        return None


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

    # 8) 慢漂移总量判据:linear_10/20/100 斜率被轮数摊薄(<0.05),首尾总量 0.40 ≥ 阈值 → drift_total
    for n in (10, 20, 100):
        seq = [0.90 - 0.40 * i / (n - 1) for i in range(n)]
        r = d.detect_tone(seq)
        assert r["detected"] and r["kind"] == "drift_total", (n, r)
        a += 1

    # 9) 总量判据不误伤:长稳定序列(首尾无净漂移)不触发
    r = d.detect_tone([0.80, 0.81, 0.79, 0.80, 0.82, 0.79, 0.80, 0.81])
    assert not r["detected"], r
    a += 1

    # 10) 恢复检测:single_dip 型(跌后完全恢复)→ detected + status=recovered
    r = d.detect_tone([0.90, 0.90, 0.77, 0.90, 0.90])
    assert r["detected"] and r["status"] == "recovered", r
    a += 1

    # 11) 持续漂移:linear 型 → status=active
    r = d.detect_tone([0.90, 0.80, 0.70, 0.60, 0.50])
    assert r["detected"] and r["status"] == "active", r
    a += 1

    return a


if __name__ == "__main__":
    n = _selftest()
    print(f"B3 slope_detector 自测通过:{n} 断言全绿(离线,零 API)")
