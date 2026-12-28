"""Exclusão de pontos por titular ou por versão do titular (ADR-0020)."""

from qdrant_client import QdrantClient, models


class QdrantErasureError(RuntimeError):
    """A exclusão no Qdrant não foi confirmada e pode ser repetida."""


def _identity_condition(field: str, value: str) -> models.FieldCondition:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Identidade inválida para {field}")
    return models.FieldCondition(key=field, match=models.MatchValue(value=value))


class QdrantErasure:
    def __init__(self, client: QdrantClient, collection_name: str) -> None:
        self._client = client
        self._collection_name = collection_name

    def erase_owner(self, owner_id: str) -> None:
        self._delete(_identity_condition("owner_id", owner_id))

    def erase_version(self, owner_id: str, document_version_id: str) -> None:
        self._delete(
            _identity_condition("owner_id", owner_id),
            _identity_condition("document_version_id", document_version_id),
        )

    def _delete(
        self, owner: models.FieldCondition, *additional: models.FieldCondition
    ) -> None:
        selector = models.FilterSelector(filter=models.Filter(must=[owner, *additional]))
        try:
            result = self._client.delete(self._collection_name, selector, wait=True)
        except Exception:
            # A resposta de erro do SDK pode incluir o filtro enviado.
            raise QdrantErasureError("Falha na solicitação de exclusão ao Qdrant") from None

        if getattr(result, "status", None) is not models.UpdateStatus.COMPLETED:
            raise QdrantErasureError("Qdrant não confirmou a conclusão da exclusão")
