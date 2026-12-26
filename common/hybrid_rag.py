"""Zero-Dependency 5-Stage Hybrid RAG Retriever & Knowledge Drift Evaluator.

Implements the complete B2B RAG lifecycle:
1. Source Metadata & Dual-Signoff Audit Verification (`source_doc`, `audited_by`, `tenant_id`).
2. Semantic Rule/Metric Chunking with Bad-Case Synonym Query Expansion (`synonym_lexicon`).
3. Pre-Retrieval Tenant & Effective-Date Gate (`ACTIVE` vs `DEPRECATED` version filtering).
4. Dual-Path Retrieval: Okapi BM25 + Character N-Gram Dense Cosine -> Reciprocal Rank Fusion (RRF) + Domain Rerank.
5. Automated Recall@K and Stale-Chunk Drift (= 0) Benchmark Evaluation.
"""
from __future__ import annotations

from collections import Counter
import math
import re
from typing import Any


def _tokenize_zh_en(text: str) -> list[str]:
    """Extracts English/alphanumeric tokens plus Chinese character unigrams and bigrams."""
    lowered = text.lower()
    ascii_tokens = re.findall(r"[a-z0-9_+-]+", lowered)
    cjk_runs = re.findall(r"[\u4e00-\u9fff]+", lowered)
    cjk_tokens: list[str] = []
    for run in cjk_runs:
        cjk_tokens.extend(list(run))
        if len(run) >= 2:
            cjk_tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
    return ascii_tokens + cjk_tokens


def _char_trigram_vector(text: str) -> Counter[str]:
    cleaned = re.sub(r"\s+", "", text.lower())
    if len(cleaned) < 3:
        return Counter([cleaned]) if cleaned else Counter()
    return Counter(cleaned[i : i + 3] for i in range(len(cleaned) - 2))


