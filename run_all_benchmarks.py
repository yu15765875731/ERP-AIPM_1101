"""Master Benchmark CLI Runner for ERP-AIPM Reusable Dual-Project Evaluation Suite.

Supports running both upstream supply-chain (01) and downstream multi-shop operations (02)
benchmarks, or exporting label-free blind JSONL inputs for external LLM / API evaluation.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUITE_MAP = {
    "01": ROOT / "01_Procurement_Inventory_Risk_Assistant" / "experiments.py",
    "02": ROOT / "02_Ecommerce_Operations_Agent" / "experiments.py",
}


def parse_cli() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ERP-AIPM B2B Supply Chain & Operations AI Agent Reusable Benchmark Harness"
    )
    parser.add_argument(
        "--project",
        choices=["all", "01", "02"],
        default="all",
        help="Select target benchmark suite: 'all' (default), '01' (Procurement Risk), or '02' (Operations Agent).",
    )
    parser.add_argument(
        "--mode",
        choices=["offline_verify", "export_blind"],
        default="offline_verify",
        help="Run full deterministic/RAG/AST/trace benchmark verification or export label-free blind JSONL suites.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20261125,
        help="Deterministic random seed for property-based conservation checks.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_cli()
    targets = ["01", "02"] if args.project == "all" else [args.project]

    for key in targets:
        script = SUITE_MAP[key]
        print(f"=== Running {script.parent.name} (mode={args.mode}, seed={args.seed}) ===")
        rc = subprocess.call([sys.executable, str(script), "--mode", args.mode, "--seed", str(args.seed)])
        if rc != 0:
            return rc

    print("=== All selected ERP-AIPM benchmark suites passed! ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
