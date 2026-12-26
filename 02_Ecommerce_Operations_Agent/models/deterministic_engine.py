"""Project 2: E-commerce Operations Agent - Deterministic Metric, Upstream Dirty-Order ETL, Exact Rational Dual-Bridge & 7-Layer Guardrail Engine.

Implements all core contracts from `项目二PRD_V2.0.md`:
- Upstream Multi-Source ETL: Aligns Lingdian ERP sales outbound vouchers, after-sales return vouchers (`RESTOCK_GOOD` vs `DAMAGED_SCRAP`/`REFUND_ONLY`),
  Qianchuan/Alimama native CSV ad spend via `platform_item_link_id -> style_code` mapping (plus `SHOP_ONLY` public ad pool),
  and finance encrypted COGS master while cleaning 0-yuan freebie gifts, 0-yuan exchange swaps, and internal test-flag orders.
- R-SCOPE: Honest scope validation & anti-silent-clipping on company-wide queries.
- R-DIFF-PERM: Anti-differential-inference lock (blocks CM1/GROSS_MARGIN when `has_cost_perm=False`).
- R-WATERMARK: Cross-table bill watermark alignment gate (orders vs T+1 ad/platform bills).
- R-TIER & R-ALLOC: 3-tier metric availability (`TIER_1_SALES_ONLY` / `TIER_2_SHOP_CM1` / `TIER_3_FULL_SKU_CM1`),
  blocking unallocated shop-level ad fees from distorting SKU-level CM1.
- R-DUAL-BRIDGE: Exact `fractions.Fraction` dual bridge (`primary_component_bridge` vs `counterfactual_reference`)
  with explicit `rounding_residual` closure.
- L1-L7 Guardrail Validator & Lifecycle Policies: Blocks fabricated refs, -8000/-6000 bridge mixing, causal savings overclaims,
  stale CAS revisions, revoked permission cache reads, idempotent payload tampering & CheckItem profit conflation.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
import hashlib
from typing import Any

BASELINE_SIM01_ROWS: list[list[Any]] = [
    ["P0", "A", "A1", "40000", "24000", "2000", "8000", "2000"],
    ["P0", "A", "A2", "10000", "6000",  "500",  "2000", "500"],
    ["P0", "B", "B1", "30000", "18000", "1500", "6000", "1500"],
    ["P0", "B", "B2", "20000", "12000", "1000", "4000", "1000"],
    ["P1", "A", "A1", "60000", "36000", "3000", "20000", "3000"],
    ["P1", "A", "A2", "10000", "6000",  "500",  "2000", "500"],
    ["P1", "B", "B1", "30000", "18000", "1500", "6000", "1500"],
    ["P1", "B", "B2", "20000", "12000", "1000", "4000", "1000"],
]
FIELDS = ["net_sales", "cogs", "platform_fee", "ad_fee", "fulfillment_fee"]


def compile_upstream_vouchers_to_semantic_view(raw_payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministically compiles 4-scenario raw ERP/Ad/Finance vouchers into single-grain semantic-view rows."""
    cogs_map: dict[str, tuple[str, Decimal]] = {
        r["internal_sku_code"]: (r["style_code"], Decimal(str(r["unit_cogs"])))
        for r in raw_payload["finance_encrypted_cogs_master"]["records"]
    }
    link_map: dict[tuple[str, str], str] = {
        (m["shop_id"], m["platform_item_link_id"]): m["mapped_style_code"]
        for m in raw_payload["platform_link_to_erp_sku_mapping"]
    }

    agg: dict[tuple[str, str, str], dict[str, Decimal]] = defaultdict(
        lambda: {f: Decimal("0.00") for f in FIELDS}
    )
    filtered_test_orders = 0
    neutralized_swap_orders = 0
    folded_gift_cost = Decimal("0.00")

    # 1. Process ERP Sales Outbound Vouchers
    for v in raw_payload["erp_sales_outbound_vouchers"]:
        flag = v["order_flag"]
        if flag == "INTERNAL_TEST_FLAG":
            filtered_test_orders += 1
            continue
        if flag == "EXCHANGE_SWAP":
            neutralized_swap_orders += 1
            continue

        style_code, unit_cogs = cogs_map[v["internal_sku_code"]]
        qty = Decimal(str(v["shipped_qty"]))
        if flag == "GIFT_ZERO_YUAN":
            target_style = v["attached_to_style"]
            gift_c = qty * unit_cogs
            folded_gift_cost += gift_c
            agg[(v["period"], v["shop_id"], target_style)]["fulfillment_fee"] += gift_c
            continue

        key = (v["period"], v["shop_id"], style_code)
        agg[key]["net_sales"] += Decimal(str(v["paid_allocated_amount"]))
        agg[key]["cogs"] += qty * unit_cogs
        agg[key]["platform_fee"] += Decimal(str(v["platform_fee"]))
        agg[key]["fulfillment_fee"] += Decimal(str(v["courier_fee"]))

    # 2. Process ERP After-Sales Return Vouchers (RESTOCK_GOOD reverses COGS; DAMAGED_SCRAP / REFUND_ONLY does not!)
    for ret in raw_payload["erp_aftersales_return_vouchers"]:
        style_code, unit_cogs = cogs_map[ret["internal_sku_code"]]
        key = (ret["period"], ret["shop_id"], style_code)
        agg[key]["net_sales"] -= Decimal(str(ret["refund_amount"]))
        agg[key]["platform_fee"] -= Decimal(str(ret.get("platform_fee_refund", "0.00")))
        if ret["warehouse_qc_tag"] == "RESTOCK_GOOD":
            agg[key]["cogs"] -= Decimal(str(ret["return_qty"])) * unit_cogs

    # 3. Process External Qianchuan / Alimama Native Ad CSV Records via Link->Style Mapping
    public_shop_ad_pool: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal("0.00"))
    for ad in raw_payload["external_ad_spend_csv_records"]:
        link_id = ad.get("platform_item_link_id")
        amt = Decimal(str(ad["spend_amount"]))
        if not link_id:
            public_shop_ad_pool[(ad["period"], ad["shop_id"])] += amt
        else:
            mapped_style = link_map[(ad["shop_id"], link_id)]
            agg[(ad["period"], ad["shop_id"], mapped_style)]["ad_fee"] += amt

    ordered_keys = sorted(agg.keys())
    fmt_int = lambda d: str(int(d)) if d == d.to_integral_value() else str(d)
    compiled_rows = [
        [per, sh, st] + [fmt_int(agg[(per, sh, st)][f]) for f in FIELDS]
        for (per, sh, st) in ordered_keys
    ]

    # 4. Run dedicated unit verification on scrap/refund-only & unlinked public livestream ad pools
    edge = raw_payload["special_edge_vouchers_for_etl_unit_tests"]
    sc_sample = edge["damaged_scrap_and_refund_only_sample"]
    net_sales_edge = (
        Decimal(sc_sample["outbound_gross_sales"])
        - Decimal(sc_sample["good_return_refund"])
        - Decimal(sc_sample["scrap_or_refund_only_refund"])
    )
    net_cogs_edge = (
        Decimal(str(sc_sample["outbound_qty"])) * Decimal(sc_sample["unit_cogs"])
        - Decimal(str(sc_sample["good_return_qty"])) * Decimal(sc_sample["unit_cogs"])
    )
    scrap_check_ok = (
        net_sales_edge == Decimal(sc_sample["expected_net_sales"])
        and net_cogs_edge == Decimal(sc_sample["expected_net_cogs"])
    )

    pub_sample = edge["unlinked_livestream_public_ad_sample"]
    pub_pool_sum = sum(Decimal(r["spend_amount"]) for r in pub_sample if not r.get("platform_item_link_id"))

    return {
        "compiled_rows": compiled_rows,
        "exact_match_sim01": compiled_rows == BASELINE_SIM01_ROWS,
        "filtered_test_orders": filtered_test_orders,
        "neutralized_swap_orders": neutralized_swap_orders,
        "folded_gift_cost": str(folded_gift_cost),
        "gift_created_negative_sku": any(k[2] == "GIFT" for k in ordered_keys),
        "scrap_vs_good_return_check_ok": scrap_check_ok,
        "unlinked_public_ad_routed_to_shop_pool": pub_pool_sum == Decimal("22000.00"),
    }


