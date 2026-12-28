"""Observador externo: não altera produto, casos, cliente, transporte ou retry.

Carregar explicitamente com ``-p t017_observer``; saída nova e exclusiva.
Somente seis campos permitidos, sem percorrer traceback/context/cause/locals.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import pytest

NODE = 'packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects'
KINDS = frozenset({'provider', 'timeout', 'configuration', 'unsafe_logging',
                   'invalid_output', 'invalid_json', 'schema', 'validation'})


def pytest_addoption(parser):
    parser.addoption('--t017-diagnostics', required=True,
                     help='Arquivo JSONL novo, fora do snapshot')


def pytest_configure(config):
    # Recusar sobrescrita antes de executar qualquer fixture/caso.
    path = Path(config.getoption('--t017-diagnostics'))
    with path.open('x', encoding='utf-8'):
        pass
    path.chmod(0o600)


def diagnostic(exc, node):
    # Ler somente atributos próprios; nenhuma mensagem/argumento é serializada.
    attrs = vars(exc)
    kind = attrs.get('category') or attrs.get('kind')
    status = attrs.get('status_code')
    retryable = attrs.get('retryable')
    name = type(exc).__name__
    return {
        'exception_type': name if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,127}', name) else None,
        'kind': kind if type(kind) is str and kind in KINDS else None,
        'status_code': status if type(status) is int and 100 <= status <= 599 else None,
        'retryable': retryable if type(retryable) is bool else None,
        'node': node,
        'utc': datetime.now(timezone.utc).isoformat(),
    }


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    yield
    if item.nodeid != NODE or call.excinfo is None:
        return
    record = diagnostic(call.excinfo.value, NODE)
    path = Path(item.config.getoption('--t017-diagnostics'))
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(record, ensure_ascii=True, allow_nan=False) + '\n')
