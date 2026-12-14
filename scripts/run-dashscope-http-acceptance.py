"""Exercise the application HTTP routes with an isolated PostgreSQL database."""
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from uuid import uuid4
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'src')]
load_dotenv(root / '.env', override=True)
output = root / 'evals/results/acceptance-20261117'
os.environ.update(
    DATABASE_URL=make_url(os.environ['DATABASE_URL']).set(host='127.0.0.1',database='rag_acceptance_20261118').render_as_string(hide_password=False),
    TUTOR_CHECKPOINT_DATABASE_URL='',
    APP_ENV='development',
    AUTH_PUBLIC_REGISTRATION_ENABLED='true',
    AUTH_REQUIRE_ORIGIN_CHECK='false',
    DOCUMENT_PROCESSING_MODE='inline',
    DOCUMENT_OBJECT_STORAGE_BACKEND='local',
    DOCUMENT_OBJECT_STORAGE_LOCAL_DIR=str(output / 'http-document-storage'),
    LLM_MAX_RETRIES='0',
    FEATURE_AGENT_TOOL_LOOP_V1='false',
)
from fastapi.testclient import TestClient
import httpx
from backend.app.main import app
from backend.app.services.llm_gateway import LLMGatewayClient

# Bound real model calls from this test harness. All database, retrieval,
# authentication, secret storage and generation calls use their real implementations.
original_init = LLMGatewayClient.__init__
call_limit = 4
calls = 0
phase = sys.argv[1]
def cap(request):
    global calls
    if request.url.host != 'api.deepseek.com':
        raise RuntimeError('Unbudgeted generation provider')
    payload = json.loads(request.content)
    if calls >= call_limit or len(request.content) > 20_000:
        raise RuntimeError('HTTP acceptance generation budget exhausted')
    calls += 1
    if phase == 'llm-timeout':
        raise httpx.ReadTimeout('Injected read timeout', request=request)
    payload['max_tokens'] = 1024
    payload['thinking'] = {'type': 'disabled'}
    body = json.dumps(payload,ensure_ascii=False).encode()
    request.stream = httpx.ByteStream(body)
    request._content = body
    request.headers['content-length'] = str(len(body))
def init(self,*args,**kwargs):
    original_init(self,*args,**kwargs)
    self.http_client.event_hooks['request'].append(cap)
    def observe(response):
        if response.is_error:
            response.read()
            try:
                body=response.json()
                error=body.get('error',{})
                print('Provider status',response.status_code,'type',error.get('type'),'code',error.get('code'),flush=True)
            except ValueError:
                print('Provider status',response.status_code,flush=True)
    self.http_client.event_hooks['response'].append(observe)
LLMGatewayClient.__init__ = init

state_path = output / 'http-acceptance-state.json'
status_path = output / ('http-acceptance-' + phase + '.json')
evidence = {}
async def timed_app(scope, receive, send):
    if scope['type'] != 'http' or scope['path'] != '/api/tutor/chat/stream':
        return await app(scope, receive, send)
    started = perf_counter()
    async def observe(message):
        if message['type'] == 'http.response.body' and b'event: teacher.delta' in message.get('body', b''):
            evidence.setdefault('first_teacher_delta_ms', (perf_counter() - started) * 1000)
        await send(message)
    await app(scope, receive, observe)
def take(response, label, code):
    evidence[label] = response.status_code
    status_path.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    if response.status_code != code:
        detail = response.json().get('detail') if response.headers.get('content-type','').startswith('application/json') else None
        raise RuntimeError(f'{label}: HTTP {response.status_code} {detail!r}')
    return response.json()

