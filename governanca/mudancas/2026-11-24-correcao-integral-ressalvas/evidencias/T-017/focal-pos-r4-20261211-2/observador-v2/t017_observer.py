"""Observação externa isolada: nunca altera nem substitui o report pytest."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import pytest

NODE = 'packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects'
KINDS = frozenset({'provider', 'timeout', 'configuration', 'unsafe_logging',
                   'invalid_output', 'invalid_json', 'schema', 'validation'})


def utc():
    return datetime.now(timezone.utc).isoformat()


def safe_type(exc):
    name = type(exc).__name__
    return name if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,127}', name) else None


def safe_get(exc, field, errors):
    try:
        return getattr(exc, field, None)
    except BaseException as error:
        errors.append({'kind': 'attribute_access', 'exception_type': safe_type(error)})
        return None


def diagnostic(exc):
    errors = []
    category = safe_get(exc, 'category', errors)
    kind = category if type(category) is str and category in KINDS else safe_get(exc, 'kind', errors)
    status = safe_get(exc, 'status_code', errors)
    retryable = safe_get(exc, 'retryable', errors)
    return {'exception_type': safe_type(exc),
            'kind': kind if type(kind) is str and kind in KINDS else None,
            'status_code': status if type(status) is int and 100 <= status <= 599 else None,
            'retryable': retryable if type(retryable) is bool else None,
            'node': NODE, 'utc': utc(), 'observer_error': errors or None}


def note_failure(config, exc, kind):
    # Memória é o canal primário: continua disponível se o arquivo falhar.
    # O canal secundário também é best effort e jamais propaga sua falha.
    try:
        record = {'observer_error': {'kind': kind, 'exception_type': safe_type(exc)},
                  'node': NODE, 'utc': utc()}
        state = config._t017_observer_state
        state['errors'].append(record)
        try:
            if state['owned_errors_file']:
                with state['errors_path'].open('a', encoding='utf-8') as stream:
                    stream.write(json.dumps(record, ensure_ascii=True, allow_nan=False) + '\n')
        except BaseException:
            pass
    except BaseException:
        pass


def pytest_addoption(parser):
    parser.addoption('--t017-diagnostics', required=True)


def pytest_configure(config):
    state = {'errors': [], 'ready': False, 'owned_errors_file': False}
    config._t017_observer_state = state
    try:
        path = Path(config.getoption('--t017-diagnostics'))
        state.update(path=path, errors_path=Path(str(path) + '.observer-errors.jsonl'))
        # Ambos exclusivos; qualquer falha aqui impede o início da sessão,
        # antes de fixtures e de uma chamada paga, por saída controlada.
        for target in (path, state['errors_path']):
            with target.open('x', encoding='utf-8'):
                pass
            if target == state['errors_path']:
                state['owned_errors_file'] = True
            target.chmod(0o600)
        state['ready'] = True
    except BaseException as exc:
        note_failure(config, exc, 'initialization')


def pytest_sessionstart(session):
    if not session.config._t017_observer_state['ready']:
        pytest.exit('T017 observer unavailable before test execution', returncode=4)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    # O yield pertence ao protocolo pluggy. Toda ação própria depois dele é
    # isolada; não se chama get_result/force_result nem se altera report/exit.
    yield
    try:
        if item.nodeid != NODE or call.excinfo is None:
            return
        record = diagnostic(call.excinfo.value)
        path = item.config._t017_observer_state['path']
        with path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(record, ensure_ascii=True, allow_nan=False) + '\n')
    except BaseException as exc:
        note_failure(item.config, exc, 'capture_or_write')


def pytest_terminal_summary(terminalreporter, config):
    try:
        errors = config._t017_observer_state['errors']
        if errors:
            terminalreporter.write_line(json.dumps({'t017_observer_errors': errors}, ensure_ascii=True))
    except BaseException:
        pass
