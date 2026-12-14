"""Small-corpus real-provider retrieval acceptance; no production DB writes."""
import json, math, os, sys, time
from dataclasses import dataclass, replace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dotenv import load_dotenv
load_dotenv('.env',override=True)
from backend.app.services.embeddings import build_embedding_client
from backend.app.services.dashscope import DashScopeReranker
from evals.runner.gold_chunk_map import build_corpus_chunks,build_gold_chunk_map
from types import SimpleNamespace

@dataclass
class Candidate:
    chunk_id: str
    content: str
    rerank_score: float=0
    reranked_rank: int=0
    def model_copy(self,*,update):return replace(self,**update)

p=Path('evals/results/acceptance-20261117/real-small-corpus');p.mkdir(exist_ok=True)
_, by_doc=build_corpus_chunks(Path('evals/corpus/learning_qa_v1'))
chunks=[c for rows in by_doc.values() for c in rows]
cases=[json.loads(s) for s in Path('evals/datasets/learning_qa_v1.jsonl').read_text(encoding='utf-8').splitlines()]
gold=build_gold_chunk_map(Path('evals/datasets/learning_qa_v1.jsonl'),corpus_dir=Path('evals/corpus/learning_qa_v1'))
client=build_embedding_client()
texts=[c.content for c in chunks]+[c['question'] for c in cases]
# Reserve at most CNY 1 for this small run using a conservative character bound.
char_bound=sum(map(len,texts))+sum(len(c['question'])*min(10,len(chunks))+sum(len(x.content) for x in chunks) for c in cases)
if char_bound * 3 > 1_000_000:raise RuntimeError('small-run budget reserve exceeded')
cache=p/'vectors.json'
if cache.exists():vectors=json.loads(cache.read_text())
else:
 vectors=client.embed_batch(texts);cache.write_text(json.dumps(vectors))
def cos(a,b):return sum(x*y for x,y in zip(a,b))/(math.sqrt(sum(x*x for x in a))*math.sqrt(sum(y*y for y in b)))
reranker=DashScopeReranker(base_url=os.getenv('RERANK_BASE_URL') or os.environ['VISION_EMBEDDING_BASE_URL'],api_key=os.getenv('RERANK_API_KEY') or os.environ['EMBEDDING_API_KEY'])
rows=[]
for qi,case in enumerate(cases):
 out=p/(case['case_id']+'.json')
 if out.exists():
  previous=json.loads(out.read_text())
  if previous['status']=='ok':rows.append(previous);continue
  out.with_suffix('.previous.json').write_text(out.read_text(),encoding='utf-8')
 started=time.perf_counter();ranked=sorted(range(len(chunks)),key=lambda i:-cos(vectors[len(chunks)+qi],vectors[i]))
 candidates=tuple(Candidate(chunks[i].chunk_id,chunks[i].content) for i in ranked[:10])
 try:
  reordered=reranker.rerank(SimpleNamespace(query=case['question']),candidates,timeout_ms=15000)
  ids=[c.chunk_id for c in reordered]
  groups=gold.cases[case['case_id']].evidence_groups if case['is_answerable'] else []
  scores={}
  if case['is_answerable']:
   for k in [1,3,5,10]:
    hit=sum(bool(set(ids[:k])&g.acceptable_chunk_ids) for g in groups)
    scores[str(k)]={'evidence_recall':hit/len(groups) if groups else 0,'all_evidence_hit':int(bool(groups) and hit==len(groups))}
  row={'case_id':case['case_id'],'split':case['split'],'category':case['category'],'answerable':case['is_answerable'],'status':'ok','dense_ids':[chunks[i].chunk_id for i in ranked],'reranked_ids':ids,'metrics':scores,'latency_ms':(time.perf_counter()-started)*1000}
 except Exception as e:row={'case_id':case['case_id'],'split':case['split'],'answerable':case['is_answerable'],'status':'failed','error':type(e).__name__,
  'metrics':{str(k):{'evidence_recall':0,'all_evidence_hit':0} for k in [1,3,5,10]}}
 out.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8');rows.append(row);print(case['case_id'],row['status'],flush=True)
summary={'scope':'real remote embedding + cosine retrieval + remote rerank; no PostgreSQL/user E2E','embedding_model':client.model,'embedding_dimensions':client.dimensions,'rerank_model':reranker.model,'corpus_chunks':len(chunks),'budget_character_bound':char_bound,'failed':sum(r['status']!='ok' for r in rows)}
for split in ['development','test']:
 selected=[r for r in rows if r['split']==split and r.get('answerable')]
 summary[split]={'answerable_count':len(selected),**{f'evidence_recall_at_{k}':sum(r['metrics'][str(k)]['evidence_recall'] for r in selected)/len(selected) for k in [1,3,5,10]}}
 summary[split]['all_evidence_hit_at_5']=sum(r['metrics']['5']['all_evidence_hit'] for r in selected)/len(selected)
(p/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=False),flush=True)
