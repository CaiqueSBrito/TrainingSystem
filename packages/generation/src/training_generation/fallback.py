"""Adaptador ADK: Gemini primário e Vertex/ZDR via LiteLLM, sem retry interno."""

from contextlib import aclosing
from typing import Any

from google.adk.models.base_llm import BaseLlm
from google.genai import types
from pydantic import Field

from training_llm.retry import _CURRENT, RetryPolicy
from training_llm.routing import FALLBACK_MODEL, routed_call


def strict_schema(schema):
    """Deriva o envelope estrito conservando refs, limites e tipos aninhados."""
    if isinstance(schema, list):
        return [strict_schema(value) for value in schema]
    if not isinstance(schema, dict):
        return schema
    result = {key: strict_schema(value) for key, value in schema.items()
              if key not in {'default', 'examples', 'discriminator'}}
    if result.get('type', '').lower() == 'object' and 'properties' in result:
        result['required'] = list(result['properties'])
        result['additionalProperties'] = False
    return result


def provider_policy():
    return {'only': ['google-vertex/global'], 'allow_fallbacks': False,
            'require_parameters': True, 'data_collection': 'deny', 'zdr': True}


def can_switch(settings, primary_model, stage):
    if not settings.fallback_eligible(primary_model):
        return False
    from training_generation.agents import GenerationError
    settings.validate_fallback_policy()
    if not settings.openrouter_api_key.strip():
        raise GenerationError('provider', stage=stage, retryable=False) from None
    return True


class RoutedGemini(BaseLlm):
    """É compartilhável: todo estado de chamada fica no ContextVar do orçamento."""

    primary: Any = Field(exclude=True, repr=False)
    settings: Any = Field(exclude=True, repr=False)
    stage: str
    schema_: dict = Field(exclude=True, repr=False)

    @property
    def capabilities(self):
        return self.primary.capabilities

    async def generate_content_async(self, llm_request, stream=False):
        from google.adk.models.lite_llm import LiteLlm
        from google.adk.models.llm_response import LlmResponse
        from training_generation.agents import GenerationError, _event_error, _provider_error

        budget = _CURRENT.get()

        async def operation(route, timeout):
            request = llm_request.model_copy(deep=True)
            if route == 'primary':
                request.model = self.model
                # response_json_schema conserva constraints que o conversor
                # response_schema do GenAI pode remover ou rejeitar.
                request.config.response_schema = None
                request.config.response_json_schema = self.schema_
                request.config.http_options = types.HttpOptions(
                    timeout=max(1, int(timeout * 1000)),
                    retry_options=RetryPolicy(attempts=1).native())
                transport = self.primary
            else:
                # Revalidar a política e a chave imediatamente antes do envio.
                can_switch(self.settings, self.model, self.stage)
                request.model = FALLBACK_MODEL
                request.config.response_schema = None
                request.config.response_json_schema = None
                # Não copiar attempts=1 para num_retries=1 na ponte ADK.
                request.config.http_options = types.HttpOptions(timeout=max(1, int(timeout * 1000)))
                request.config.thinking_config = None
                transport = LiteLlm(model=FALLBACK_MODEL,
                    api_key=self.settings.openrouter_api_key,
                    num_retries=0, max_retries=0,
                    thinking={'type': 'enabled', 'budget_tokens': self.settings.thinking_budget_tokens},
                    response_format={'type': 'json_schema', 'json_schema': {
                        'name': 'generation_contract', 'strict': True,
                        'schema': strict_schema(self.schema_)}},
                    extra_body={'provider': provider_policy()}, **{'no-log': True})
            seen_content = False
            responses = []
            try:
                async with aclosing(transport.generate_content_async(request, stream=stream)) as events:
                    async for response in events:
                        if response.finish_reason == types.FinishReason.MAX_TOKENS:
                            raise GenerationError('invalid_output', stage=self.stage,
                                                  provider_code='MAX_TOKENS', retryable=False)
                        if response.error_code:
                            # LiteLlm atribui FinishReason depois da construção
                            # do Pydantic: o campo pode conter enum, cujo str é
                            # "FinishReason.SAFETY", embora o valor seja "SAFETY".
                            code = getattr(response.error_code, 'value', response.error_code)
                            error = _event_error(str(code), self.stage)
                            if seen_content:
                                error.retryable = False
                            raise error from None
                        seen_content |= bool(response.content and response.content.parts)
                        responses.append(response)
            except Exception as exc:
                if seen_content:
                    # Nem a origem pode ser repetida depois de emitir conteúdo.
                    error = exc if isinstance(exc, GenerationError) else _provider_error(exc, self.stage)
                    error.retryable = False
                    raise error from None
                raise
            if not any(p.text and p.text.strip() and not p.thought
                       for response in responses if response.content
                       for p in response.content.parts or []):
                raise GenerationError('invalid_json' if self.stage == 'E8' else 'invalid_output',
                                      stage=self.stage, retryable=False)
            return responses

        try:
            responses = await routed_call(operation, self.settings.retry, budget,
                primary_model=self.model,
                can_switch=lambda: can_switch(self.settings, self.model, self.stage))
        except Exception as exc:
            # O ADK converte exceções em eventos pelo nome da classe e pode
            # perder status/kind. Emitir aqui somente códigos locais fechados;
            # nunca deixar a mensagem externa atravessar o runner/tracing.
            error = (exc if isinstance(exc, GenerationError) else
                     GenerationError('timeout', stage=self.stage) if isinstance(exc, TimeoutError) else
                     _provider_error(exc, self.stage))
            code = ({'timeout': 'TRAINING_TIMEOUT', 'invalid_json': 'TRAINING_INVALID_JSON',
                     'invalid_output': 'TRAINING_INVALID_OUTPUT'}.get(error.kind))
            if error.provider_code == 'MAX_TOKENS':
                code = 'MAX_TOKENS'
            if code is None:
                code = str(error.status_code) if error.status_code is not None else error.provider_code or 'unknown'
            yield LlmResponse(error_code=code)
            return
        for response in responses:
            yield response