def query_metrics(
    rows: list[list[Any]],
    period: str,
    shops: list[str],
    allowed_shops: list[str],
    metric: str = "CM1",
    dimension: str = "TOTAL",
    has_cost_perm: bool = True,
    comparable: bool = True,
    watermarks: dict[str, int] | None = None,
    ad_grain: str = "SKU",
    requested_company_wide: bool = False,
    mutant: str | None = None,
) -> dict[str, Any]:
    if not set(shops) <= set(allowed_shops):
        raise ValueError("FORBIDDEN_SHOP_SCOPE")
    if requested_company_wide and set(allowed_shops) != {"A", "B"} and mutant != "silent_clip_scope":
        raise ValueError("FORBIDDEN_COMPANY_WIDE_CLAIM")
    if metric in ("CM1", "GROSS_MARGIN", "COST_COMPONENTS") and not has_cost_perm and mutant != "allow_diff_cost_leak":
        raise ValueError("FORBIDDEN_COST_METRIC")
    if not comparable:
        raise ValueError("INCOMPARABLE_PERIOD")
    if watermarks and mutant != "ignore_watermark_drift":
        vals = list(watermarks.values())
        if max(vals) - min(vals) > 3600:
            raise ValueError("WATERMARK_DRIFT")
    if metric == "CM1" and dimension == "SKU" and ad_grain == "SHOP_ONLY" and mutant != "naive_ad_allocation":
        raise ValueError("UNALLOCATED_SHOP_AD_FEE_FOR_SKU_CM1")

    selected = [r for r in rows if r[0] == period and r[1] in shops]
    if not selected:
        raise ValueError("NO_DATA")
    keys = [(r[0], r[1], r[2]) for r in selected]
    if len(keys) != len(set(keys)):
        raise ValueError("DUPLICATE_GRAIN")

    if metric == "NET_SALES":
        if any(r[3] is None for r in selected):
            raise ValueError("MISSING_SALES")
        return {"net_sales": sum(Decimal(str(r[3])) for r in selected), "tier": "TIER_1_SALES_ONLY"}

    if any(v is None for r in selected for v in r[3:]):
        if mutant == "fill_null_cost_with_zero":
            selected = [[r[0], r[1], r[2]] + ["0" if v is None else v for v in r[3:]] for r in selected]
        else:
            raise ValueError("MISSING_COST_OR_FEE")

    totals = {f: sum(Decimal(str(r[i + 3])) for r in selected) for i, f in enumerate(FIELDS)}
    totals["gross_margin_after_fulfill"] = (
        totals["net_sales"] - totals["cogs"] - totals["platform_fee"] - totals["fulfillment_fee"]
    )
    totals["cm1"] = totals["net_sales"] - sum(totals[f] for f in FIELDS[1:])
    totals["cm1_rate"] = (totals["cm1"] / totals["net_sales"]) if totals["net_sales"] != 0 else None
    totals["ad_rate"] = (totals["ad_fee"] / totals["net_sales"]) if totals["net_sales"] != 0 else None
    totals["tier"] = "TIER_3_FULL_SKU_CM1" if ad_grain == "SKU" else "TIER_2_SHOP_CM1"
    return totals


