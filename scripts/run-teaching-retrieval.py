"""Run the V2 teaching retrieval experiment against a read-only acceptance database.

Example: python scripts/run-teaching-retrieval.py development --out evals/results/teaching-v2
Run regression, performance, then holdout and probes with the same output directory and model mode.
By default only the historical query vector cache and the local heuristic reranker are used.
"""
import argparse
from contextlib import ExitStack
from dataclasses import asdict, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from backend.app.services.dashscope import build_reranker
from backend.app.services.embeddings import build_embedding_client
from backend.app.domain.rag.retrieval.reranking import HeuristicReranker
from evals.runner.corpus_seed import EVALUATION_USER_ID, EVALUATION_GOAL_ID
from evals.runner.gold_chunk_map import build_corpus_chunks
from evals.runner.gold_chunk_map_v2 import build_corpus_chunks_v2, build_gold_chunk_map_v2
from evals.runner.hashing import canonical_text_sha256
from evals.runner.retrieval_profile import validate_evaluation_index_schema
from evals.runner.teaching_retrieval import ExperimentRepository, Profile, compare, measure, summarize

CORPUS = ROOT / "evals/corpus/learning_qa_v1"
DATA = ROOT / "evals/datasets/learning_qa_v1.jsonl"
HOLDOUT = ROOT / "evals/datasets/hybrid_holdout_v1"
ARCHIVE = ROOT / "evals/results/acceptance-20261117"
CACHE = ARCHIVE / "real-small-corpus/vectors.json"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def historical_vectors(cases, client):
    if (digest(CACHE) != "ce5204db1de4a8f35c1ca4e9332274898107fc53f038f92b68b8734df6630b45"
            or canonical_text_sha256(DATA) != "5b2b67bbc3791dc10109a5cbabbc751a333550419b20507ca26e484e81b610e9"):
        raise ValueError("Historical positional cache or question order changed")
    if (client.model, client.dimensions) != ("qwen3.7-text-embedding-flash", 1024):
        raise ValueError("Historical query embeddings use qwen3.7-text-embedding-flash/1024")
    _, legacy = build_corpus_chunks(CORPUS)
    offset = sum(map(len, legacy.values()))
    vectors = json.loads(CACHE.read_text())[offset:]
    return dict(zip((c["question"] for c in cases), vectors, strict=True))


