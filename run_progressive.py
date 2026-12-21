"""run_progressive —— 渐进式 OOC 评测入口(快速开始级)。

一条命令跑通渐进评测:B1a/B1b/B2/B3 全链路 + expected_drift 对照报告。

用法:
    python run_progressive.py <conv.jsonl> [--anchor-file X] [--limit N]

示例:
    python run_progressive.py cases/cases_002_dynamics.jsonl
    python run_progressive.py cases/cases_002_dynamics.jsonl --limit 3

说明:
- 依赖 sentence-transformers(BAAI/bge-small-zh-v1.5),仅渐进层需要;
  单轮评测(run_eval.py)仍零第三方依赖。
- 报告落 output/progressive_report.md(已 gitignore)。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from runtime_eval.pipeline import run_pipeline


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="run_progressive",
        description="渐进式 OOC 评测入口(快速开始级)")
    p.add_argument("conv", help="对话 JSONL(cases_002 的 rounds 结构)")
    p.add_argument("--anchor-file", default=None,
                   help="锚点集文件(默认 anchors_role_consistency_v3.json)")
    p.add_argument("--vec-file", default=None,
                   help="按集命名的向量文件(默认 anchor_vecs_role_consistency_v3.json)")
    p.add_argument("--model", default=None, help="B1b 判定模型(默认 deepseek-chat)")
    p.add_argument("--limit", type=int, default=None, help="只跑前 N 条(调试)")
    p.add_argument("--out", default=None, help="报告输出路径")
    args = p.parse_args(argv)

    kw = {}
    if args.anchor_file:
        kw["anchor_file"] = Path(args.anchor_file)
    if args.vec_file:
        kw["vec_file"] = Path(args.vec_file)
    if args.model:
        kw["model"] = args.model
    if args.limit:
        kw["limit"] = args.limit
    if args.out:
        kw["out_path"] = Path(args.out)

    run_pipeline(args.conv, **kw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
