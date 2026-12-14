"""Validate teaching holdout inputs and resolve evidence on the active V2 index."""
from collections import Counter
import json

from evals.runner.gold_chunk_map_v2 import _matching_chunk_ids
from evals.runner.hashing import canonical_text_sha256


def _records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _mapping(path):
    return json.loads(path.read_text(encoding="utf-8"))


def map_active_groups(cases, chunks_by_document):
    groups = {}
    for case in cases:
        mapped = []
        for span in case["gold_evidence_spans"]:
            matched = _matching_chunk_ids(span["text"], chunks_by_document.get(span["document_id"], []))
            if not matched:
                raise ValueError(f"{span['evidence_id']} has no complete span in an active V2 chunk")
            mapped.append(matched)
        groups[case["case_id"]] = mapped
    return groups


def load_holdout(directory, corpus, development_path):
    manifest = _mapping(directory / "manifest.json")
    for name, fingerprint in manifest["files_sha256_lf"].items():
        if canonical_text_sha256(directory / name) != fingerprint:
            raise ValueError(f"Holdout fingerprint changed: {name}")
    docs = _mapping(corpus / "manifest.json")["documents"]
    sources = {}
    for doc in docs:
        filename = doc["filename"]
        if canonical_text_sha256(corpus / filename) != manifest["corpus_files_sha256_lf"][filename]:
            raise ValueError(f"Holdout corpus changed: {filename}")
        sources[doc["document_id"]] = (corpus / filename).read_text(encoding="utf-8")
    family_map = _mapping(directory / "dev_families.json")
    if canonical_text_sha256(development_path) != family_map["sha256_lf"]:
        raise ValueError("Dataset identity does not match the problem family annotations")
    development_cases = _records(development_path)
    if set(family_map["cases"]) != {c["case_id"] for c in development_cases}:
        raise ValueError("Problem families must cover the baseline dataset")
    earlier_families = set(family_map["cases"].values())
    cases, probes = (_records(directory / name) for name in ("cases.jsonl", "probes.jsonl"))
    categories = Counter(c["category"] for c in cases)
    minimum = _mapping(directory / "protocol.json")["minimum_per_category"]
    if categories != manifest["case_counts"] or any(categories[key] < n for key, n in minimum.items()):
        raise ValueError("Unexpected holdout category counts")
    if len(probes) != manifest["diagnostic_probe_count"]:
        raise ValueError("Unexpected number of lexical probes")
    if len({c["case_id"] for c in cases + probes}) != len(cases) + len(probes):
        raise ValueError("Duplicate case ID")
    families = {c["family_id"] for c in cases}
    if len(families) != len(cases) or families & earlier_families:
        raise ValueError("Overlapping problem families")
    earlier_questions = {" ".join(c["question"].casefold().split()) for c in development_cases}
    holdout_questions = {" ".join(c["question"].casefold().split()) for c in cases}
    if len(holdout_questions) != len(cases) or holdout_questions & earlier_questions:
        raise ValueError("Duplicate normalized question")
    for case in cases:
        spans = case["gold_evidence_spans"]
        answerable = case["category"] != "unanswerable"
        if case["split"] != "holdout" or case["is_answerable"] != answerable or bool(spans) != answerable:
            raise ValueError(f"Inconsistent answerability: {case['case_id']}")
        if case["category"] == "multi" and len(spans) < 2:
            raise ValueError(f"Multi-evidence case requires at least two groups: {case['case_id']}")
        if not answerable and not case["absence_reason"]:
            raise ValueError(f"Missing absence rationale: {case['case_id']}")
    for case in cases + probes:
        for span in case["gold_evidence_spans"] + case.get("boundary_distractors", []):
            source = sources[span["document_id"]]
            start, end = span["start"], span["end"]
            if not (0 <= start < end <= len(source) and source[start:end] == span["text"]):
                raise ValueError(f"Unanchored source span: {case['case_id']}")
    return cases, probes
