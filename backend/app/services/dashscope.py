"""DashScope native embedding and reranking protocol adapters."""
from __future__ import annotations

import math
import os
from time import perf_counter
from urllib.parse import urlsplit, urlunsplit

import httpx

from backend.app.domain.rag.retrieval.ports import RerankerTimeoutError
from backend.app.services.provider_urls import should_trust_http_environment


def native_url(base_url: str, service: str) -> str:
    parts = urlsplit(base_url)
    path = parts.path.rstrip('/')
    for suffix in ('/compatible-mode/v1', '/compatible-api/v1'):
        if path.endswith(suffix):
            path = path[:-len(suffix)] + '/api/v1'
            break
    if not path.endswith('/api/v1'):
        raise ValueError('DashScope base URL must end in /api/v1 or a compatible v1 path')
    return urlunsplit((parts.scheme, parts.netloc, path + '/services/' + service, parts.query, ''))


class DashScopeEmbeddingClient:
    mode = 'dashscope'

    def __init__(self, *, base_url, api_key, model, dimensions, http_client=None):
        self.base_url, self.api_key, self.model, self.dimensions = base_url, api_key, model, dimensions
        self.http_client = http_client or httpx.Client(timeout=30, trust_env=should_trust_http_environment())
        self.provider_identity = 'dashscope:' + base_url.rstrip('/')

    def embed(self, text):
        return self.embed_batch([text])[0]

    def embed_batch(self, texts):
        if self.model.startswith('tongyi-embedding-vision'):
            return self.embed_contents([{'text': text} for text in texts])
        return self._embed(texts, multimodal=False)

    def embed_contents(self, contents):
        """Embed independent text/image/video inputs in the model's shared space."""
        return self._embed(contents, multimodal=True)

    def _embed(self, inputs, *, multimodal):
        from backend.app.services.embeddings import EmbeddingUnavailable
        if not inputs:
            return []
        if not self.api_key:
            raise EmbeddingUnavailable('DashScope embedding API key is required')
        vectors = []
        # The selected unversioned vision-flash model embeds inputs independently.
        size = 20
        for start in range(0, len(inputs), size):
            batch = inputs[start:start + size]
            service = ('embeddings/multimodal-embedding/multimodal-embedding' if multimodal
                       else 'embeddings/text-embedding/text-embedding')
            payload = {'model': self.model, 'input': {'contents' if multimodal else 'texts': batch},
                       'parameters': {'dimension': self.dimensions}}
            try:
                response = self.http_client.post(native_url(self.base_url, service),
                    headers={'Authorization': f'Bearer {self.api_key}'}, json=payload)
                response.raise_for_status()
                rows = response.json()['output']['embeddings']
                index_key = 'text_index' if rows and 'text_index' in rows[0] else 'index'
                if len(rows) != len(batch):
                    raise ValueError('embedding count mismatch')
                indices = [row[index_key] for row in rows]
                if sorted(indices) != list(range(len(batch))):
                    raise ValueError('embedding indices mismatch')
                for row in sorted(rows, key=lambda row: row[index_key]):
                    vector = [float(v) for v in row['embedding']]
                    if len(vector) != self.dimensions or not all(math.isfinite(v) for v in vector):
                        raise ValueError('invalid embedding dimensions or values')
                    vectors.append(vector)
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                raise EmbeddingUnavailable('DashScope embedding failed') from exc
        return vectors


class DashScopeReranker:
    def __init__(self, *, base_url, api_key, model='qwen3.7-text-rerank', http_client=None):
        self.base_url, self.api_key, self.model = base_url, api_key, model
        self.http_client = http_client or httpx.Client(trust_env=should_trust_http_environment())

    def rerank(self, request, candidates, *, timeout_ms):
        if not candidates:
            return ()
        if not self.api_key:
            raise ValueError('DashScope rerank API key is required')
        started = perf_counter()
        try:
            response = self.http_client.post(native_url(self.base_url, 'rerank/text-rerank/text-rerank'),
                headers={'Authorization': f'Bearer {self.api_key}'},
                json={'model': self.model, 'input': {'query': request.query,
                    'documents': [c.content for c in candidates]}, 'parameters': {'top_n': len(candidates)}},
                timeout=timeout_ms / 1000)
            response.raise_for_status()
            rows = response.json()['output']['results']
            if sorted(row['index'] for row in rows) != list(range(len(candidates))):
                raise ValueError('reranker must return each candidate once')
            ranked = []
            for rank, row in enumerate(sorted(rows, key=lambda r: -float(r['relevance_score'])), 1):
                score = float(row['relevance_score'])
                if not math.isfinite(score):
                    raise ValueError('invalid reranker score')
                ranked.append(candidates[row['index']].model_copy(update={'rerank_score': score, 'reranked_rank': rank}))
            if (perf_counter() - started) * 1000 > timeout_ms:
                raise RerankerTimeoutError('DashScope reranking deadline exceeded')
            return tuple(ranked)
        except httpx.TimeoutException as exc:
            raise RerankerTimeoutError('DashScope reranking timed out') from exc


def build_reranker():
    from backend.app.domain.rag.retrieval.reranking import HeuristicReranker
    backend = os.getenv('RERANK_BACKEND', 'heuristic').strip().lower()
    if backend == 'heuristic':
        return HeuristicReranker()
    if backend != 'dashscope':
        raise ValueError('unsupported RERANK_BACKEND')
    return DashScopeReranker(base_url=os.environ['RERANK_BASE_URL'],
        api_key=os.getenv('RERANK_API_KEY') or os.getenv('EMBEDDING_API_KEY'),
        model=os.getenv('RERANK_MODEL', 'qwen3.7-text-rerank'))


def build_vision_embedding_client():
    return DashScopeEmbeddingClient(base_url=os.environ['VISION_EMBEDDING_BASE_URL'],
        api_key=os.getenv('VISION_EMBEDDING_API_KEY'),
        model=os.getenv('VISION_EMBEDDING_MODEL', 'tongyi-embedding-vision-flash'),
        dimensions=int(os.getenv('VISION_EMBEDDING_DIMENSIONS', '768')))
