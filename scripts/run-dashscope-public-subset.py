"""Budget-bounded public retrieval subset, cached remote vectors."""
import sys,os,json,pathlib,time
import httpx
root=pathlib.Path(__file__).resolve().parents[1];sys.path[:0]=[str(root),str(root/'src')]
from dotenv import load_dotenv
load_dotenv(root/'.env',override=True)
from backend.app.services.embeddings import build_embedding_client
p=root/'evals/results/acceptance-20261117/public-data';data=json.loads((p/'subset-500.json').read_text(encoding='utf-8'));rows=data['documents']+data['queries']
if data['embedding_cost_upper_cny_at_0125_per_million']>1.2:raise RuntimeError('public subset budget reserve exceeded')
cache=p/'vectors';cache.mkdir(exist_ok=True)
def batch(start):
 dest=cache/(str(start)+'.json')
 if dest.exists():return start
 client=build_embedding_client()
 try:
  for attempt in range(4):
   try:
    vs=client.embed_batch([r['text'] for r in rows[start:start+20]])
    break
   except Exception as exc:
    response=getattr(exc.__cause__,'response',None)
    transient = isinstance(exc.__cause__, httpx.TransportError) or (
        response is not None and (response.status_code == 429 or response.status_code >= 500)
    )
    if not transient or attempt==3:raise
    time.sleep([10,30,60][attempt])
 finally:client.http_client.close()
 dest.write_text(json.dumps(vs));return start
for start in range(0,len(rows),20):
 existed=(cache/(str(start)+'.json')).exists()
 batch(start);print('batch',start,flush=True)
 if not existed:time.sleep(2)
import numpy as np
vectors=np.array([v for start in range(0,len(rows),20) for v in json.loads((cache/(str(start)+'.json')).read_text())],dtype=np.float32)
vectors/=np.linalg.norm(vectors,axis=1,keepdims=True)
n=len(data['documents']);scores=vectors[n:]@vectors[:n].T;results=[]
for q,sc in zip(data['queries'],scores):
 order=np.argsort(-sc)[:10];ids=[data['documents'][i]['id'] for i in order];gold=set(data['qrels'][q['id']]);results.append({'qid':q['id'],'ranked_ids':ids,'gold_count':len(gold),'recall':{str(k):len(set(ids[:k])&gold)/len(gold) for k in [1,3,5,10]}})
summary={'scope':'500 queries, positive union + 1000 random negatives; not full benchmark','query_count':len(results),'document_count':n,'embedding_model':os.environ['EMBEDDING_MODEL'],'rerank':'not run','recall':{str(k):sum(r['recall'][str(k)] for r in results)/len(results) for k in [1,3,5,10]},'embedding_cost_upper_cny':data['embedding_cost_upper_cny_at_0125_per_million']}
(p/'retrieval-results.json').write_text(json.dumps(results));(p/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary),flush=True)
