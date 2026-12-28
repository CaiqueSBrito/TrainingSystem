"""Contratos de transporte compartilhados pelos runners; sem seleção de modelo de produto."""
from __future__ import annotations

from contextlib import contextmanager
import json
import logging
from typing import Any, Iterator, Literal
from threading import Lock

import httpx
from openai import APITimeoutError
from pydantic import ValidationError
from training_llm import _guard_sdk_logging

class EvalError(RuntimeError):
    """Base de erros do runner de avaliação."""


class EvalConfigError(EvalError):
    """Configuração de dataset, métrica ou modelo do juiz inválida."""


class EvalBlockedError(EvalError):
    """Pré-requisito obrigatório ausente (credencial, aprovação de limiar, calibração ou compatibilidade de baseline)."""


class EvalProviderError(EvalError):
    """Erro sanitizado na chamada ao provedor do juiz RAGAS (sem chave, prompt ou conteúdo de documento)."""

    def __init__(
        self,
        category: Literal["provider", "invalid_output", "timeout", "unsafe_logging"],
        *,
        status_code: int | None = None,
        retryable: bool | None = None,
    ) -> None:
        self.category = category
        self.status_code = status_code
        self.retryable = retryable
        super().__init__(f"Falha sanitizada no juiz RAGAS: {category}")


class EvalBudgetExceeded(EvalBlockedError):
    """Chamada recusada na fronteira do transporte: o orçamento real de chamadas acabou."""


class EvalRetryPolicyError(EvalBlockedError):
    """Chamada do produto sem retentativa zero explícita; recusada antes de chegar ao transporte."""


_RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})
# Namespaces de SDK cujos registros de log podem carregar resposta/mensagem do provedor.
_SDK_LOG_NAMESPACES = ("instructor", "litellm", "LiteLLM", "LiteLLM Router", "LiteLLM Proxy", "ragas", "httpx",
                       "httpcore", "openai", "google_adk", "google.adk", "google_genai", "google.genai",
                       "google.auth")
_REDACTED_LOG = "registro de SDK suprimido pela avaliação"


def _is_sdk_logger(name: str) -> bool:
    return any(name == ns or name.startswith(ns + ".") for ns in _SDK_LOG_NAMESPACES)


@contextmanager
def redacted_sdk_logging() -> Iterator[None]:
    """Redige na criação todo registro de log dos SDKs (Instructor, LiteLLM, RAGAS, HTTP, ADK).

    A redação acontece na fábrica de `LogRecord`, antes de qualquer handler, filtro ou
    `lastResort`: cobre loggers filhos criados depois, níveis explícitos e handlers próprios.
    Mensagem, argumentos, exceção e stack saem do registro; nome e nível ficam.
    """
    _guard_sdk_logging()
    anterior = logging.getLogRecordFactory()

    def fabrica(name, level, fn, lno, msg, args, exc_info, func=None, sinfo=None, **kwargs):
        if _is_sdk_logger(name):
            msg, args, exc_info, sinfo = _REDACTED_LOG, (), None, None
        return anterior(name, level, fn, lno, msg, args, exc_info, func, sinfo, **kwargs)

    logging.setLogRecordFactory(fabrica)
    try:
        yield
    finally:
        logging.setLogRecordFactory(anterior)


class CallBudget:
    """Admissão real na fronteira do transporte: cada chamada ao provedor consome uma vaga."""

    def __init__(self, limit: int) -> None:
        if type(limit) is not int or limit < 0:
            raise EvalConfigError("orçamento de chamadas inválido")
        self.limit = limit
        self.calls = 0
        self._lock = Lock()
        self.transport_observations: list[dict[str, Any]] = []

    def admit(self) -> None:
        with self._lock:
            if self.calls >= self.limit:
                raise EvalBudgetExceeded("Bloqueado: orçamento real de chamadas esgotado na fronteira do transporte")
            self.calls += 1


def _exception_chain(exc: BaseException) -> list[BaseException]:
    cadeia, atual = [], exc
    while atual is not None and atual not in cadeia and len(cadeia) < 16:
        cadeia.append(atual)
        atual = atual.__cause__ or atual.__context__
    return cadeia


def classify_eval_exception(exc: BaseException) -> dict[str, Any]:
    """Categoria sanitizada percorrendo a cadeia (InstructorRetryException embrulha o erro HTTP)."""
    cadeia = _exception_chain(exc)
    for erro in cadeia:
        if isinstance(erro, EvalProviderError):
            return {"category": erro.category, "status_code": erro.status_code, "retryable": erro.retryable}
        if isinstance(erro, EvalBudgetExceeded):
            return {"category": "budget", "status_code": None, "retryable": False}
        if isinstance(erro, EvalRetryPolicyError):
            return {"category": "retry_policy", "status_code": None, "retryable": False}
    for erro in cadeia:
        if isinstance(erro, (TimeoutError, httpx.TimeoutException, APITimeoutError)):
            return {"category": "timeout", "status_code": None, "retryable": True}
        status = getattr(erro, "status_code", None)
        if type(status) is int and 100 <= status <= 599:
            return {"category": "provider", "status_code": status, "retryable": status in _RETRYABLE_STATUS}
    if any(isinstance(e, (ValidationError, json.JSONDecodeError)) or type(e).__name__ in {"InstructorRetryException", "IncompleteOutputException"}
           for e in cadeia):
        return {"category": "invalid_output", "status_code": None, "retryable": False}
    return {"category": "provider", "status_code": None, "retryable": None}


