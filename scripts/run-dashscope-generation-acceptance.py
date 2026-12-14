from dotenv import load_dotenv
load_dotenv('.env',override=True)
import json, os, sys
from pathlib import Path
sys.path[:0]=[str(Path.cwd()),str(Path('src').resolve())]
from urllib.parse import urlsplit
from sqlalchemy.engine import make_url
from evals.runner import cli
from backend.app.services.llm_gateway import LLMGatewayClient, EvaluationProviderError

db=make_url(os.environ['DATABASE_URL']).set(host='127.0.0.1',database='rag_acceptance_20261118')
os.environ['EVALUATION_DATABASE_URL']=db.render_as_string(hide_password=False)
os.environ['EVALUATION_ALLOW_SHARED_DATABASE']='false'
os.environ['LLM_MAX_RETRIES']='0'
for key in ('JUDGE_LLM_BASE_URL','JUDGE_LLM_API_KEY','JUDGE_LLM_MODEL'):
    os.environ.pop(key,None)
if urlsplit(os.environ['LLM_BASE_URL']).hostname != 'api.deepseek.com' or os.environ['LLM_MODEL'] not in ('deepseek-flash','deepseek-v4-flash'):
    sys.exit('Configured LLM cannot be evaluated using the verified DeepSeek Flash pricing cap.')
if not os.getenv('LLM_API_KEY'):
    sys.exit('Missing LLM_API_KEY')

spent=0.0
requests=0
ledger=Path('evals/results/acceptance-20261117/generation-budget.jsonl')
def guard(request):
    global spent, requests
    payload=json.loads(request.content)
    messages=payload.get('messages',[])
    byte_bound=len(json.dumps(messages,ensure_ascii=False).encode())+512
    maximum=payload.get('max_tokens')
    if type(maximum) is not int or maximum>1024:
        raise EvaluationProviderError('Budget guard: missing bounded max_tokens',error_code='missing_token_cap',request_latency_ms=0,total_latency_ms=0,retry_count=0)
    reserve=(byte_bound*.30+maximum*1.20)/1e6*8
    if spent+reserve>2.50:
        raise EvaluationProviderError('Budget guard: planned generation allocation exhausted',error_code='evaluation_budget_limit',request_latency_ms=0,total_latency_ms=0,retry_count=0)
    spent+=reserve
    requests+=1
    with ledger.open('a',encoding='utf-8') as f:
        f.write(json.dumps({'request':requests,'input_byte_bound':byte_bound,'output_token_bound':maximum,'cumulative_cny_reserved':spent})+'\n')
def gateway(*args,**kwargs):
    client=LLMGatewayClient(*args,**kwargs)
    client.http_client.event_hooks['request'].append(guard)
    return client
cli.LLMGatewayClient=gateway
corpus='evals/corpus/learning_qa_v1'
dataset='evals/datasets/learning_qa_v1.jsonl'
if not ledger.exists():
    if cli.seed_v2_main(['--corpus',corpus,'--dataset',dataset,'--allow-remote']):
        sys.exit('Evaluation seed failed')
else:
    with ledger.open(encoding='utf-8') as f:
        latest=json.loads(list(f)[-1])
    spent=latest['cumulative_cny_reserved']
    requests=latest['request']
for variant,file in [('baseline','tutor_baseline_v1.txt'),('candidate','tutor_candidate_v2.txt')]:
    output=Path('evals/results/acceptance-20261117')/('generation-'+variant)
    if list(output.glob('*/summary.json')):
        continue
    args=['--dataset',dataset,'--index-schema','v2','--split','test','--repeat','3','--max-output-tokens','1024','--prompt','evals/prompts/'+file,'--output-dir',str(output),'--allow-remote']
    print('Starting',variant,flush=True)
    status=cli.run_evaluation_main(args)
    print('Finished',variant,'status',status,'requests',requests,'CNY reserved',round(spent,5),flush=True)
    if status:
        sys.exit(status)
