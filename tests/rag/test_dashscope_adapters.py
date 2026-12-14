import json

import httpx
import pytest

from backend.app.services.embeddings import EmbeddingUnavailable, OpenAICompatibleEmbeddingClient


@pytest.mark.parametrize('index_key', ['text_index', 'index'])
def test_native_text_embedding_orders_and_validates_vectors(index_key):
    def respond(request):
        assert request.url.path == '/api/v1/services/embeddings/text-embedding/text-embedding'
        body = json.loads(request.content)
        assert body['input'] == {'texts': ['a', 'b']}
        assert body['parameters']['dimension'] == 2
        return httpx.Response(200, json={'output': {'embeddings': [
            {index_key: 1, 'embedding': [3, 4]}, {index_key: 0, 'embedding': [1, 2]}]}})
    client = OpenAICompatibleEmbeddingClient(base_url='https://example.test/compatible-mode/v1', api_key='test',
        model='qwen3.7-text-embedding-flash', dimensions=2, http_client=httpx.Client(transport=httpx.MockTransport(respond)))
    assert client.embed_batch(['a', 'b']) == [[1, 2], [3, 4]]


def test_native_embedding_rejects_missing_vector():
    client = OpenAICompatibleEmbeddingClient(base_url='https://example.test/api/v1', api_key='test',
        model='qwen3.7-text-embedding-flash', dimensions=2,
        http_client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={'output': {'embeddings': []}}))))
    with pytest.raises(EmbeddingUnavailable):
        client.embed('a')


def test_multimodal_embedding_accepts_contents():
    from backend.app.services.dashscope import DashScopeEmbeddingClient
    def respond(request):
        assert request.url.path.endswith('/multimodal-embedding/multimodal-embedding')
        assert json.loads(request.content)['input']['contents'] == [{'text': 'caption'}, {'image': 'https://example.test/image.png'}]
        return httpx.Response(200, json={'output': {'embeddings': [
            {'index': 0, 'embedding': [1, 2]}, {'index': 1, 'embedding': [3, 4]}]}})
    client = DashScopeEmbeddingClient(base_url='https://example.test/api/v1', api_key='test', model='tongyi-embedding-vision-flash',
        dimensions=2, http_client=httpx.Client(transport=httpx.MockTransport(respond)))
    assert client.embed_contents([{'text': 'caption'}, {'image': 'https://example.test/image.png'}]) == [[1, 2], [3, 4]]


def test_reranker_orders_all_candidates_and_rejects_duplicate_indices():
    from backend.app.services.dashscope import DashScopeReranker
    from types import SimpleNamespace
    class Candidate:
        content = 'document'
        def model_copy(self, *, update):
            return update
    def respond(request):
        assert request.url.path.endswith('/rerank/text-rerank/text-rerank')
        return httpx.Response(200, json={'output': {'results': [{'index': 1, 'relevance_score': .9}, {'index': 0, 'relevance_score': .2}]}})
    client = DashScopeReranker(base_url='https://example.test/api/v1', api_key='test', model='qwen3.7-text-rerank',
        http_client=httpx.Client(transport=httpx.MockTransport(respond)))
    assert client.rerank(SimpleNamespace(query='q'), (Candidate(), Candidate()), timeout_ms=1000)[0]['rerank_score'] == .9
    client.http_client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={
        'output': {'results': [{'index': 0, 'relevance_score': .5}, {'index': 0, 'relevance_score': .1}]}})))
    with pytest.raises(ValueError):
        client.rerank(SimpleNamespace(query='q'), (Candidate(), Candidate()), timeout_ms=1000)


def test_rerank_timeout_is_reported_as_timeout():
    from backend.app.services.dashscope import DashScopeReranker
    from backend.app.domain.rag.retrieval.ports import RerankerTimeoutError
    from types import SimpleNamespace
    def timeout(request):
        raise httpx.ReadTimeout('timeout', request=request)
    client = DashScopeReranker(base_url='https://example.test/api/v1', api_key='test',
        http_client=httpx.Client(transport=httpx.MockTransport(timeout)))
    with pytest.raises(RerankerTimeoutError):
        client.rerank(SimpleNamespace(query='q'), (SimpleNamespace(content='doc'),), timeout_ms=1000)
