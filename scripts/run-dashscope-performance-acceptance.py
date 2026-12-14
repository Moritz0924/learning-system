"""Measure the real database retrieval path at the planned concurrency levels."""
import concurrent.futures
import json
import math
import os
from pathlib import Path
import sys
import threading
import time

from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'src')]
load_dotenv(root / '.env', override=True)
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from backend.app.domain.rag.retrieval import RetrievalRequest
from backend.app.infrastructure.persistence.repositories import rag_repository
from backend.app.services.embeddings import build_embedding_client
from evals.runner.corpus_seed import EVALUATION_GOAL_ID, EVALUATION_USER_ID

path = root / 'evals/results/acceptance-20261117/postgres-performance.json'
queries = [json.loads(line)['question'] for line in (root / 'evals/datasets/learning_qa_v1.jsonl').read_text(encoding='utf-8').splitlines() if json.loads(line)['split'] == 'development']
engine = create_engine(make_url(os.environ['DATABASE_URL']).set(host='127.0.0.1', database='rag_acceptance_20261118'), pool_pre_ping=True, pool_size=10)
budget_lock = threading.Lock()
reserved = 0.0
rerank_budget = float(os.getenv('RAG_ACCEPTANCE_RERANK_CAP_CNY', '.80'))
original_reranker_factory = rag_repository.build_reranker

def rerank_cost_reserved():
    return reserved

def reserve(request):
    global reserved
    payload = json.loads(request.content)
    query = payload['input']['query']
    documents = payload['input']['documents']
    byte_bound = len(query.encode()) * len(documents) + sum(len(doc.encode()) for doc in documents) + 64 * len(documents)
    with budget_lock:
        quote = byte_bound * .50 / 1_000_000
        if reserved + quote > rerank_budget:
            raise RuntimeError('Rerank budget exhausted')
        reserved += quote

def build_reranker():
    reranker = original_reranker_factory()
    reranker.http_client.event_hooks['request'].append(reserve)
    return reranker

rag_repository.build_reranker = build_reranker

def measure(query):
    with Session(engine) as session:
        client = build_embedding_client()
        started = time.perf_counter()
        try:
            request = RetrievalRequest(query=query, top_k=5, user_id=EVALUATION_USER_ID, goal_id=EVALUATION_GOAL_ID)
            repository = rag_repository.SQLAlchemyRagRepository(session, client)
            result = repository.retrieve_v2(request)
            errors = [item.error_code for item in result.trace.source_attempts if item.status == 'failed']
            return {'elapsed_ms': (time.perf_counter() - started)*1000, 'rerank_ms':result.trace.rerank_elapsed_ms, 'rerank_status': result.trace.rerank_status, 'status': result.status, 'source_errors': errors}
        finally:
            client.http_client.close()

def percentile(rows,key,pct):
    values = sorted(row[key] for row in rows)
    return round(values[math.ceil(len(values)*pct)-1],2)

def main():
    stages = []
    workload = [('cold', 1, 1), ('normal', 1, 100), ('step_1', 1, 5), ('step_5', 5, 15), ('step_10', 10, 20)]
    for stage, workers, count in workload:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            rows = list(pool.map(measure, [queries[i % len(queries)] for i in range(count)]))
        errors = sum(r['rerank_status'] != 'succeeded' or r['status'] == 'failed' or bool(r['source_errors']) for r in rows)
        summary = {'stage': stage, 'workers': workers, 'count': len(rows), 'errors': errors,
                   'p50_ms': percentile(rows, 'elapsed_ms', .50), 'p95_ms': percentile(rows, 'elapsed_ms', .95),
                   'rerank_p95_ms': percentile(rows, 'rerank_ms', .95)}
        stages.append({'metrics': summary, 'requests': rows})
        path.write_text(json.dumps({'rerank_reserve_cny': reserved, 'stages': stages}, indent=2), encoding='utf-8')
        print(summary, flush=True)


if __name__ == '__main__':
    main()
