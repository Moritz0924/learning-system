"""Compare production retrieval settings on the fixed development split."""
import concurrent.futures
import json
import os
from pathlib import Path
import runpy
import statistics

root = Path(__file__).resolve().parents[1]
os.environ['RAG_ACCEPTANCE_RERANK_CAP_CNY'] = '.25'
namespace = runpy.run_path(str(root / 'scripts/run-dashscope-performance-acceptance.py'))
from sqlalchemy.orm import Session
from evals.runner.gold_chunk_map_v2 import build_gold_chunk_map_v2
from evals.runner.gold_chunk_map import build_corpus_chunks
from backend.app.domain.rag.retrieval import RetrievalRequest

output = root / 'evals/results/acceptance-20261117'
corpus, dataset = root / 'evals/corpus/learning_qa_v1', root / 'evals/datasets/learning_qa_v1.jsonl'
cases = [json.loads(row) for row in dataset.read_text(encoding='utf-8').splitlines()]
vectors = json.loads((output / 'real-small-corpus/vectors.json').read_text())
_, docs = build_corpus_chunks(corpus)
cached = {r['question']: v for r, v in zip(cases, vectors[sum(map(len,docs.values())):])}
config_client = namespace['build_embedding_client']()
gold = build_gold_chunk_map_v2(dataset, corpus_dir=corpus, embedding_client=config_client)
config_client.http_client.close()
scope = {'user_id':namespace['EVALUATION_USER_ID'],'goal_id':namespace['EVALUATION_GOAL_ID']}

def measure(item):
    case,k = item
    query=case['question']
    embedding=namespace['build_embedding_client']()
    embedding.embed=lambda _query:cached[query]
    try:
        with Session(namespace['engine']) as session:
            repo=namespace['rag_repository'].SQLAlchemyRagRepository(session,embedding)
            from time import perf_counter
            started=perf_counter()
            result=repo.retrieve_v2(RetrievalRequest(query=query,top_k=k,**scope))
            ids=[c.chunk_id for c in result.selected_candidates[:k]]
            groups=gold.cases[case['case_id']].evidence_groups if case['is_answerable'] else []
            matched=sum(bool(set(ids)&group.acceptable_chunk_ids) for group in groups)
            degraded=result.trace.rerank_status!='succeeded' or any(s.status=='failed' for s in result.trace.source_attempts)
            return {'case_id':case['case_id'],'category':case['category'],'k':k,'answerable':case['is_answerable'],
                    'evidence_recall':(0 if degraded else matched/len(groups)) if groups else None,
                    'all_evidence_hit':int(not degraded and matched==len(groups)) if groups else None,
                    'candidate_ids':[c.chunk_id for c in result.reranked_candidates],
                    'selected_ids':ids,'degraded':degraded,'elapsed_ms':(perf_counter()-started)*1000}
    finally:
        embedding.http_client.close()

jobs=[(c,k) for k in [1,3,5,10] for c in cases if c['split']=='development']
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    results=[]
    for row in pool.map(measure,jobs):
        results.append(row)
        print(row['k'],row['case_id'],row['degraded'],flush=True)
summary={}
for k in [1,3,5,10]:
    rows=[r for r in results if r['k']==k]
    relevant=[r for r in rows if r['answerable']]
    summary[k]={'n':len(rows),'answerable':len(relevant),'recall':statistics.mean(r['evidence_recall'] for r in relevant),
                'all_evidence_hit':statistics.mean(r['all_evidence_hit'] for r in relevant),
                'mean_context_chunks':statistics.mean(len(r['selected_ids']) for r in rows),
                'p95_ms':round(sorted(r['elapsed_ms'] for r in rows)[22],2),'degraded':sum(r['degraded'] for r in rows)}
(output/'postgres-k-sweep.json').write_text(json.dumps({'summary':summary,'rerank_reserve_cny':namespace['rerank_cost_reserved'](),'results':results},indent=2))
print(json.dumps(summary),flush=True)
