"""Contratos públicos de exclusão pelo titular (T-044 / R2-15)."""

from typing import Literal
from uuid import UUID

from pydantic import StrictStr

from training_contracts.comum import Contrato


class ErasureRequest(Contrato):
    """Senha atual para reautenticação nas exclusões de documento e conta."""

    current_password: StrictStr


class ErasureAccepted(Contrato):
    """Aceitação durável com limpeza pendente; não confirma sua conclusão."""

    receipt_id: UUID
    status: Literal["cleanup_pending"]
