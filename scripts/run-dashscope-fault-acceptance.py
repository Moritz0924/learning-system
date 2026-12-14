"""Exercise failure paths without modifying any committed application data."""
import json
import os
from pathlib import Path
import sys

import httpx
from dotenv import load_dotenv
from sqlalchemy import create_engine, update
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'src')]
load_dotenv(root / '.env', override=True)
os.environ['RERANK_BACKEND'] = 'heuristic'
from backend.app.infrastructure.persistence.repositories.rag_repository import SQLAlchemyRagRepository
from backend.app.models import DocumentIndexVersion
from backend.app.services.embeddings import build_embedding_client
from evals.runner.corpus_seed import EVALUATION_GOAL_ID, EVALUATION_USER_ID

output = root / 'evals/results/acceptance-20261117/postgres-faults.json'
url = make_url(os.environ['DATABASE_URL']).set(host='127.0.0.1', database='rag_acceptance_20261118')
engine = create_engine(url, connect_args={'connect_timeout': 3})
unavailable_engine = create_engine(url.set(database='rag_acceptance_nonexistent'), connect_args={'connect_timeout': 3})
query = 'RAG 系统为什么需要检索阶段？'
scope = {'user_id': EVALUATION_USER_ID, 'goal_id': EVALUATION_GOAL_ID}
attempts = 0
def embedding_timeout(request):
    global attempts
    attempts += 1
    raise httpx.ReadTimeout('Injected read timeout', request=request)

embedding = build_embedding_client()
embedding.http_client.close()
embedding.http_client = httpx.Client(transport=httpx.MockTransport(embedding_timeout))
with Session(engine) as session:
    repo = SQLAlchemyRagRepository(session, embedding)
    chunks = repo.retrieve(query, **scope)
    timeout = {
        'status': repo.last_retrieval_status,
        'error_code': repo.degraded_reason,
        'chunks_returned': len(chunks),
        'remote_attempts': attempts,
        'source_status': {item.source: item.status for item in repo.last_retrieval_trace.source_attempts},
    }
    assert timeout['status']=='failed' and not chunks and attempts == 1 and timeout['source_status']['vector']=='failed', timeout

with Session(engine) as session:
    session.execute(update(DocumentIndexVersion).where(DocumentIndexVersion.status == 'active').values(status='retired'))
    repo = SQLAlchemyRagRepository(session, embedding)
    chunks = repo.retrieve(query, **scope)
    empty = {'status':repo.last_retrieval_status,'chunks_returned':len(chunks),'additional_embedding_requests':attempts-1}
    assert empty == {'status':'no_context','chunks_returned':0,'additional_embedding_requests':0}, empty
    session.rollback()

with Session(unavailable_engine) as session:
    repo = SQLAlchemyRagRepository(session, embedding)
    chunks = repo.retrieve(query, **scope)
    db = {'status':repo.last_retrieval_status,'error_code':repo.degraded_reason,'chunks_returned':len(chunks)}
    assert db == {'status':'failed','error_code':'retrieval_database_error','chunks_returned':0}, db

output.write_text(json.dumps({'embedding_timeout':timeout,'empty_index_snapshot':empty,'postgres_connection_failure':db},ensure_ascii=False,indent=2),encoding='utf-8')
print('PostgreSQL fault cases passed.')
