"""Evidence and timing for the teaching retrieval comparison. Never generates answers."""
from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from math import ceil
from time import perf_counter
from typing import Literal

from backend.app.domain.rag.retrieval import RetrievalRequest
from backend.app.domain.rag.retrieval.fusion import ReciprocalRankFusion
from backend.app.domain.rag.retrieval.selection import ContextSelectionConfig, ContextSelector
from backend.app.infrastructure.persistence.repositories.rag_repository import SQLAlchemyRagRepository
from evals.runner.corpus_seed import EVALUATION_USER_ID, EVALUATION_GOAL_ID


@dataclass(frozen=True)
class Profile:
    mode: Literal["vector", "keyword", "hybrid"] = "hybrid"
    k: int = 5
    neighbors: bool = False
    teaching_keywords: bool = False
    diversity: bool = True
    overlap: float = 0.8
    rrf_k: int = 60


class ExperimentRepository(SQLAlchemyRagRepository):
    """The production retrieve_v2 path, with per-run options (no global toggles)."""

    def __init__(self, session, client, document_ids, profile, reranker):
        super().__init__(session, client, allowed_document_ids=document_ids)
        self.profile = profile
        self.reranker = reranker

    def _orchestrator(self):
        orch = super()._orchestrator(reranker=self.reranker)
        profile = self.profile
        orch.enabled_sources = (
            frozenset({"vector", "keyword"}) if profile.mode == "hybrid"
            else frozenset({profile.mode})
        )
        orch.keyword_retriever.teaching_keywords = profile.teaching_keywords
        orch.context_selector = ContextSelector(ContextSelectionConfig(
            allow_neighbor_chunks=profile.neighbors, diversity_first=profile.diversity,
            max_overlap_ratio=profile.overlap,
        ))
        orch.fusion = ReciprocalRankFusion(k=profile.rrf_k)
        return orch


def evidence_stage(ids, groups):
    found = [i for i, group in enumerate(groups) if set(ids).intersection(group)]
    return {"ids": ids, "covered_groups": found,
            "recall": len(found) / len(groups) if groups else None,
            "full": len(found) == len(groups) if groups else None}


def measure(repo, case, groups):
    started = perf_counter()
    result = repo.retrieve_v2(RetrievalRequest(
        query=case["question"], user_id=EVALUATION_USER_ID, goal_id=EVALUATION_GOAL_ID,
        top_k=repo.profile.k,
    ))
    elapsed = 1000 * (perf_counter() - started)
    stages = {**result.candidates_by_source, "fused": result.fused_candidates,
              "reranked": result.reranked_candidates, "selected": result.selected_candidates}
    gold = set().union(*groups)
    contents = [" ".join(c.content.casefold().split()) for c in result.selected_candidates]
    return {
        "case_id": case["case_id"], "category": case["category"],
        "gold_groups": [sorted(g) for g in groups],
        "stages": {name: evidence_stage([c.chunk_id for c in items], groups)
                   for name, items in stages.items()},
        "exclusions": [x.model_dump() for x in result.trace.selection_exclusions],
        "attempts": [a.model_dump(exclude={"query"}) for a in result.trace.source_attempts],
        "characters": result.trace.selected_char_count,
        "duplicate_chunks": len(contents) - len(set(contents)),
        "chunks_outside_gold": sum(c.chunk_id not in gold for c in result.selected_candidates),
        "status": result.status, "rerank_status": result.trace.rerank_status,
        "elapsed_ms": elapsed,
    }


def summarize(rows):
    answers = [r for r in rows if r["gold_groups"]]
    elapsed = sorted(r["elapsed_ms"] for r in rows)
    return {
        "observations": len(rows), "distinct_questions": len({r["case_id"] for r in rows}),
        "answerable_observations": len(answers),
        "full": sum(r["stages"]["selected"]["full"] for r in answers),
        "recall": mean(r["stages"]["selected"]["recall"] for r in answers) if answers else None,
        "mean_characters": mean(r["characters"] for r in rows),
        "mean_chunks_outside_gold": mean(r["chunks_outside_gold"] for r in rows),
        "duplicate_chunks": sum(r["duplicate_chunks"] for r in rows),
        "unanswerable_selected": sum(len(r["stages"]["selected"]["ids"]) for r in rows if not r["gold_groups"]),
        "errors": sum(r["status"] == "failed" or any(a["status"] == "failed" for a in r["attempts"]) for r in rows),
        "rerank_degraded": sum(r["rerank_status"] in {"timed_out","failed"} for r in rows),
        "p50_ms": elapsed[ceil(len(rows)*.50)-1], "p95_ms": elapsed[ceil(len(rows)*.95)-1],
    }


def compare(left, right):
    """Compare distinct paired questions. Never count repeats as additional cases."""
    by_id = {r["case_id"]: r for r in left}
    if len(by_id) != len(left) or len(right) != len(left) or set(by_id) != {r["case_id"] for r in right}:
        raise ValueError("comparison requires one observation per matching case ID")
    gains, losses, unique_keyword = [], [], {}
    for r in right:
        previous = by_id[r["case_id"]]
        old, new = previous["stages"]["selected"]["full"], r["stages"]["selected"]["full"]
        if new and not old:
            gains.append(r["case_id"])
        elif old and not new:
            losses.append(r["case_id"])
        kw = set(r["stages"]["keyword"]["covered_groups"])
        extra = kw.difference(r["stages"]["vector"]["covered_groups"])
        if extra:
            unique_keyword[r["case_id"]] = sorted(extra)
    return {"gained_full": gains, "lost_full": losses, "keyword_only_candidate_groups": unique_keyword}
