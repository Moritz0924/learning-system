from dotenv import load_dotenv
load_dotenv('.env',override=True)
import os,sys,json,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(pathlib.Path('src').resolve()))
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from backend.app.services.embeddings import build_embedding_client
from backend.app.infrastructure.persistence.repositories.rag_repository import SQLAlchemyRagRepository
from backend.app.domain.rag.retrieval import RetrievalRequest
from evals.runner.corpus_seed import seed_evaluation_corpus,EVALUATION_USER_ID,EVALUATION_GOAL_ID
from evals.runner.gold_chunk_map import build_corpus_chunks,build_gold_chunk_map
p=pathlib.Path('evals/results/acceptance-20261117');_,by=build_corpus_chunks(pathlib.Path('evals/corpus/learning_qa_v1'))
chunks=[c for rows in by.values() for c in rows];cases=[json.loads(s) for s in pathlib.Path('evals/datasets/learning_qa_v1.jsonl').read_text(encoding='utf-8').splitlines()]
v=json.loads((p/'real-small-corpus/vectors.json').read_text());cache={text:vector for text,vector in zip([c.content for c in chunks]+[c['question'] for c in cases],v)}
client=build_embedding_client();client.embed=lambda s:cache[s]
url=make_url(os.environ['DATABASE_URL']).set(host='127.0.0.1',database='rag_acceptance_20261118')
gold=build_gold_chunk_map(pathlib.Path('evals/datasets/learning_qa_v1.jsonl'),corpus_dir=pathlib.Path('evals/corpus/learning_qa_v1'))
out=p/'postgres';out.mkdir(exist_ok=True)
with Session(create_engine(url)) as session:
 result=seed_evaluation_corpus(session,corpus_dir=pathlib.Path('evals/corpus/learning_qa_v1'),embedding_client=client,reset=False)
 print(result,flush=True)
 repo=SQLAlchemyRagRepository(session,client)
 for case in cases:
  dest=out/(case['case_id']+'.json')
  if dest.exists():continue
  result=repo.retrieve_v2(RetrievalRequest(query=case['question'],top_k=5,user_id=EVALUATION_USER_ID,goal_id=EVALUATION_GOAL_ID))
  ids={c.chunk_id for c in result.selected_candidates}
  groups=gold.cases[case['case_id']].evidence_groups if case['is_answerable'] else []
  row={'case_id':case['case_id'],'split':case['split'],'answerable':case['is_answerable'],'evidence_recall_at_5':sum(bool(ids & g.acceptable_chunk_ids) for g in groups)/len(groups) if groups else None,'result':result.model_dump(mode='json')}
  dest.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8');print(case['case_id'],result.trace.rerank_status,flush=True)
 from backend.app.models import Document
 private_doc=session.get(Document,'eval-doc-rag-001')
 private_doc.corpus_type='user_upload';private_doc.owner_user_id=EVALUATION_USER_ID;private_doc.goal_id=EVALUATION_GOAL_ID
 session.flush()
 isolation={}
 for name,user,goal in [('owner',EVALUATION_USER_ID,EVALUATION_GOAL_ID),('foreign_user','acceptance-foreign-user',EVALUATION_GOAL_ID),('foreign_goal',EVALUATION_USER_ID,'acceptance-foreign-goal')]:
  result=repo.retrieve_v2(RetrievalRequest(query=cases[0]['question'],top_k=5,user_id=user,goal_id=goal))
  isolation[name+'_private_document_visible']=any(c.document_id==private_doc.id for c in result.selected_candidates)
 assert isolation=={'owner_private_document_visible':True,'foreign_user_private_document_visible':False,'foreign_goal_private_document_visible':False},isolation
 session.rollback()
 (out/'isolation.json').write_text(json.dumps(isolation));print('Isolation',isolation,flush=True)
