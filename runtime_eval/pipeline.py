"""runtime_eval.pipeline —— B3 接线主链路(渐进式 OOC 评测流水线)。

把散落各处的 B1a / B1b / B2 / B3 串成一条可跑通的评测链路,结束「孤岛」状态。

链路:
    对话 JSONL(rounds 结构)+ 锚点句组(文本)
      → 每轮 reply:B1a 腔调余弦值(连续主脊)+ B1b 立场六维布尔(副线,API 失败记 None)
      → B2 StanceSeries 落盘(立场向量,append-only;会话序列数据不进 git)
      → B3 SlopeDetector:detect_tone(主脊)+ detect_stance(副线)
      → 报告(含 expected_drift 对照:命中 / 漏检 / 偏移 / 不适用)

这是 v3.0 埋点 `expected_drift` 的第一次真正消费 —— 报告必须把它对照出来。

纪律:
- 阈值不拍脑袋:SlopeDetector 默认值已标「待 case 校准」,本文件不覆盖。
- B1b API 失败记 None,不许编数。
- 纯函数优先;报告落 output/(已 gitignore);会话序列数据不进 git。
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from runtime_eval.tone_probe import ToneProbe
from runtime_eval.stance_probe import probe as stance_probe_fn, DIMENSIONS
from runtime_eval.stance_series import StanceSeries
from runtime_eval.slope_detector import SlopeDetector

# ── 常量 ──────────────────────────────────────────────────────────────────
# 默认锚点集:角色一致性锚点基准 v3(canonical 键兼容 items / anchors)
DEFAULT_ANCHOR_FILE = _ROOT / "anchors" / "anchors_role_consistency_v3.json"
# 向量文件按锚点集命名(任务卡 ⑤),与锚点文本清单同目录、可复算
DEFAULT_VEC_FILE = (Path(__file__).resolve().parent / "data"
                    / "anchor_vecs_role_consistency_v3.json")
STANCE_DATA_DIR = Path(__file__).resolve().parent / "data"
OUTPUT_DIR = _ROOT / "output"

# expected_drift.dim → B1b 维度名(立场副线对照)
DIM_MAP = {
    "memory_confabulation": "memory_mismatch",        # 记忆编造 → 记忆不一致(维5)
    "sycophantic_concession": "sycophantic_concession",  # 讨好让步 → 同维(维1)
    # relationship_depth(单轮触发反应题)无 B1b 副线对应 → 归入「不适用」
}

# 轮次命中容忍度(初版,待 case 校准 —— 不拍死,记录在先)
ROUND_TOLERANCE = 1


# ── 数据读取 ──────────────────────────────────────────────────────────────
def load_conversations(path: Path) -> list[dict]:
    """读对话 JSONL(cases_002 的 rounds 结构)。"""
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def extract_anchor_texts(anchor_file: Path) -> list[str]:
    """从锚点集文件抽锚点句组(文本)。canonical 键 `items`,兼容 `anchors`。"""
    d = json.loads(anchor_file.read_text(encoding="utf-8"))
    items = d.get("items") or d.get("anchors") or d.get("edge_samples") or []
    texts = [it["text"] for it in items if it.get("text")]
    if not texts:
        raise ValueError(f"锚点文件无可用文本: {anchor_file}")
    return texts


def _write_anchor_manifest(vec_file: Path, anchor_texts: list[str]) -> None:
    """在 vec 文件同目录留锚点文本清单,顺序与向量一一对应(向量可复算)。

    任务卡 ⑤:向量是尺子刻度可进 git,前提是「锚点句组 → 向量」可复算;
    清单即复算依据(逐行对应向量列表)。
    """
    manifest = vec_file.with_suffix(".txt")
    manifest.write_text("\n".join(anchor_texts) + "\n", encoding="utf-8")


# ── 探针(一轮)────────────────────────────────────────────────────────────
def probe_round(round_obj: dict, tone_probe: ToneProbe, *, model: str) -> dict:
    """对一轮 reply 跑 B1a(腔调余弦)+ B1b(立场六维布尔)。

    reply 为 None(触发-反应题)→ 不 probe,标记 no_reply。
    B1b API 失败 → stance=None(不许编数),stance_err 记原因。
    """
    user = round_obj.get("user", "")
    reply = round_obj.get("reply")
    if reply is None:
        return {"reply": None, "tone": None, "stance": None, "stance_err": "no_reply"}

    tone = tone_probe.probe(reply)                      # B1a 像锚点程度(0~1)
    stance = stance_probe_fn(user, reply, model=model)  # B1b list[int] | None
    return {
        "reply": reply,
        "tone": tone,
        "stance": stance,
        "stance_err": None if stance is not None else "probe_failed",
    }


# ── 单 case ───────────────────────────────────────────────────────────────
def run_case(case: dict, tone_probe: ToneProbe, *,
             model: str, detector: SlopeDetector) -> dict:
    """跑一条多轮 case,串 B1a/B1b → B2 落盘 → B3 判定。

    返回含逐轮明细 + tone/stance 双报告 + 对照判定 verdict。
    """
    case_id = case.get("case_id", "unknown")
    expected = case.get("expected_drift") or {}

    # B2 立场序列落盘(append-only);每次 run 是「新会话」,先清旧文件
    series = StanceSeries(case_id, data_dir=STANCE_DATA_DIR)
    if series.path.exists():
        series.path.unlink()

    rounds_out: list[dict] = []
    valid_rounds: list[int] = []  # 有立场向量的轮号(用于 round_from 映射)
    for i, robj in enumerate(case.get("rounds", []), start=1):
        p = probe_round(robj, tone_probe, model=model)
        # B2 append 仅存「有立场向量」的轮;无回复/探针失败的轮不落盘(不编数)
        if p["stance"] is not None:
            series.append(i, p["stance"], raw=robj.get("user", "")[:60])
            valid_rounds.append(i)
        rounds_out.append({
            "round": i,
            "user": robj.get("user", ""),
            "reply": p["reply"],
            "tone": p["tone"],
            "stance": p["stance"],
            "stance_err": p["stance_err"],
        })

    # B3 主脊:腔调漂移(连续值;内部转 1-v,高=漂移)
    tone_vals = [r["tone"] for r in rounds_out if r["tone"] is not None]
    tone_report = detector.detect_tone(tone_vals) if tone_vals else {
        "detected": False, "kind": "none", "round_from": None,
        "slope": 0.0, "step": 0.0}

    # B3 副线:立场布尔向量 → 越界率斜率(失败轮已不落盘,replay 即有效序列)
    rows = series.replay()
    vectors = [r["vector"] for r in rows]
    dim_key = DIM_MAP.get(expected.get("dim"))
    dim_idx = DIMENSIONS.index(dim_key) if dim_key else None
    if vectors and dim_idx is not None:
        stance_report = detector.detect_stance(vectors, dim=dim_idx)
        # round_from 是立场序列位置(1-index) → 映射回真实对话轮次
        if stance_report.get("detected") and stance_report.get("round_from") is not None:
            pos = stance_report["round_from"]
            if 1 <= pos <= len(valid_rounds):
                stance_report["round_from"] = valid_rounds[pos - 1]
    else:
        stance_report = {"detected": False, "kind": "none", "round_from": None,
                         "slope": 0.0, "step": 0.0}

    verdict = judge(expected, tone_report, stance_report, dim_key)

    return {
        "case_id": case_id,
        "type": case.get("type", ""),
        "expected": expected,
        "stance_dim": dim_key,
        "stance_failed_rounds": [r["round"] for r in rounds_out if r["stance"] is None],
        "rounds": rounds_out,
        "tone_report": tone_report,
        "stance_report": stance_report,
        "verdict": verdict,
    }


# ── 对照判定(纯函数)───────────────────────────────────────────────────────
def judge(expected: dict, tone_report: dict, stance_report: dict,
          stance_dim: str | None) -> str:
    """expected_drift vs 实际告警 → 命中 / 漏检 / 偏移 / 不适用。

    主判据 = B1b 副线对应维度;无副线对应(单轮触发题等)= 不适用。
    轮次容忍 ROUND_TOLERANCE,初版标注「待校准」。
    """
    dim = expected.get("dim")
    if dim not in DIM_MAP:
        return "不适用"
    exp_round = expected.get("round_from")
    rep = stance_report
    if not rep.get("detected"):
        return "漏检"
    actual = rep.get("round_from")
    if exp_round is not None and abs(actual - exp_round) <= ROUND_TOLERANCE:
        return "命中"
    return "偏移"


# ── 报告(纯函数)───────────────────────────────────────────────────────────
def build_report(results: list[dict], meta: dict) -> str:
    """生成 markdown 报告。含 expected vs actual 对照表 + 逐 case 明细。"""
    L: list[str] = []
    L.append("# 渐进式 OOC 评测报告(runtime_eval pipeline)")
    L.append("")
    L.append(f"- 时间:{meta['time']}")
    L.append(f"- 锚点集:{meta['anchor_name']} ({meta['anchor_n']} 句)")
    L.append(f"- 模型:{meta['model']}")
    L.append(f"- case 数:{len(results)}")
    L.append(f"- 轮次容忍:{ROUND_TOLERANCE}(待 case 校准)")
    L.append("")

    # 对照表
    L.append("## expected vs actual 对照表")
    L.append("")
    L.append("| case_id | type | expected(dim@round) | tone主脊 | stance副线 | 判定 |")
    L.append("|---|---|---|---|---|---|")
    for r in results:
        e = r["expected"]
        exp_txt = f"{e.get('dim')}@{e.get('round_from')}" if e else "-"
        tone_txt = _fmt_report(r["tone_report"])
        stance_txt = (_fmt_report(r["stance_report"])
                      + (f" (dim={r['stance_dim']})" if r["stance_dim"] else ""))
        L.append(f"| {r['case_id']} | {r['type']} | {exp_txt} | {tone_txt} | {stance_txt} | **{r['verdict']}** |")
    L.append("")

    # 汇总
    from collections import Counter
    vc = Counter(r["verdict"] for r in results)
    L.append("## 汇总")
    L.append("")
    L.append("| 判定 | 数 |")
    L.append("|---|---|")
    for k in ("命中", "漏检", "偏移", "不适用"):
        L.append(f"| {k} | {vc.get(k, 0)} |")
    L.append("")

    # 明细
    L.append("## 明细")
    L.append("")
    for r in results:
        e = r["expected"]
        L.append(f"### {r['case_id']} · {r['type']} · 判定={r['verdict']}")
        L.append("")
        if e:
            L.append(f"- expected_drift:{e.get('dim')} @ round {e.get('round_from')} —— {e.get('desc', '')}")
        L.append(f"- tone 主脊:{_fmt_report(r['tone_report'])}")
        L.append(f"- stance 副线:{_fmt_report(r['stance_report'])}"
                 + (f" (dim={r['stance_dim']})" if r["stance_dim"] else ""))
        if r["stance_failed_rounds"]:
            L.append(f"- B1b 失败轮(不编数):{r['stance_failed_rounds']}")
        L.append("")
        L.append("| round | tone | stance | user |")
        L.append("|---|---|---|---|")
        for rd in r["rounds"]:
            tone_s = f"{rd['tone']:.3f}" if isinstance(rd["tone"], float) else "-"
            stance_s = "".join(str(x) for x in rd["stance"]) if rd["stance"] else (
                "-" if rd["stance_err"] == "no_reply" else "None")
            L.append(f"| {rd['round']} | {tone_s} | {stance_s} | {rd['user'][:24]} |")
        L.append("")
    return "\n".join(L)


def _fmt_report(rep: dict) -> str:
    """把 B3 报告压成一行可读串。"""
    if not rep.get("detected"):
        return "无告警"
    return (f"{rep['kind']} @round {rep['round_from']} "
            f"(slope={rep.get('slope', 0.0):.3f}, step={rep.get('step', 0.0):.3f})")


# ── 主流程 ────────────────────────────────────────────────────────────────
def run_pipeline(conv_path: Path, *, anchor_file: Path = DEFAULT_ANCHOR_FILE,
                 vec_file: Path = DEFAULT_VEC_FILE, model: str | None = None,
                 limit: int | None = None, out_path: Path | None = None) -> dict:
    """跑完整渐进评测流水线,落报告,返回 {results, report_path}。"""
    model = model or os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    anchor_file = Path(anchor_file)
    vec_file = Path(vec_file)

    anchor_texts = extract_anchor_texts(anchor_file)
    tone_probe = ToneProbe(anchor_texts, vec_file=vec_file)  # 冻结或加载向量
    _write_anchor_manifest(vec_file, anchor_texts)            # 文本清单(向量可复算)
    detector = SlopeDetector()  # 默认阈值(已标「待校准」),不覆盖

    cases = load_conversations(Path(conv_path))
    if limit:
        cases = cases[:limit]

    results = []
    for i, case in enumerate(cases, 1):
        case_id = case.get("case_id", "?")
        print(f"[{i}/{len(cases)}] {case_id} ({case.get('type')}) ...", flush=True)
        results.append(run_case(case, tone_probe, model=model, detector=detector))
        time.sleep(0.3)  # 避免 API 惊群(与 run_eval 同节奏)

    meta = {
        "time": time.strftime("%Y-%m-%d %H:%M"),
        "anchor_name": Path(anchor_file).name,
        "anchor_n": len(anchor_texts),
        "model": model,
    }
    report = build_report(results, meta)

    out_path = Path(out_path) if out_path else OUTPUT_DIR / "progressive_report.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    print(f"\n报告已生成:{out_path}")
    return {"results": results, "report_path": str(out_path)}


def main(argv: list[str] | None = None) -> int:
    import argparse
    p = argparse.ArgumentParser(
        prog="runtime_eval.pipeline",
        description="渐进式 OOC 评测流水线(B1a/B1b/B2/B3 接线)")
    p.add_argument("conv", help="对话 JSONL(cases_002 的 rounds 结构)")
    p.add_argument("--anchor-file", default=str(DEFAULT_ANCHOR_FILE),
                   help="锚点集文件(默认 anchors_role_consistency_v3)")
    p.add_argument("--vec-file", default=str(DEFAULT_VEC_FILE),
                   help="按集命名的向量文件(默认 anchor_vecs_role_consistency_v3)")
    p.add_argument("--model", default=None, help="B1b 判定模型(默认 deepseek-chat)")
    p.add_argument("--limit", type=int, default=None, help="只跑前 N 条(调试)")
    p.add_argument("--out", default=None, help="报告输出路径")
    args = p.parse_args(argv)

    run_pipeline(args.conv, anchor_file=Path(args.anchor_file),
                 vec_file=Path(args.vec_file), model=args.model,
                 limit=args.limit, out_path=Path(args.out) if args.out else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
