"""Replay historical V2 selector decisions without a database or provider calls."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from statistics import mean
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from backend.app.domain.rag.retrieval import ContextSelectionConfig, ContextSelector, FusedCandidate
from backend.app.domain.rag.retrieval.selection import _are_neighbors, _boundary_overlap_ratio, _same_content
from evals.runner.gold_chunk_map_v2 import build_corpus_chunks_v2, build_gold_chunk_map_v2


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def measure(chunks, groups):
    selected = [chunk.chunk_id for chunk in chunks]
    matched = [group.evidence_id for group in groups if group.acceptable_chunk_ids.intersection(selected)]
    acceptable = {chunk_id for group in groups for chunk_id in group.acceptable_chunk_ids}
    pairs = list(combinations(chunks, 2))
    overlaps = [_boundary_overlap_ratio(left.content, right.content) for left, right in pairs]
    return {
        "selected": selected,
        "matched_groups": matched,
        "total_groups": len(groups),
        "evidence_recall": len(matched) / len(groups) if groups else None,
        "chars_with_separators": ContextSelector().context_char_count(chunks),
        "non_gold_chunks": sum(chunk_id not in acceptable for chunk_id in selected) if groups else None,
        "pair_count": len(pairs),
        "duplicate_pairs": sum(_same_content(left, right) for left, right in pairs),
        "sum_boundary_overlap_ratios": sum(overlaps),
        "max_boundary_overlap_ratio": max(overlaps, default=0.0),
    }


def aggregate(rows):
    labeled = [row for row in rows if row["total_groups"]]
    chunks = sum(len(row["selected"]) for row in labeled)
    pairs = sum(row["pair_count"] for row in rows)
    return {
        "contexts": len(rows),
        "answerable": len(labeled),
        "hit": mean(bool(row["matched_groups"]) for row in labeled),
        "all_evidence_hit": mean(row["evidence_recall"] == 1 for row in labeled),
        "evidence_recall": mean(row["evidence_recall"] for row in labeled),
        "mean_chars_all_contexts": mean(row["chars_with_separators"] for row in rows),
        "mean_chunks_all_contexts": mean(len(row["selected"]) for row in rows),
        "non_gold_fraction_answerable": sum(row["non_gold_chunks"] for row in labeled) / chunks if chunks else None,
        "duplicate_pairs": sum(row["duplicate_pairs"] for row in rows),
        "pairs": pairs,
        "mean_pairwise_boundary_overlap": sum(row["sum_boundary_overlap_ratios"] for row in rows) / pairs if pairs else None,
        "max_boundary_overlap_ratio": max(row["max_boundary_overlap_ratio"] for row in rows),
    }


def load_inputs(fixture):
    corpus = ROOT / "evals/corpus/learning_qa_v1"
    dataset = ROOT / "evals/datasets/learning_qa_v1.jsonl"
    identity = SimpleNamespace(**fixture["embedding_identity"])
    _, documents = build_corpus_chunks_v2(corpus, embedding_client=identity)
    gold = build_gold_chunk_map_v2(dataset, corpus_dir=corpus, embedding_client=identity)
    if (gold.corpus_hash, gold.chunking_config_hash) != (fixture["corpus_hash"], fixture["chunking_config_hash"]):
        raise ValueError("V2 corpus or chunk policy differs from the archived run")
    # Only the projection consumed by ContextSelector was archived. No original
    # fusion scores or per-source provenance are available from these ID lists.
    chunks = {
        chunk.chunk_id: FusedCandidate.model_construct(
            chunk_id=chunk.chunk_id, document_id=chunk.document_id,
            content=chunk.content, metadata=chunk.metadata,
        )
        for document in documents.values() for chunk in document
    }
    return chunks, {key: case.evidence_groups for key, case in gold.cases.items()}


def compare(record, chunks, groups):
    order = tuple(chunks[key].model_copy(update={"reranked_rank": rank})
                  for rank, key in enumerate(record["reranked"], 1))
    modes = {}
    for name, neighbors, diversity in (
        ("baseline", False, True),
        ("allow_neighbors", True, True),
        ("allow_neighbors_without_diversity", True, False),
    ):
        selector = ContextSelector(ContextSelectionConfig(
            allow_neighbor_chunks=neighbors, diversity_first=diversity,
        ))
        selected, exclusions = selector.select_with_exclusions(order)
        modes[name] = {
            **measure(selected, groups),
            "exclusions": [item.model_dump(exclude_none=True) for item in exclusions],
        }
    if modes["baseline"]["selected"] != record["selected"]:
        raise ValueError(f"Baseline did not reproduce the archived selection: {record['case_id']}")
    return modes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    fixture = read_json(ROOT / "evals/datasets/selection_replay_20261118.json")
    chunks, gold = load_inputs(fixture)
    historical = {
        case: measure([chunks[key] for key in ids], gold.get(case, ()))
        for case, ids in fixture["test_baseline_repeat_0"].items()
    }
    development = {
        record["case_id"]: compare(record, chunks, gold.get(record["case_id"], ()))
        for record in fixture["development_k5"]
    }
    modes = next(iter(development.values()))
    target = "rag-multi-003"
    original = historical[target]["selected"]
    missing = [key for group in gold[target] if not group.acceptable_chunk_ids.intersection(original)
               for key in sorted(group.acceptable_chunk_ids)]
    summary = {
        "scope": "Offline policy replay using original V2 reranked IDs where recorded. Test baseline contexts use the archived first repeat. Non-gold fraction counts chunks outside annotated evidence groups; relevance of those chunks is unjudged.",
        "test_historical_summary": aggregate(list(historical.values())),
        "test_historical_answerable_summary": aggregate([row for row in historical.values() if row["total_groups"]]),
        "test_historical_multi_evidence": aggregate([row for row in historical.values() if row["total_groups"] > 1]),
        "test_baseline_first_repeat": historical,
        "test_pairs": [
            {"case_id": record["case_id"], "k": record["k"],
             "modes": compare(record, chunks, gold[record["case_id"]])}
            for record in fixture["test_rank_probes"]
        ],
        "test_missing_original_order": {
            "case_ids": sorted(set(historical) - {r["case_id"] for r in fixture["test_rank_probes"]}),
            "rag_multi_003": {
                "candidate_reranked_rank": None,
                "selection_exclusion_reason": None,
                "missing_gold_neighbors_of_selected": [
                    {"missing": key, "selected": other,
                     "boundary_overlap_ratio": _boundary_overlap_ratio(chunks[key].content, chunks[other].content)}
                    for key in missing for other in original if _are_neighbors(chunks[key], chunks[other])
                ],
            },
        },
        "development_k5_summary": {
            mode: aggregate([case[mode] for case in development.values()]) for mode in modes
        },
        "development_k5_exclusion_counts": {
            mode: dict(Counter(item["reason"] for case in development.values() for item in case[mode]["exclusions"]))
            for mode in modes
        },
        "development_k5_multi_evidence": {
            mode: aggregate([case[mode] for case in development.values() if case[mode]["total_groups"] > 1])
            for mode in modes
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