password = 'Temporary RAG acceptance passphrase 2026'
with TestClient(timed_app, raise_server_exceptions=False) as client:
    def authenticate(email, *, register):
        payload = {'email':email,'password':password}
        if register:
            payload['display_name']='RAG Acceptance'
        endpoint='register' if register else 'login'
        token=take(client.post('/api/auth/'+endpoint,json=payload),endpoint,201 if register else 200)['access_token']
        return {'Authorization':'Bearer '+token}
    if phase=='upload':
        email=f'regression-{uuid4().hex}@example.com'
        owner=authenticate(email,register=True)
        foreign=authenticate(f'regression-{uuid4().hex}@example.com',register=True)
        for capability in ['embedding','chat']:
            is_embedding=capability=='embedding'
            prefix='EMBEDDING' if is_embedding else 'LLM'
            fields={'name':'Acceptance '+capability,'capability':capability,'base_url':os.environ[prefix+'_BASE_URL'],'model_name':os.environ[prefix+'_MODEL']}
            if is_embedding:
                fields['dimensions']=int(os.environ['EMBEDDING_DIMENSIONS'])
            profile=take(client.post('/api/config/models',headers=owner,json=fields),capability+'_profile',201)
            model_id=profile['id']
            take(client.put(f'/api/config/models/{model_id}/secret',headers=owner,json={'value':os.environ[prefix+'_API_KEY']}),capability+'_secret',200)
            take(client.put('/api/config/bindings/'+capability,headers=owner,json={'model_profile_id':model_id}),capability+'_binding',200)
        goal=take(client.post('/api/goals',headers=owner,json={'title':'RAG HTTP acceptance','target_outcome':'读取测试资料','deadline':'2027-01-01','weekly_hours_target':2}),'goal',201)['goal_id']
        thread=take(client.post('/api/tutor/conversations',headers=owner,json={'goal_id':goal}),'conversation',201)['thread_id']
        marker='蓝海风铃 7294'
        text=f'# 项目海蓝验收说明\n\n海蓝验收项目的唯一核对口令是「{marker}」。该口令只用于本次验收。'
        doc=take(client.post('/api/documents',headers=owner,data={'goal_id':goal},files={'file':('ocean-acceptance.md',text.encode(),'text/markdown')}),'upload',201)
        doc_id=doc['id']
        evidence['upload_state']=doc.get('parse_status')
        take(client.get('/api/documents/'+doc_id,headers=foreign),'foreign_document_status',404)
        state={'email':email,'goal':goal,'thread':thread,'marker':marker,'doc_id':doc_id}
        state_path.write_text(json.dumps(state,ensure_ascii=False),encoding='utf-8')
    else:
        state=json.loads(state_path.read_text(encoding='utf-8'))
        owner=authenticate(state['email'],register=False)
    document=take(client.get('/api/documents/'+state['doc_id'],headers=owner),'owner_document_status',200)
    evidence['document_parse_status']=document.get('parse_status')
    if phase == 'scope':
        from backend.app.db import SessionLocal
        from backend.app.models import Document
        from backend.app.domain.rag.retrieval import RetrievalRequest
        from backend.app.infrastructure.persistence.repositories.rag_repository import SQLAlchemyRagRepository
        from backend.app.services.embeddings import build_embedding_client

        old_goal=state['goal']
        new_goal=take(client.post('/api/goals',headers=owner,json={
            'title':'RAG document scope update','target_outcome':'Document goal visibility',
            'deadline':'2027-01-01','weekly_hours_target':2,
        }),'new_goal',201)['goal_id']
        take(client.put('/api/documents/'+state['doc_id']+'/goal',headers=owner,json={'goal_id':new_goal}),'move_document',200)
        try:
            with SessionLocal() as session:
                owner_id=session.get(Document,state['doc_id']).owner_user_id
                repo=SQLAlchemyRagRepository(session,build_embedding_client(),allowed_document_ids={state['doc_id']})
                for label,goal in [('old',old_goal),('new',new_goal)]:
                    result=repo.retrieve_v2(RetrievalRequest(query='海蓝验收项目唯一核对口令',top_k=5,user_id=owner_id,goal_id=goal))
                    evidence[label+'_goal_has_document']=any(c.document_id==state['doc_id'] for c in result.selected_candidates)
        finally:
            take(client.put('/api/documents/'+state['doc_id']+'/goal',headers=owner,json={'goal_id':old_goal}),'restore_test_document',200)
        assert evidence['old_goal_has_document'] is False and evidence['new_goal_has_document'] is True,evidence
        print('scope passed',flush=True)
        sys.exit(0)
    payload={'goal_id':state['goal'],'thread_id':state['thread'],'message':'请根据上传资料回答，海蓝验收项目的唯一核对口令是什么？请引用资料。','locale':'zh-CN'}
    if phase == 'llm-timeout':
        response = client.post('/api/tutor/chat', headers=owner, json=payload)
        detail = take(response, 'tutor_chat', 503)['detail']
        evidence['error_code'] = detail['code']
        evidence['model_attempts'] = calls
        status_path.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
        assert detail['code'] == 'runtime.provider_call_failed' and calls == 1, evidence
        print('llm-timeout passed',flush=True)
        sys.exit(0)
    if phase == 'stream':
        started=perf_counter()
        response=client.post('/api/tutor/chat/stream',headers=owner,json=payload)
        evidence['stream_http_status']=response.status_code
        evidence['stream_elapsed_ms']=(perf_counter()-started)*1000
        evidence['stream_contains_marker']=state['marker'] in response.text
        evidence['stream_events']=[line[7:] for line in response.text.splitlines() if line.startswith('event: ')]
        completed = [json.loads(line[6:])['result'] for block in response.text.split('\n\n')
                     if block.startswith('event: run.completed')
                     for line in block.splitlines() if line.startswith('data: ')]
        evidence['stream_citations'] = [c for result in completed for c in result['citations']]
        evidence['stream_references_document'] = any(
            c.get('source_title') == 'ocean-acceptance.md' or c.get('title') == 'ocean-acceptance.md'
            for c in evidence['stream_citations']
        )
        evidence['llm_calls']=calls
        status_path.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
        assert response.status_code==200 and evidence['stream_contains_marker'] and evidence['stream_references_document'] and 'first_teacher_delta_ms' in evidence,evidence
        print('stream passed',flush=True)
        sys.exit(0)
    result=take(client.post('/api/tutor/chat',headers=owner,json=payload),'tutor_chat',200)
    evidence['answer_contains_marker']=state['marker'] in result.get('final_answer','')
    citations=result.get('citations',[])
    evidence['citations']=citations
    evidence['expected_document_cited']=any(c.get('document_id')==state['doc_id'] or 'ocean-acceptance' in json.dumps(c,ensure_ascii=False) for c in citations)
    evidence['llm_calls']=calls
status_path.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
assert evidence['document_parse_status']=='success' and evidence['answer_contains_marker'] and evidence['expected_document_cited'],evidence
print(phase,'passed',flush=True)
