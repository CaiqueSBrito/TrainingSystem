"""Tentativas de uma chamada lógica, com uma única troca elegível de rota.

Não conhece prompts, credenciais ou respostas. O adaptador é responsável por
desabilitar retries do SDK e por impedir retries após conteúdo parcial.
"""

import asyncio

from training_llm.retry import TRANSIENT, transient

FALLBACK_MODEL = 'openrouter/google/gemini-3.1-flash-lite'


def status_code(exc):
    status = getattr(exc, 'status_code', None)
    if type(status) is not int:
        status = getattr(exc, 'code', None)
    return status if type(status) is int and 100 <= status <= 599 else None


async def routed_call(operation, policy, budget, *, primary_model, can_switch):
    """Um orçamento, um deadline herdado e timeout independente por tentativa."""
    budget.controlled = True
    budget.primary_model = primary_model
    route = 'primary'
    for attempt in range(1, policy.attempts + 1):
        remaining = budget.remaining()
        if remaining <= 0:
            raise TimeoutError('Prazo do provedor esgotado') from None
        budget.attempts = attempt
        budget.route = route
        if route == 'fallback':
            budget.fallback_trigger_status = 503
        detail = {'attempt': attempt, 'route': route, 'status_code': None, 'outcome': 'error'}
        budget.attempt_details.append(detail)
        try:
            async with asyncio.timeout(min(budget.request_timeout, remaining)):
                result = await operation(route, min(budget.request_timeout, remaining))
            detail.update(status_code=200, outcome='success')
            return result
        except Exception as exc:
            code = status_code(exc)
            detail['status_code'] = code
            if code is None and getattr(exc, 'kind', None) in {'blocked', 'invalid_output', 'invalid_json'}:
                detail.update(status_code=200, outcome='success')
            retryable = code in TRANSIENT if code is not None else transient(exc)
            if getattr(exc, 'retryable', None) is False or not retryable or attempt == policy.attempts:
                raise
            # A política é revalidada somente se houver possibilidade de troca;
            # recusa aqui não reenvia nem recupera credencial do ambiente.
            if route == 'primary' and code == 503 and can_switch():
                route = 'fallback'
            delay = policy.delay(attempt)
            if delay >= budget.remaining():
                raise TimeoutError('Prazo insuficiente para nova tentativa') from None
        finally:
            from opentelemetry import trace
            attributes = {'training.provider.call_id': budget.call_id,
                          'training.provider.attempt': attempt,
                          'training.provider.route': budget.route,
                          'training.provider.outcome': detail['outcome']}
            if detail['status_code'] is not None:
                attributes['training.provider.status_code'] = detail['status_code']
            trace.get_current_span().add_event('provider_attempt', attributes)
        await asyncio.sleep(delay)