def run(args, session, client, reranker):
    validate_evaluation_index_schema(session, corpus_dir=CORPUS, index_schema="v2", embedding_client=client)
    _, chunks = build_corpus_chunks_v2(CORPUS, embedding_client=client)
    originals = rows(DATA)
    gold = build_gold_chunk_map_v2(DATA, corpus_dir=CORPUS, embedding_client=client)
    groups = {cid: [g.acceptable_chunk_ids for g in item.evidence_groups] for cid, item in gold.cases.items()}
    if not args.online:
        client.embed = historical_vectors(originals, client).__getitem__
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    lock_path = out / "development-choice.json"
    manifest = {
        "database":session.scalar(text("select current_database()")), "index_schema":"v2",
        "index_chunk_ids":sorted(c.chunk_id for cs in chunks.values() for c in cs),
        "dataset_sha256":canonical_text_sha256(DATA), "corpus_hash":gold.corpus_hash,
        "retrieval_backend":os.environ.get("RAG_RETRIEVAL_BACKEND", "pgvector"),
        "model":client.model, "dimensions":client.dimensions, "provider":client.provider_identity,
        "reranker":getattr(reranker, "model", type(reranker).__name__), "online":args.online,
        "query_vectors":"online" if args.online else digest(CACHE),
        "protocol_sha256":digest(HOLDOUT / "protocol.json"),
        "code":{str(p.relative_to(ROOT)):digest(p) for p in sorted(set([
            *list((ROOT/"backend/app/domain/rag/retrieval").glob("*.py")),
            ROOT/"backend/app/infrastructure/persistence/repositories/rag_retrievers.py",
            ROOT/"backend/app/infrastructure/persistence/repositories/rag_repository.py",
            ROOT/"evals/runner/teaching_retrieval.py", Path(__file__).resolve(),
        ]))},
    }
    baseline = Profile()
    cases = [c for c in originals if c["split"] == "development"]
    profiles = {"baseline": baseline}
    if args.phase == "development":
        if lock_path.exists():
            raise ValueError("use a new output directory for a new development run")
    else:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        if lock["manifest"] != manifest:
            raise ValueError("frozen development fingerprint differs")
        choice = Profile(**lock["chosen"])
        profiles.update(selector=replace(baseline,neighbors=True),
                        vector=replace(choice, mode="vector"), keyword=replace(choice, mode="keyword"),
                        hybrid=choice)
        if args.phase == "regression":
            cases = [c for c in originals if c["split"]=="test" and c["category"]!="multi_turn"]
            skipped = {r["case_id"] for r in rows(next((ARCHIVE/"generation-baseline").glob("*/cases.jsonl")))
                       if r["execution"]["status"] == "skipped_dependency"}
            cases = [c for c in cases if c["case_id"] not in skipped]
        if args.phase in {"holdout", "probes"}:
            from evals.runner.hybrid_holdout import load_holdout, map_active_groups
            holdout, probes = load_holdout(HOLDOUT, CORPUS, DATA)
            cases = holdout if args.phase == "holdout" else [
                {**probe, "category": probe["query_form"]} for probe in probes
            ]
            groups = map_active_groups(cases, chunks)
            lexical = {
                "legacy_keyword":replace(choice, mode="keyword", k=5, teaching_keywords=False),
                "keyword_at_5":replace(choice, mode="keyword", k=5),
            }
            profiles = {**profiles, **lexical} if args.phase == "holdout" and args.online else lexical
        if args.phase == "performance":
            profiles.update({name:Profile(**values) for name,values in lock["profiles"].items()})
    report = {"manifest":manifest,"phase":args.phase,"results":{},"comparisons":{}}
    if args.phase in {"holdout", "probes"}:
        report["dataset_sha256"] = canonical_text_sha256(HOLDOUT / (
            "cases.jsonl" if args.phase == "holdout" else "probes.jsonl"
        ))
        report["label_statuses"] = sorted({str(c.get("review_status")) for c in cases})
    outcomes = {}
    def evaluate(name, profile):
        if profile in outcomes:
            result = outcomes[profile]
        else:
            repo = ExperimentRepository(session, client, set(chunks), profile, reranker)
            observations = cases
            if args.phase=="performance":
                observations = [cases[i % len(cases)] for i in range(100)]
            result = [measure(repo, c, groups.get(c["case_id"], [])) for c in observations]
            outcomes[profile] = result
        profiles[name] = profile
        report["results"][name] = {"config":asdict(profile), "summary":summarize(result),
            "categories":{cat:summarize([r for r in result if r["category"]==cat])
                          for cat in sorted({r["category"] for r in result})}}
        dump(out / f"{args.phase}-{name}-cases.json", result)
        print(name, report["results"][name]["summary"], flush=True)
        if report["results"][name]["summary"]["errors"] or report["results"][name]["summary"]["rerank_degraded"]:
            raise RuntimeError(f"{name}: source errors or degraded reranking; inspect saved rows")
        return result

    if args.phase == "development":
        evaluate("baseline", baseline)
        def choose(arms):
            for name, prof in arms:
                evaluate(name, prof)
            def priority(item):
                name, prof = item
                metrics = report["results"][name]["summary"]
                return (-metrics["full"], -metrics["recall"], prof.k, metrics["mean_chunks_outside_gold"], metrics["mean_characters"])
            return min(arms, key=priority)[1]
        neighbor = choose([("keep_neighbors",replace(baseline,neighbors=True)), ("baseline",baseline)])
        ordering = choose([("diversity_first",neighbor),("rank_first",replace(neighbor,diversity=False))])
        enriched = replace(ordering,teaching_keywords=True)
        choice = choose([(f"hybrid_k{k}",replace(enriched,k=k)) for k in (3,5,10)])
        for mode in ("vector","keyword"):
            evaluate(mode, replace(choice, mode=mode))
        dump(lock_path, {"manifest":manifest,"chosen":asdict(choice),
                         "profiles":{n:asdict(p) for n,p in profiles.items()}})
    else:
        for name, prof in list(profiles.items()):
            evaluate(name, prof)
        if args.phase != "performance":
            for left,right in (("baseline","selector"),("baseline","hybrid"),("vector","hybrid")):
                if left in profiles and right in profiles:
                    report["comparisons"][f"{left}_to_{right}"] = compare(outcomes[profiles[left]],outcomes[profiles[right]])
            if args.phase == "holdout":
                lexical = [r for r in outcomes[profiles["keyword_at_5"]] if r["category"] in ("term","mixed")]
                report["lexical_hit_at_5"] = {"hits":sum(bool(r["stages"]["keyword"]["covered_groups"]) for r in lexical),
                                               "denominator":len(lexical)}
    dump(out / f"{args.phase}-summary.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["development","regression","performance","holdout","probes"])
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--online", action="store_true", help="use configured paid embedding and reranking providers")
    args=parser.parse_args()
    load_dotenv(ROOT / ".env")
    if os.environ.get("RAG_RETRIEVAL_BACKEND", "pgvector").strip().lower() != "pgvector":
        raise ValueError("The fixed V2 experiment requires the pgvector backend")
    client=build_embedding_client()
    reranker=build_reranker() if args.online else HeuristicReranker()
    url=make_url(os.environ["DATABASE_URL"]).set(host="127.0.0.1",database="rag_acceptance_20261118")
    with ExitStack() as stack:
        for obj in (client,reranker):
            if hasattr(obj,"http_client"):
                stack.callback(obj.http_client.close)
        engine=create_engine(url)
        stack.callback(engine.dispose)
        session=stack.enter_context(Session(engine))
        session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        run(args,session,client,reranker)


if __name__=="__main__":
    main()
