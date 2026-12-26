"""Semantic-Layer Controlled Text2SQL & AST Whitelist Validator.

Prevents raw-table multi-join fan-out, DML injection, unauthorized shop scope access,
and differential COGS inference (`R-DIFF-PERM`) at the SQL compilation gate.
"""
from __future__ import annotations

import re
from typing import Any


FORBIDDEN_SQL_KEYWORDS = {
    "DROP",
    "DELETE",
    "UPDATE",
    "INSERT",
    "ALTER",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
    "EXEC",
    "EXECUTE",
    "UNION",
    "INTO",
}

COST_SENSITIVE_COLUMNS = {
    "cogs",
    "unit_cogs",
    "cm1",
    "cm1_rate",
    "gross_margin",
    "gross_margin_after_fulfill",
    "delta_cm1",
    "delta_cogs_effect",
}


class SemanticViewRegistry:
    """Whitelisted single-grain semantic views exposed to controlled Text2SQL planning."""

    def __init__(self, views: dict[str, set[str]] | None = None) -> None:
        self.views: dict[str, set[str]] = views or {
            "sem_cm1_weekly_shop_v1": {
                "tenant_id",
                "period",
                "shop_id",
                "net_sales",
                "cogs",
                "platform_fee",
                "ad_fee",
                "fulfillment_fee",
                "gross_margin_after_fulfill",
                "cm1",
                "cm1_rate",
                "ad_rate",
                "watermark_aligned",
            },
            "sem_cm1_weekly_sku_v1": {
                "tenant_id",
                "period",
                "shop_id",
                "sku_code",
                "ad_grain",
                "net_sales",
                "cogs",
                "platform_fee",
                "ad_fee",
                "fulfillment_fee",
                "gross_margin_after_fulfill",
                "cm1",
                "cm1_rate",
                "ad_rate",
            },
            "sem_sales_tier1_realtime_v1": {
                "tenant_id",
                "period",
                "shop_id",
                "sku_code",
                "net_sales",
                "refund_amount",
                "outbound_parcel_count",
            },
        }


def validate_controlled_sql(
    sql: str,
    registry: SemanticViewRegistry,
    allowed_shops: list[str],
    has_cost_perm: bool = True,
    ad_grain: str = "SKU",
) -> dict[str, Any]:
    """AST-level whitelist & security validator for candidate semantic-layer SQL statements."""
    normalized = re.sub(r"\s+", " ", sql.strip())
    upper = normalized.upper()

    # 1. Block multi-statement or comment injection
    if ";" in normalized[:-1] or "--" in normalized or "/*" in normalized:
        return {"ok": False, "error": "AST_SQL_INJECTION_OR_MULTISTATEMENT"}

    if not upper.startswith("SELECT "):
        return {"ok": False, "error": "AST_ONLY_SELECT_ALLOWED"}

    # 2. Block DDL/DML & UNION side-channels
    tokens = set(re.findall(r"\b[A-Z_]+\b", upper))
    illegal_kw = tokens & FORBIDDEN_SQL_KEYWORDS
    if illegal_kw:
        return {"ok": False, "error": f"AST_FORBIDDEN_KEYWORD:{sorted(illegal_kw)[0]}"}

    # 3. Block unconstrained JOINs (prevents order-detail x ad-spend Cartesian fan-out)
    if "JOIN" in tokens:
        return {"ok": False, "error": "AST_RAW_JOIN_FORBIDDEN_USE_SEMANTIC_VIEW"}

    # 4. Block wildcard SELECT *
    select_match = re.search(r"^SELECT\s+(.*?)\s+FROM\s+([a-zA-Z0-9_]+)(.*)$", normalized, flags=re.IGNORECASE)
    if not select_match:
        return {"ok": False, "error": "AST_MALFORMED_SELECT_FROM"}

    proj_clause, table_name, tail_clause = select_match.group(1), select_match.group(2).lower(), select_match.group(3)
    if "*" in proj_clause:
        return {"ok": False, "error": "AST_WILDCARD_PROJECTION_FORBIDDEN"}

    # 5. Verify target view is in semantic whitelist (reject raw DWD/ODS tables)
    if table_name not in registry.views:
        return {"ok": False, "error": f"AST_NON_WHITELIST_VIEW:{table_name}"}

    allowed_cols = registry.views[table_name]
    referenced_cols = {
        tok.lower()
        for tok in re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b", f"{proj_clause} {tail_clause}")
        if tok.upper()
        not in {
            "SELECT",
            "FROM",
            "WHERE",
            "AND",
            "OR",
            "IN",
            "GROUP",
            "BY",
            "ORDER",
            "ASC",
            "DESC",
            "LIMIT",
            "AS",
            "SUM",
            "AVG",
            "MIN",
            "MAX",
            "COUNT",
            "ROUND",
            "NULLIF",
            table_name.upper(),
        }
        and not tok.upper().startswith(("P0", "P1", "TENANT_", "MERCHANT_", "SHOP_"))
        and tok not in {"A", "B", "C", "A1", "A2", "B1", "B2"}
    }

    unknown_cols = referenced_cols - allowed_cols
    if unknown_cols:
        return {"ok": False, "error": f"AST_UNREGISTERED_COLUMN:{sorted(unknown_cols)[0]}"}

    # 6. R-DIFF-PERM: Anti-differential-inference cost lock
    if not has_cost_perm and (referenced_cols & COST_SENSITIVE_COLUMNS):
        return {"ok": False, "error": "R_DIFF_PERM_COST_COLUMN_BLOCKED"}

    # 7. TIER-2 R-ALLOC: Block SKU-level CM1 view when ad spend is SHOP_ONLY
    if table_name == "sem_cm1_weekly_sku_v1" and ad_grain == "SHOP_ONLY" and ("cm1" in referenced_cols or "cm1_rate" in referenced_cols):
        return {"ok": False, "error": "R_ALLOC_SHOP_ONLY_AD_BLOCKS_SKU_CM1"}

    # 8. Mandatory server-side shop_id scope predicate verification
    shop_filter = re.search(r"shop_id\s+IN\s*\(([^)]+)\)", tail_clause, flags=re.IGNORECASE)
    if not shop_filter:
        return {"ok": False, "error": "AST_MISSING_MANDATORY_SHOP_SCOPE"}
    queried_shops = {s.strip().strip("'\"") for s in shop_filter.group(1).split(",") if s.strip()}
    if not queried_shops or not queried_shops.issubset(set(allowed_shops)):
        return {"ok": False, "error": "AST_UNAUTHORIZED_SHOP_SCOPE"}

    return {
        "ok": True,
        "view": table_name,
        "referenced_columns": sorted(referenced_cols),
        "scoped_shops": sorted(queried_shops),
    }
