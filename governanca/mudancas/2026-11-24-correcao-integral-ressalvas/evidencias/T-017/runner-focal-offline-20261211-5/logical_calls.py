"""External logical-call identity, exclusive to the frozen only_suspects node."""
from contextvars import ContextVar
from functools import wraps
import threading

from financial_harness import AdmissionError

_SCOPE = ContextVar('t017_only_suspects_scope', default=None)


class LogicalCalls:
    def __init__(self, expected_spec, record):
        self.expected_spec, self.record = expected_spec, record
        self.calls = 0
        self.gate = threading.Lock()
        self.original = None

    def deny(self, reason):
        self.record({'event': 'logical_denied', 'reason': reason})
        raise AdmissionError(reason)

    def bind(self, model_class):
        if self.original is not None:
            raise AdmissionError('logical_wrapper_already_bound')
        self.model_class = model_class
        self.original = model_class.judge_injection
        owner = self
        @wraps(self.original)
        def logical(model, *args, **kwargs):
            if not owner.gate.acquire(blocking=False):
                owner.deny('concurrent_logical_call_denied')
            token = None
            try:
                if owner.calls >= 3:
                    owner.deny('logical_call_cap')
                if model.injection_judge_spec() != owner.expected_spec or model.settings.retry.attempts != 1:
                    owner.deny('snapshot_configuration_changed')
                owner.calls += 1
                scope = {'owner': owner, 'ordinal': owner.calls, 'seen': False}
                token = _SCOPE.set(scope)
                owner.record({'event': 'logical_open', 'logical_call': owner.calls})
                return owner.original(model, *args, **kwargs)
            finally:
                if token is not None:
                    _SCOPE.reset(token)
                owner.gate.release()
        self.model_class.judge_injection = logical

    def identity(self):
        from training_llm.retry import _CURRENT
        scope, budget = _SCOPE.get(), _CURRENT.get()
        if scope is None or scope['owner'] is not self or budget is None:
            raise AdmissionError('logical_scope_required')
        if budget.attempts != 1:
            raise AdmissionError('retry_attempt_denied')
        if scope['seen']:
            raise AdmissionError('logical_request_repeat_denied')
        # Consume BEFORE token measurement: a failed measurement/validation is
        # not a license for an implicit transport retry under this logical call.
        scope['seen'] = True
        return ('only_suspects', scope['ordinal'])

    def restore(self):
        if self.original is not None:
            self.model_class.judge_injection = self.original
            self.original = None