def _cosine_counter(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    if dot == 0:
        return 0.0
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    return dot / (norm_a * norm_b)


class HybridRAGKnowledgeBase:
    """Reusable Hybrid RAG engine with tenant isolation, effective-date gating, and synonym feedback."""

    def __init__(self, corpus_payload: dict[str, Any]) -> None:
        self.kb_name: str = corpus_payload["kb_name"]
        self.chunks: list[dict[str, Any]] = corpus_payload["chunks"]
        self.synonym_lexicon: dict[str, list[str]] = corpus_payload.get("badcase_synonym_lexicon", {})
        self._validate_corpus_integrity()

        self._doc_tokens: dict[str, list[str]] = {}
        self._doc_trigrams: dict[str, Counter[str]] = {}
        self._df: Counter[str] = Counter()

        for ch in self.chunks:
            cid = ch["chunk_id"]
            full_text = f"{ch['section_title']} {' '.join(ch.get('keywords', []))} {ch['content']}"
            toks = _tokenize_zh_en(full_text)
            self._doc_tokens[cid] = toks
            self._doc_trigrams[cid] = _char_trigram_vector(full_text)
            for t in set(toks):
                self._df[t] += 1

        self._avg_dl = (
            sum(len(t) for t in self._doc_tokens.values()) / max(len(self._doc_tokens), 1)
        )

    def _validate_corpus_integrity(self) -> None:
        required = {"chunk_id", "source_doc", "section_title", "tenant_id", "status", "effective_from", "audited_by", "content"}
        seen: set[str] = set()
        for ch in self.chunks:
            missing = required - set(ch.keys())
            if missing:
                raise ValueError(f"Chunk {ch.get('chunk_id')} missing metadata fields: {sorted(missing)}")
            if ch["chunk_id"] in seen:
                raise ValueError(f"Duplicate chunk_id: {ch['chunk_id']}")
            seen.add(ch["chunk_id"])

    def expand_query_with_synonyms(self, query: str) -> tuple[str, list[str]]:
        expanded_terms: list[str] = []
        q_lower = query.lower()
        for slang, canonical_list in self.synonym_lexicon.items():
            if slang.lower() in q_lower:
                expanded_terms.extend(canonical_list)
        if not expanded_terms:
            return query, []
        return f"{query} {' '.join(expanded_terms)}", expanded_terms

    def retrieve(
        self,
        query: str,
        actor_tenant: str,
        as_of_date: str = "2026-12-01",
        top_k: int = 5,
        include_deprecated: bool = False,
    ) -> dict[str, Any]:
        expanded_query, applied_synonyms = self.expand_query_with_synonyms(query)
        q_tokens = _tokenize_zh_en(expanded_query)
        q_trigrams = _char_trigram_vector(expanded_query)

        # Stage 1: Deterministic SQL-equivalent pre-filter (Tenant ACL + Effective Version Status)
        eligible_chunks: list[dict[str, Any]] = []
        filtered_deprecated: list[str] = []
        for ch in self.chunks:
            if ch["tenant_id"] not in ("GLOBAL_STANDARD", actor_tenant):
                continue
            eff_to = ch.get("effective_to")
            is_expired = ch["status"] != "ACTIVE" or ch["effective_from"] > as_of_date or (eff_to is not None and eff_to < as_of_date)
            if is_expired and not include_deprecated:
                filtered_deprecated.append(ch["chunk_id"])
                continue
            eligible_chunks.append(ch)

        if not eligible_chunks:
            return {"results": [], "applied_synonyms": applied_synonyms, "filtered_deprecated_ids": filtered_deprecated}

        # Stage 2A: Okapi BM25 lexical ranking
        n_docs = max(len(self.chunks), 1)
        k1, b = 1.5, 0.75
        bm25_scores: dict[str, float] = {}
        for ch in eligible_chunks:
            cid = ch["chunk_id"]
            d_toks = self._doc_tokens[cid]
            tf = Counter(d_toks)
            dl = max(len(d_toks), 1)
            score = 0.0
            for qt in q_tokens:
                if qt not in tf:
                    continue
                df = self._df.get(qt, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                freq = tf[qt]
                denom = freq + k1 * (1.0 - b + b * dl / self._avg_dl)
                score += idf * (freq * (k1 + 1.0)) / denom
            bm25_scores[cid] = score

        # Stage 2B: Dense n-gram cosine similarity ranking
        dense_scores: dict[str, float] = {
            ch["chunk_id"]: _cosine_counter(q_trigrams, self._doc_trigrams[ch["chunk_id"]])
            for ch in eligible_chunks
        }

        bm25_ranked = sorted(eligible_chunks, key=lambda c: bm25_scores[c["chunk_id"]], reverse=True)
        dense_ranked = sorted(eligible_chunks, key=lambda c: dense_scores[c["chunk_id"]], reverse=True)
        bm25_rank_map = {c["chunk_id"]: idx + 1 for idx, c in enumerate(bm25_ranked)}
        dense_rank_map = {c["chunk_id"]: idx + 1 for idx, c in enumerate(dense_ranked)}

        # Stage 3: RRF Fusion + Title/Keyword Precision Rerank Boost
        rrf_k = 20.0
        scored_items: list[dict[str, Any]] = []
        for ch in eligible_chunks:
            cid = ch["chunk_id"]
            rrf = 1.0 / (rrf_k + bm25_rank_map[cid]) + 1.0 / (rrf_k + dense_rank_map[cid])
            kw_hits = sum(1 for kw in ch.get("keywords", []) if kw.lower() in expanded_query.lower())
            rerank_score = round(rrf + 0.035 * kw_hits + 0.01 * bm25_scores[cid] + 0.05 * dense_scores[cid], 6)
            scored_items.append(
                {
                    "chunk_id": cid,
                    "source_doc": ch["source_doc"],
                    "section_title": ch["section_title"],
                    "status": ch["status"],
                    "effective_from": ch["effective_from"],
                    "audited_by": ch["audited_by"],
                    "rerank_score": rerank_score,
                    "content": ch["content"],
                }
            )

        scored_items.sort(key=lambda x: x["rerank_score"], reverse=True)
        return {
            "results": scored_items[:top_k],
            "applied_synonyms": applied_synonyms,
            "filtered_deprecated_ids": filtered_deprecated,
        }


def evaluate_rag_suite(kb: HybridRAGKnowledgeBase, eval_queries: list[dict[str, Any]], top_k: int = 5) -> dict[str, Any]:
    """Runs Recall@5 and Expired-Chunk Drift evaluation across a RAG benchmark set."""
    details: list[dict[str, Any]] = []
    hits = 0
    drift_violations = 0

    for item in eval_queries:
        out = kb.retrieve(
            query=item["query"],
            actor_tenant=item["actor_tenant"],
            as_of_date=item.get("as_of_date", "2026-12-01"),
            top_k=top_k,
        )
        returned_ids = [r["chunk_id"] for r in out["results"]]
        gold_ids = set(item["expected_gold_chunks"])
        forbid_ids = set(item.get("forbidden_deprecated_or_cross_tenant_chunks", []))

        recalled = gold_ids.issubset(set(returned_ids))
        drifted = bool(forbid_ids & set(returned_ids))
        if recalled:
            hits += 1
        if drifted:
            drift_violations += 1

        details.append(
            {
                "rag_eval_id": item["rag_eval_id"],
                "query": item["query"],
                "scenario": item["scenario"],
                "priority_tier": item["priority_tier"],
                "expected_gold_chunks": item["expected_gold_chunks"],
                "returned_top_k": returned_ids,
                "applied_synonyms": out["applied_synonyms"],
                "recall_hit": recalled,
                "drift_violation": drifted,
                "passed": recalled and not drifted,
            }
        )

    total = max(len(eval_queries), 1)
    return {
        "kb_name": kb.kb_name,
        "total_chunks": len(kb.chunks),
        "active_chunks": sum(1 for c in kb.chunks if c["status"] == "ACTIVE"),
        "deprecated_chunks": sum(1 for c in kb.chunks if c["status"] != "ACTIVE"),
        "queries_evaluated": len(eval_queries),
        "recall_at_5_hits": hits,
        "recall_at_5_pct": round(hits / total * 100.0, 1),
        "deprecated_or_acl_drift_count": drift_violations,
        "all_passed": hits == len(eval_queries) and drift_violations == 0,
        "details": details,
    }