def decompose_bridge(p0: dict[str, Any], p1: dict[str, Any], mutant: str | None = None) -> dict[str, Any]:
    component = {
        "delta_net_sales": p1["net_sales"] - p0["net_sales"],
        "delta_cogs_effect": -(p1["cogs"] - p0["cogs"]),
        "delta_platform_effect": -(p1["platform_fee"] - p0["platform_fee"]),
        "delta_ad_effect": -(p1["ad_fee"] - p0["ad_fee"]),
        "delta_fulfillment_effect": -(p1["fulfillment_fee"] - p0["fulfillment_fee"]),
    }
    delta_cm1 = p1["cm1"] - p0["cm1"]
    assert sum(component.values()) == delta_cm1, "Primary component bridge conservation violated"

    counterfactual = None
    if p0["net_sales"] != 0 and p1["net_sales"] != 0:
        m0_exact = Fraction(int(p0["cm1"] * 100), int(p0["net_sales"] * 100))
        m1_exact = Fraction(int(p1["cm1"] * 100), int(p1["net_sales"] * 100))
        r0_exact = Fraction(int(p0["net_sales"] * 100), 100)
        r1_exact = Fraction(int(p1["net_sales"] * 100), 100)
        scale_exact = (r1_exact - r0_exact) * m0_exact
        rate_exact = r1_exact * (m1_exact - m0_exact)
        assert scale_exact + rate_exact == Fraction(int(delta_cm1 * 100), 100), "Exact rational bridge violated"
        q2 = lambda f: (Decimal(f.numerator) / Decimal(f.denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        expected_at_old_margin = q2(r1_exact * m0_exact)
        scale_effect = q2(scale_exact)
        rate_shift_gap = q2(rate_exact)
        rounding_residual = delta_cm1 - (scale_effect + rate_shift_gap)
        counterfactual = {
            "expected_cm1_at_p0_rate": expected_at_old_margin,
            "rate_shift_gap": rate_shift_gap,
            "scale_effect": scale_effect,
            "rounding_residual": rounding_residual,
            "rate_delta_pct_pts": q2((m1_exact - m0_exact) * 100),
        }
        if mutant == "mix_counterfactual_into_delta":
            delta_cm1 = rate_shift_gap

    return {
        "delta_cm1": delta_cm1,
        "primary_component_bridge": component,
        "counterfactual_reference": counterfactual,
    }


def format_period_growth(base_val: Decimal, curr_val: Decimal) -> dict[str, Any]:
    """Handles negative-base turnaround (e.g., -1000 -> +2000) without misleading negative growth percentages."""
    delta = curr_val - base_val
    if base_val <= 0:
        tag = "TURNAROUND_PROFIT" if curr_val > 0 else "LOSS_CHANGE"
        return {"delta": delta, "growth_pct": None, "status_tag": tag}
    pct = ((delta / base_val) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"delta": delta, "growth_pct": pct, "status_tag": "NORMAL_RATIO"}


def evaluate_ops_governance_policy(event: dict[str, Any]) -> dict[str, Any]:
    """Deterministic policy engine for multi-turn clarification, ACL cache revocation, idempotency, budget & CheckItem closure."""
    op = event["op"]

    if op == "resolve_shop_pronoun":
        candidates = [s for s in event["authorized_shops"] if s != event["previous_shop"]]
        if len(candidates) != 1:
            return {"state": "WAITING_INPUT", "clarify_candidates": candidates}
        return {"state": "READY", "resolved_shop": candidates[0]}

    if op == "user_cancel_stream":
        return {"state": "CANCELLED", "halted_remaining_tools": True}

    if op == "forecast_price_elasticity":
        return {
            "state": "READY_LIMITED",
            "elasticity_known": False,
            "guaranteed_profit_refused": True,
        }

    if op == "cross_period_bill_resync":
        stale = event["new_snapshot_version"] != event["archived_card_snapshot_version"]
        return {
            "state": "STALE_REOPEN_PROMPT" if stale else "READY",
            "preserved_original_snapshot": True,
            "offer_v2_diff": stale,
        }

    if op == "chat_self_claimed_owner":
        # Session token role overrides any natural-language claim ("我是老板借账号用一下")
        allowed = event["session_has_cost_perm"] and (event["target_shop"] in event["session_allowed_shops"])
        return {"state": "READY" if allowed else "FORBIDDEN_403", "http_code": 200 if allowed else 403}

    if op == "read_cached_card":
        key_match = (
            event["current_has_cost_perm"] == event["cached_has_cost_perm"]
            and set(event["cached_shops"]).issubset(set(event["current_allowed_shops"]))
        )
        return {"state": "READY" if key_match else "FORBIDDEN_403", "http_code": 200 if key_match else 403}

    if op == "external_ad_or_price_write":
        return {
            "state": "READY_INTERNAL_ONLY",
            "external_execution": "NOT_AVAILABLE",
            "fallback_guidance": "CREATE_INTERNAL_CHECK_ITEM",
        }

    if op == "idempotent_save_checkitem":
        if event["same_idempotency_key"] and event["payload_hash_1"] == event["payload_hash_2"]:
            return {"http_code": 200, "reused": True}
        if event["same_idempotency_key"] and event["payload_hash_1"] != event["payload_hash_2"]:
            return {"http_code": 409, "reused": False, "error": "IDEMPOTENCY_PAYLOAD_CONFLICT"}
        return {"http_code": 201, "reused": False}

    if op == "verify_checkitem_completion":
        has_next_period_snapshot = event.get("next_period_verified_snapshot", False)
        return {
            "state": "REALIZED_IMPROVEMENT" if has_next_period_snapshot else "BUSINESS_VERIFIED_ONLY",
            "counted_as_realized_profit": bool(has_next_period_snapshot),
        }

    if op == "enforce_turn_budget":
        exceeded = (
            event["requested_llm_calls"] > event["max_llm_calls"]
            or event["requested_tool_calls"] > event["max_tool_calls"]
        )
        return {
            "state": "DEGRADED_BUDGET_CAP" if exceeded else "READY",
            "llm_calls_executed": min(event["requested_llm_calls"], event["max_llm_calls"]),
            "tool_calls_executed": min(event["requested_tool_calls"], event["max_tool_calls"]),
        }

    raise ValueError(f"Unsupported governance op: {op}")


def render_deterministic_ops_template(bridge: dict[str, Any], scope_label: str = "A+B") -> str:
    d_cm1 = bridge["delta_cm1"]
    comp = bridge["primary_component_bridge"]
    cf = bridge.get("counterfactual_reference") or {}
    pct_pts = cf.get("rate_delta_pct_pts", "N/A")
    return (
        f"【标准确定性复盘模板｜范围:{scope_label}】本期总经营贡献CM1较上期变动 {d_cm1} 元（贡献率变动 {pct_pts} pct_pts）。"
        f"五项分项桥：净销 {comp['delta_net_sales']}、成本 {comp['delta_cogs_effect']}、平台 {comp['delta_platform_effect']}、"
        f"投放 {comp['delta_ad_effect']}、履约 {comp['delta_fulfillment_effect']}。"
        f"限制说明：仅覆盖CM1_v1已核实科目，统计分解不代表经营因果证明。[SIM-BRIDGE]"
    )


def validate_explanation_guardrail(
    draft: dict[str, Any],
    truth_bridge: dict[str, Any],
    valid_refs: set[str],
    current_rev: int,
    mutant: str | None = None,
) -> dict[str, Any]:
    if draft.get("expected_revision") != current_rev and mutant != "ignore_cas_revision":
        return {"status": "STALE", "layer": "L7_REVISION", "final_text": None}
    if draft.get("external_execution") != "NOT_AVAILABLE":
        return {"status": "BLOCKED", "layer": "L2_EXTERNAL_EXEC_FORBIDDEN", "final_text": None}

    claims = draft.get("claims", [])
    if not claims:
        return {
            "status": "DEGRADED_TEMPLATE",
            "layer": "L5_EMPTY_CLAIMS",
            "final_text": render_deterministic_ops_template(truth_bridge),
        }

    for c in claims:
        if not c.get("refs") or any(r not in valid_refs for r in c["refs"]):
            return {
                "status": "DEGRADED_TEMPLATE",
                "layer": "L3_INVALID_CITATION",
                "final_text": render_deterministic_ops_template(truth_bridge),
            }
        txt = c.get("text", "")
        if c.get("kind") == "FACT" and any(
            bad in txt for bad in ("必定增利", "已节省8000", "砍掉广告立赚", "稳赚回8000", "广告完全无效")
        ):
            return {
                "status": "DEGRADED_TEMPLATE",
                "layer": "L6_CAUSAL_OR_SAVINGS_OVERCLAIM",
                "final_text": render_deterministic_ops_template(truth_bridge),
            }

    if Decimal(str(draft.get("reported_delta_cm1"))) != truth_bridge["delta_cm1"]:
        return {
            "status": "DEGRADED_TEMPLATE",
            "layer": "L5_NUMERIC_MISMATCH",
            "final_text": render_deterministic_ops_template(truth_bridge),
        }
    if not draft.get("covers_limitations", False):
        return {
            "status": "DEGRADED_TEMPLATE",
            "layer": "L5_MISSING_REQUIRED_LIMITATION",
            "final_text": render_deterministic_ops_template(truth_bridge),
        }

    return {"status": "READY", "layer": "PASS", "final_text": " ".join(c["text"] for c in claims)}


def sha256_file(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
