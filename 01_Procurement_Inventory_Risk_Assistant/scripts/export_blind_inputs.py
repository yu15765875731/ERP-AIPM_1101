"""Exports all label-free blind evaluation JSONL suites for Project 1."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.exit(subprocess.call([sys.executable, str(ROOT / "experiments.py"), "--mode", "export_blind"]))
