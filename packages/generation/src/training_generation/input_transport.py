"""Compatibilidade E2 com o wire Gemini, mantendo LiteLLM como adaptador.

O SDK instalado descarta o budget numérico de Gemini 3. Esta ponte preserva
esse parâmetro e limita cada tentativa a um único envio HTTP. Respostas
SAFETY seguem a normalização do LiteLLM e são recusadas pelo serviço E2.
"""

from litellm.llms.custom_httpx.http_handler import AsyncHTTPHandler
from training_llm.retry import _CURRENT


class _InputHTTPHandler(AsyncHTTPHandler):
    def __init__(self, timeout):
        super().__init__(timeout=timeout)

    async def post(self, url, data=None, json=None, params=None, headers=None,
                   timeout=None, stream=False, logging_obj=None, files=None, content=None):
        budget = _CURRENT.get()
        limit = self.timeout if timeout is None else timeout
        if budget is not None:
            remaining = budget.remaining()
            if remaining <= 0:
                raise TimeoutError('Prazo do provedor esgotado') from None
            limit = min(budget.request_timeout, remaining)
        # AsyncHTTPHandler.post repete ConnectError internamente. Construir e
        # enviar uma única Request pelo mesmo cliente/backend real, deixando
        # todas as tentativas com o controlador da chamada.
        request = self.client.build_request('POST', url, data=data, json=json,
            params=params, headers=headers, timeout=limit, files=files, content=content)
        response = await self.client.send(request, stream=stream)
        response.raise_for_status()
        return response


async def gemini_input_completion(*, settings, model, messages, response_format, timeout):
    import litellm

    client = _InputHTTPHandler(timeout)
    try:
        return await litellm.acompletion(
            model=model, api_key=settings.gemini_api_key, client=client,
            messages=messages, temperature=0, timeout=timeout, num_retries=0, max_retries=0,
            max_tokens=settings.max_output_tokens('E2'), response_format=response_format,
            # O parâmetro genérico thinking vira apenas includeThoughts no
            # LiteLLM para Gemini 3. Usar o passthrough nativo e não mudar modelo.
            extra_body={'generationConfig': {'thinkingConfig': {
                'thinkingBudget': settings.thinking_budget_tokens}}},
            **{'no-log': True})
    finally:
        await client.close()
