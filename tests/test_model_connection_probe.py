import json
import logging

import httpx

from tests.conftest import register_user
from tests.fakes.secret_store import InMemorySecretStore


def test_deepseek_chat_probe_can_finish_without_spending_budget_on_thinking(client, monkeypatch):
    """The real 200/length/empty-answer response must not break a healthy connection probe."""
    from backend.app.main import app
    from backend.app.routers.config import get_secret_store
    from backend.app.services.llm_gateway import LLMGatewayClient

    app.dependency_overrides[get_secret_store] = lambda: store
    store = InMemorySecretStore()
    owner = register_user(client, email='connection-probe@example.com')
    model = client.post('/api/config/models', headers=owner['headers'], json={
        'name': 'DeepSeek probe', 'capability': 'chat', 'provider': 'openai_compatible',
        'base_url': 'https://api.deepseek.com', 'model_name': 'deepseek-flash', 'enabled': True,
    }).json()
    path = '/api/config/models/' + model['id']
    assert client.put(path + '/secret', headers=owner['headers'], json={'value': 'private-probe-key'}).status_code == 200

    def provider(request):
        payload = json.loads(request.content)
        truncated = payload.get('thinking') != {'type': 'disabled'} or payload.get('max_tokens', 0) < 2
        assert 'response_format' not in payload  # Chat probes must not require JSON support.
        return httpx.Response(200, json={'choices': [{
            'finish_reason': 'length' if truncated else 'stop',
            'message': {'content': '' if truncated else 'OK', 'reasoning_content': 'hidden' if truncated else ''},
        }]})

    original = LLMGatewayClient.__init__
    def init(self, **kwargs):
        original(self, **kwargs, http_client=httpx.Client(transport=httpx.MockTransport(provider)))
    monkeypatch.setattr(LLMGatewayClient, '__init__', init)
    result = client.post(path + '/test', headers=owner['headers'])
    assert result.json() == {'status': 'success', 'code': None}


def test_incomplete_provider_response_keeps_safe_code_and_failure_log(client, monkeypatch, caplog):
    from backend.app.main import app
    from backend.app.routers.config import get_secret_store
    from backend.app.services.llm_gateway import EvaluationProviderError
    app.dependency_overrides[get_secret_store] = lambda: InMemorySecretStore()
    owner = register_user(client, email='connection-log@example.com')
    model = client.post('/api/config/models', headers=owner['headers'], json={
        'name': 'Incomplete', 'capability': 'chat', 'provider': 'openai_compatible',
        'base_url': 'https://api.deepseek.com', 'model_name': 'deepseek-flash', 'enabled': True,
    }).json()
    class Incomplete:
        def complete(self, **kwargs):
            raise EvaluationProviderError('private-provider-body', error_code='provider_response_incomplete', request_latency_ms=1, total_latency_ms=1, retry_count=0)
    monkeypatch.setattr('backend.app.application.config_service.RuntimeResolver.resolve_profile', lambda *args: Incomplete())
    with caplog.at_level(logging.WARNING, logger='backend.app.application.config_service'):
        result = client.post('/api/config/models/' + model['id'] + '/test', headers=owner['headers'])
    assert result.json() == {'status': 'failed', 'code': 'model_test.provider_response_incomplete'}
    assert 'model_test.provider_response_incomplete' in caplog.text
    assert 'private-provider-body' not in caplog.text
