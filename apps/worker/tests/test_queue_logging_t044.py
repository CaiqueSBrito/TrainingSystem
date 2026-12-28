"""R2-08: esquema fechado em todos os sinks da fila; novo, antes de produto/G3."""
import io
import json
import logging
from uuid import uuid4

import pytest


@pytest.mark.parametrize('level', [logging.DEBUG, logging.INFO, logging.ERROR])
@pytest.mark.parametrize('phase', ['defer', 'claim', 'retry', 'failed', 'ack', 'recovery'])
def test_DEP_LGPD_001_R2_08_queue_logging_never_serializes_raw_arguments(capsys, level, phase):
    from training_lineage.queue_logging import install_queue_logging
    secret = 'T044-NEVER-EMIT-' + uuid4().hex
    root_stream, child_stream = io.StringIO(), io.StringIO()
    root_handler, child_handler = logging.StreamHandler(root_stream), logging.StreamHandler(child_stream)
    child = logging.getLogger('procrastinate.worker.t044')
    root = logging.getLogger()
    loggers = [root] + [logger for logger in logging.Logger.manager.loggerDict.values()
                       if isinstance(logger, logging.Logger)]
    saved = {logger: (logger.handlers[:], logger.filters[:], logger.level,
                      logger.propagate, logger.disabled) for logger in loggers}
    saved_filters = {handler: handler.filters[:] for logger in loggers for handler in logger.handlers}
    factory = logging.getLogRecordFactory()
    root.addHandler(root_handler)
    child.addHandler(child_handler)
    root.setLevel(logging.DEBUG)
    child.setLevel(logging.DEBUG)
    class NoRepr:
        def __repr__(self):
            raise AssertionError('Sanitizacao nao pode chamar repr de argumento desconhecido')
    try:
        install_queue_logging()
        capsys.readouterr()
        try:
            raise RuntimeError(secret)
        except RuntimeError:
            child.log(level, 'Job %s %s ' + secret, NoRepr(), secret, exc_info=True, stack_info=True,
                extra={'action': phase, 'job': {'args': {'owner_id': secret}, 'call_string': secret},
                       'jobs': [{'args': secret}], 'result': secret})
        output = capsys.readouterr()
        combined = output.out + output.err + root_stream.getvalue() + child_stream.getvalue()
        assert secret not in combined
        assert 'RuntimeError' not in combined
        events = [json.loads(line) for line in combined.splitlines() if line.startswith('{')]
        assert events, 'Redacao nao pode simplesmente silenciar toda a fila'
        for event in events:
            assert set(event) <= {'timestamp', 'event', 'job_id', 'task', 'queue', 'attempt', 'category', 'receipt_id', 'level'}
    finally:
        logging.setLogRecordFactory(factory)
        for logger, (handlers, filters, saved_level, propagate, disabled) in saved.items():
            logger.handlers[:] = handlers
            logger.filters[:] = filters
            logger.setLevel(saved_level)
            logger.propagate, logger.disabled = propagate, disabled
        for handler, filters in saved_filters.items():
            handler.filters[:] = filters
