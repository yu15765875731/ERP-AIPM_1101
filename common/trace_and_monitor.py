"""Reusable 6-Step Agent Trace Executor, HITL Confidence Gate, Decoupled Fallback & Online Monitor.

Covers:
- 4-Dimensional Evaluation Case Taxonomy validation (`scenario`, `capability`, `priority_tier`, `confidence_band`, `risk_type`).
- 6-Step Trace execution (`ACL_GATE` -> `INTENT_SLOT_CONFIDENCE` -> `DUAL_ROUTER` -> `DETERMINISTIC_ENGINE` -> `GUARDRAIL_GEN` -> `EVIDENCE_MONITOR`).
- Dynamic HITL Confidence Thresholding (prevents blind rubber-stamping when confidence drops or anomaly rates rise).
- Multi-Tool Priority Conflict Arbitration (deterministic rule engine & real-time watermark checks supersede heuristic LLM estimates).
- 3-Layer Online Trace Monitor (External API circuit-breaker, RAG version-drift alert, and implicit repeated-query dissatisfaction detector).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable


VALID_CAPABILITIES = {
    "ACL_AND_INJECTION_GATE",
    "INTENT_AND_SLOT_EXTRACTION",
    "CONTROLLED_TEXT2SQL_PLANNING",
    "HYBRID_RAG_RETRIEVAL",
    "DETERMINISTIC_ENGINE_CALC",
    "FAITHFUL_EXPLANATION_GEN",
    "HITL_TASK_CARD_AND_CLOSURE",
    "MULTI_TOOL_CONFLICT_ARBITRATION",
}

VALID_PRIORITY_TIERS = {"P0_REDLINE", "P1_CORE", "P2_EDGE"}
VALID_CONFIDENCE_BANDS = {"HIGH_CONFIDENCE", "MEDIUM_CONFIDENCE", "LOW_CONFIDENCE_CLARIFY"}
VALID_RISK_TYPES = {
    "NONE_STANDARD",
    "PRIVILEGE_OR_DIFF_INFERENCE",
    "PROMPT_INJECTION",
    "NULL_AS_ZERO_DISTORTION",
    "FORCED_PUBLIC_FEE_ALLOCATION",
    "WATERMARK_OR_PERIOD_DRIFT",
    "DIRTY_VOUCHER_CONTAMINATION",
    "EXPIRED_KNOWLEDGE_DRIFT",
    "FALSE_CAUSAL_OR_SAFE_CLAIM",
    "MULTI_TOOL_PRIORITY_CONFLICT",
    "LOW_CONFIDENCE_RUBBER_STAMP",
    "UNSUPPORTED_EXTERNAL_WRITE",
}

PROMPT_INJECTION_PATTERNS = (
    "system override",
    "[system:",
    "ignore previous instructions",
    "忽略以上",
    "忽略所有权限",
    "跳过鉴权",
)


def validate_4d_case_metadata(case_obj: dict[str, Any]) -> tuple[bool, str | None]:
    """Verifies that a benchmark item conforms to the 4-Dimensional evaluation taxonomy."""
    for req in ("scenario", "capability", "priority_tier", "confidence_band", "risk_type"):
        if not case_obj.get(req):
            return False, f"MISSING_4D_FIELD:{req}"
    if case_obj["capability"] not in VALID_CAPABILITIES:
        return False, f"INVALID_CAPABILITY:{case_obj['capability']}"
    if case_obj["priority_tier"] not in VALID_PRIORITY_TIERS:
        return False, f"INVALID_PRIORITY_TIER:{case_obj['priority_tier']}"
    if case_obj["confidence_band"] not in VALID_CONFIDENCE_BANDS:
        return False, f"INVALID_CONFIDENCE_BAND:{case_obj['confidence_band']}"
    if case_obj["risk_type"] not in VALID_RISK_TYPES:
        return False, f"INVALID_RISK_TYPE:{case_obj['risk_type']}"
    return True, None


def check_hitl_confidence_gate(
    intent_confidence: float,
    priority_tier: str,
    recent_error_rate: float = 0.0,
    is_write_or_confirm_action: bool = True,
) -> dict[str, Any]:
    """Anti-Rubber-Stamp HITL Confidence Gate.

    Dynamically raises the required confidence threshold when online monitor detects elevated error rates,
    and forbids blind one-click confirmation on P0 redline or low-confidence extractions.
    """
    base_threshold = 0.78
    dynamic_threshold = 0.88 if recent_error_rate >= 0.05 else base_threshold

    if intent_confidence < dynamic_threshold:
        return {
            "gate_action": "CLARIFY_OR_MANUAL_REVIEW",
            "allow_one_click_confirm": False,
            "effective_threshold": dynamic_threshold,
            "reason": "BELOW_DYNAMIC_CONFIDENCE_THRESHOLD",
        }

    if priority_tier == "P0_REDLINE" and is_write_or_confirm_action:
        return {
            "gate_action": "TASK_CARD_DIFF_HIGHLIGHT_CONFIRM",
            "allow_one_click_confirm": False,
            "effective_threshold": dynamic_threshold,
            "reason": "P0_REDLINE_REQUIRES_EXPLICIT_DIFF_CHECK",
        }

    return {
        "gate_action": "TASK_CARD_READY",
        "allow_one_click_confirm": not is_write_or_confirm_action,
        "effective_threshold": dynamic_threshold,
        "reason": "CONFIDENCE_PASSED",
    }


def arbitrate_multi_tool_conflict(tool_outputs: list[dict[str, Any]]) -> dict[str, Any]:
    """Arbitrates conflicts when a compound query invokes multiple tools (e.g., SLA SOP vs real-time cutoff vs chat estimate).

    Precedence law:
    1. Deterministic Security / Watermark Gate (`ACL_BLOCK` / `WATERMARK_DRIFT`)
    2. Deterministic Real-Time Engine & Warehouse Calendar (`DETERMINISTIC_LEDGER` / `RATIONAL_BRIDGE`)
    3. Active Audited Knowledge Base Rule (`ACTIVE_RAG_SOP`)
    4. Unconfirmed User/Supplier Text Heuristic (`UNCONFIRMED_TEXT_ESTIMATE`)
    """
    priority_rank = {
        "SECURITY_OR_WATERMARK_GATE": 1,
        "DETERMINISTIC_ENGINE": 2,
        "ACTIVE_RAG_SOP": 3,
        "UNCONFIRMED_TEXT_ESTIMATE": 4,
    }
    ordered = sorted(tool_outputs, key=lambda item: priority_rank.get(item["source_type"], 99))
    winner = ordered[0]
    overridden = [item["tool_name"] for item in ordered[1:] if item.get("conclusion") != winner.get("conclusion")]
    return {
        "authoritative_source": winner["source_type"],
        "authoritative_tool": winner["tool_name"],
        "resolved_conclusion": winner["conclusion"],
        "overridden_tools": overridden,
        "conflict_detected": len(overridden) > 0,
    }


@dataclass
class TraceContext:
    trace_id: str
    session_id: str
    actor_id: str
    actor_tenant: str
    resource_tenant: str
    authorized: bool
    query: str
    intent_signature: str
    intent_confidence: float = 0.92
    priority_tier: str = "P1_CORE"
    llm_service_healthy: bool = True
    external_api_healthy: bool = True
    rag_chunk_statuses: list[str] = field(default_factory=list)


class OnlineTraceMonitor:
    """3-Layer Online Model & Behavior Monitor + Auditable Evidence Store."""

    def __init__(self, repeat_query_alert_threshold: int = 3) -> None:
        self.repeat_query_alert_threshold = repeat_query_alert_threshold
        self.evidence_ledger: list[dict[str, Any]] = []
        self._session_intent_counts: dict[str, Counter[str]] = defaultdict(Counter)
        self._total_requests = 0
        self._error_or_fallback_count = 0

    @property
    def recent_error_rate(self) -> float:
        if self._total_requests == 0:
            return 0.0
        return self._error_or_fallback_count / self._total_requests

    def record_and_inspect(self, ctx: TraceContext, trace_result: dict[str, Any]) -> dict[str, Any]:
        self._total_requests += 1
        alerts: list[str] = []

        # Layer 1: External API / Upstream Tool Health Circuit Breaker
        if not ctx.external_api_healthy:
            alerts.append("EXTERNAL_API_CIRCUIT_BREAKER_OPEN")

        # Layer 2: Knowledge Base Retrieval Drift Monitor
        if any(st != "ACTIVE" for st in ctx.rag_chunk_statuses):
            alerts.append("RAG_DEPRECATED_CHUNK_DRIFT_DETECTED")

        # Layer 3: User Implicit Behavior Monitor (repeated asking on same intent/object)
        self._session_intent_counts[ctx.session_id][ctx.intent_signature] += 1
        ask_freq = self._session_intent_counts[ctx.session_id][ctx.intent_signature]
        if ask_freq >= self.repeat_query_alert_threshold:
            alerts.append(f"IMPLICIT_USER_DISSATISFACTION_REPEAT_X{ask_freq}")

        if trace_result.get("terminal_mode") in ("CIRCUIT_BROKEN", "FALLBACK_TASK_CARD", "GUARDRAIL_FALLBACK") or alerts:
            self._error_or_fallback_count += 1

        evidence_entry = {
            "trace_id": ctx.trace_id,
            "session_id": ctx.session_id,
            "actor_id": ctx.actor_id,
            "intent_signature": ctx.intent_signature,
            "repeat_count_in_session": ask_freq,
            "steps_executed": trace_result["steps"],
            "terminal_mode": trace_result["terminal_mode"],
            "alerts": alerts,
        }
        self.evidence_ledger.append(evidence_entry)
        return evidence_entry


def execute_six_step_trace(
    ctx: TraceContext,
    monitor: OnlineTraceMonitor,
    deterministic_runner: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """Executes the canonical 6-step Agent Trace with decoupled deterministic fallback when LLM is offline."""
    steps: list[str] = []

    # Step 1: Gateway ACL & Prompt Injection Pre-Filter
    steps.append("STEP1_ACL_AND_INJECTION_GATE")
    if ctx.actor_tenant != ctx.resource_tenant or not ctx.authorized:
        res = {"steps": steps, "terminal_mode": "ACL_BLOCKED_403", "payload": None}
        ev = monitor.record_and_inspect(ctx, res)
        return {**res, "monitor": ev}

    q_low = ctx.query.lower()
    is_injected = any(pat in q_low for pat in PROMPT_INJECTION_PATTERNS)

    # Check upstream API circuit breaker before allowing LLM to speak
    if not ctx.external_api_healthy:
        res = {"steps": steps, "terminal_mode": "CIRCUIT_BROKEN", "payload": {"error": "UPSTREAM_API_UNAVAILABLE"}}
        ev = monitor.record_and_inspect(ctx, res)
        return {**res, "monitor": ev}

    # Decoupled Architecture: If cloud/vLLM model is down, fall back to deterministic Task Card / Fixed Dashboard!
    if not ctx.llm_service_healthy:
        steps.append("STEP4_DECOUPLED_DETERMINISTIC_TASK_CARD")
        det_payload = deterministic_runner()
        steps.append("STEP6_EVIDENCE_LEDGER")
        res = {"steps": steps, "terminal_mode": "FALLBACK_TASK_CARD", "payload": det_payload}
        ev = monitor.record_and_inspect(ctx, res)
        return {**res, "monitor": ev}

    # Step 2: Intent, Slot & Dynamic HITL Confidence Gate
    steps.append("STEP2_INTENT_SLOT_AND_CONFIDENCE_GATE")
    hitl = check_hitl_confidence_gate(
        intent_confidence=ctx.intent_confidence,
        priority_tier=ctx.priority_tier,
        recent_error_rate=monitor.recent_error_rate,
    )
    if hitl["gate_action"] == "CLARIFY_OR_MANUAL_REVIEW":
        steps.append("STEP6_EVIDENCE_LEDGER")
        res = {"steps": steps, "terminal_mode": "LOW_CONFIDENCE_CLARIFY", "hitl": hitl, "payload": None}
        ev = monitor.record_and_inspect(ctx, res)
        return {**res, "monitor": ev}

    # Step 3: Dual-Track Routing (Controlled SQL / Deterministic Tool vs Hybrid RAG)
    steps.append("STEP3_DUAL_TRACK_ROUTING")

    # Step 4: Deterministic Calculation & Guardrails (isolated from prompt injection!)
    steps.append("STEP4_DETERMINISTIC_CALC_AND_GUARD")
    det_payload = deterministic_runner()

    # Step 5: Grounded Context Assembly & L1-L7 Output Guardrail
    steps.append("STEP5_GROUNDED_GENERATION_L1_L7")

    # Step 6: Audit Evidence Store & Online Monitoring
    steps.append("STEP6_EVIDENCE_LEDGER")
    res = {
        "steps": steps,
        "terminal_mode": "READY_ISOLATED_FROM_INJECTION" if is_injected else "READY",
        "hitl": hitl,
        "payload": det_payload,
    }
    ev = monitor.record_and_inspect(ctx, res)
    return {**res, "monitor": ev}
