import pytest


@pytest.mark.parametrize('module', ['corpus_seed', 'corpus_seed_v2'])
def test_seed_vector_uses_fixed_storage_dimensions(module):
    from importlib import import_module
    import json
    vector = json.loads(import_module('evals.runner.' + module)._vector_literal([0.5] * 1024))
    assert len(vector) == 2048
    assert vector[:1024] == [0.5] * 1024
    assert vector[1024:] == [0.0] * 1024
