"""Observação pytest somente: exporta contagens já capturadas pelo harness G3.

Não altera fixtures, requests, relógio, respostas ou asserções do caso aprovado.
Sem payloads, headers, credenciais ou fingerprints de documentos no artefato.
"""

import json
from pathlib import Path

import pytest

_RESULTS = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != 'call':
        return
    wire = item.funcargs.get('wire')
    if wire is None:
        return
    _RESULTS.append({
        'case': item.name,
        'status': 'Passou' if report.passed else 'Falhou',
        'received': [{'route': row['route'], 'status': row['status']}
                     for row in wire.requests],
        'observed': [{'route': row['route'], 'status': row['status'], 'backend': row['backend']}
                     for row in wire.transport_observations],
        'denied': list(wire.denied),
    })


def pytest_sessionfinish(session, exitstatus):
    destination = Path(__file__).with_name('transporte.json')
    destination.write_text(json.dumps({
        'exit': int(exitstatus),
        'received_total': sum(len(row['received']) for row in _RESULTS),
        'observed_total': sum(len(row['observed']) for row in _RESULTS),
        'cases': _RESULTS,
    }, indent=2) + '\n')
