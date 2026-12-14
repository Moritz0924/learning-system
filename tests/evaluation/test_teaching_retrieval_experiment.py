from pathlib import Path

from backend.app.domain.rag.retrieval import RetrievalOrchestrator, RetrievalRequest
from evals.runner.gold_chunk_map_v2 import build_corpus_chunks_v2
from evals.runner.hybrid_holdout import load_holdout, map_active_groups
from evals.runner.teaching_retrieval import evidence_stage


def test_keyword_only_has_no_vector_or_metadata_attempt():
    class Empty:
        def retrieve(self, request, *, query, analysis):
            return ()

    class Forbidden:
        def retrieve(self, *args, **kwargs):
            raise AssertionError("disabled source ran")

    orchestrator = RetrievalOrchestrator(
        Forbidden(), Empty(), Forbidden(), enabled_sources=frozenset({"keyword"})
    )
    result = orchestrator.retrieve(RetrievalRequest(query="FastAPI"))
    assert [(a.source, a.status) for a in result.trace.source_attempts] == [
        ("keyword", "succeeded")
    ]
    assert result.status == "no_context"


def test_evidence_stage_preserves_order_and_handles_empty_gold():
    assert evidence_stage(["b", "a"], [{"a", "b"}, {"c"}]) == {
        "ids": ["b", "a"], "covered_groups": [0], "recall": 0.5, "full": False
    }
    assert evidence_stage(["a"], [])["full"] is None


def test_frozen_holdout_spans_map_to_v2_with_separate_lexical_probes():
    evals = Path(__file__).resolve().parents[2] / "evals"
    corpus = evals / "corpus/learning_qa_v1"
    cases, probes = load_holdout(
        evals / "datasets/hybrid_holdout_v1", corpus, evals / "datasets/learning_qa_v1.jsonl"
    )
    _, chunks = build_corpus_chunks_v2(corpus)
    mapped = map_active_groups(cases + probes, chunks)
    assert len(cases) == 60
    assert len(probes) == 21
    assert sum(bool(mapped[c["case_id"]]) for c in cases) == 48
    assert all(len(mapped[c["case_id"]]) >= 2 for c in cases if c["category"] == "multi")
