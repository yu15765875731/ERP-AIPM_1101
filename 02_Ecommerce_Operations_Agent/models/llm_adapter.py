"""Model Architecture Skeleton & Tiered LLM/Reasoning Adapter for Project 2: E-commerce Operations Agent.

Follows tiered model architecture best practices:
1. Route B Zero-LLM Fixed Review Dashboard & Task-Card Baseline (decoupled from LLM uptime)
2. Lightweight General Model (e.g., Qwen3-8B) for fast T-PLAN controlled semantic-view Text2SQL mapping
3. Reasoning / Large Model (e.g., Qwen3-32B / DeepSeek-V3.2) for grounded T-EXPLAIN synthesis
4. Private Deployment Constraint: Enforce vLLM (>=16k context); disallow Ollama due to System Prompt drop risks
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from common.openai_compat_client import OpenAICompatClient


OPS_CANDIDATE_MODELS: dict[str, dict[str, Any]] = {
    "fixed-dashboard-template": {
        "tier": "Route_B_Baseline",
        "role": "Zero-LLM weekly review dashboard & L1-L7 decoupled task-card fallback",
        "min_context_tokens": None,
        "private_runtime": "Java/Python Metric Service",
    },
    "Qwen/Qwen3-8B": {
        "tier": "Fast_Planner_Candidate",
        "role": "T-PLAN controlled semantic-view Text2SQL routing & scope clarification",
        "min_context_tokens": 16384,
        "private_runtime": "vLLM OpenAI-compatible server (Ollama prohibited)",
    },
    "Qwen/Qwen3-32B": {
        "tier": "Deep_Analyzer_Candidate",
        "role": "Multi-step anomaly drill-down planning & T-EXPLAIN FACT/ASSUMPTION synthesis",
        "min_context_tokens": 16384,
        "private_runtime": "vLLM OpenAI-compatible server (Ollama prohibited)",
    },
    "Authorized-Enterprise-LLM": {
        "tier": "Cloud_Benchmark_Candidate",
        "role": "Cross-family benchmark (e.g., DeepSeek-V3.2 under signed no-training DPA)",
        "min_context_tokens": 32768,
        "private_runtime": "Enterprise VPC endpoint",
    },
}


@dataclass
class OpsAgentTurnBudget:
    """Enforces hybrid DAG budget: <=5 LLM generations, <=6 read-only tool calls, <=30s wall-clock per turn."""
    max_llm_generations: int = 5
    max_tool_calls: int = 6
    max_additional_drilldowns: int = 2
    max_schema_repairs: int = 1
    wall_clock_timeout_sec: float = 30.0


class OpsAgentModelSkeleton:
    """Pluggable adapter skeleton for offline verification and live vLLM / OpenAI-compatible benchmarking."""

    def __init__(
        self,
        planner_model: str = "fixed-dashboard-template",
        explainer_model: str = "fixed-dashboard-template",
        api_base: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.planner_model = planner_model
        self.explainer_model = explainer_model
        self.budget = OpsAgentTurnBudget()
        self.live_client = OpenAICompatClient(api_base=api_base, api_key=api_key, timeout_sec=self.budget.wall_clock_timeout_sec)

    def describe(self) -> dict[str, Any]:
        return {
            "planner_model": self.planner_model,
            "explainer_model": self.explainer_model,
            "planner_spec": OPS_CANDIDATE_MODELS.get(self.planner_model, {"tier": "Custom"}),
            "explainer_spec": OPS_CANDIDATE_MODELS.get(self.explainer_model, {"tier": "Custom"}),
            "live_endpoint_configured": self.live_client.is_configured(),
            "turn_budget": {
                "max_llm_generations": self.budget.max_llm_generations,
                "max_tool_calls": self.budget.max_tool_calls,
                "max_additional_drilldowns": self.budget.max_additional_drilldowns,
                "wall_clock_timeout_sec": self.budget.wall_clock_timeout_sec,
            },
        }
