"""Contexto numerado e itens gerados em E8 (arquitetura §2.2 e §2.3)."""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal, Self

from pydantic import Field, JsonValue, TypeAdapter, field_validator, model_validator

from training_contracts.comum import BloomLevel, ChunkRef, Contrato, Identificador, TextoNaoVazio


class ContextChunk(Contrato):
    """Um chunk do contexto entregue à geração: `[C3] (p. 12, 2.3 Fase clara) …texto…`."""

    ref: ChunkRef
    chunk_id: Identificador
    page: int | None = Field(default=None, ge=1)
    section_path: list[str] = Field(default_factory=list)
    text: TextoNaoVazio


class NumberedContext(Contrato):
    """Contexto numerado de E7 para E8: refs C1..Cn, na ordem e sem lacunas (RAG-GEN-001)."""

    chunks: list[ContextChunk] = Field(min_length=1)

    @model_validator(mode="after")
    def _refs_sequenciais(self) -> Self:
        esperadas = [f"C{i}" for i in range(1, len(self.chunks) + 1)]
        if [c.ref for c in self.chunks] != esperadas:
            raise ValueError("refs do contexto devem ser C1..Cn, em ordem")
        return self

    def chunk(self, ref: str) -> ContextChunk | None:
        """Chunk citado por `ref`, ou None se a referência não está no contexto."""
        return next((c for c in self.chunks if c.ref == ref), None)


class Citation(Contrato):
    """Citação de um item: `chunk_ref` do contexto e evidência literal curta (RAG-GEN-002)."""

    chunk_ref: ChunkRef
    evidence: TextoNaoVazio = Field(description="Trecho literal curto da fonte.")


Citations = Annotated[list[Citation], Field(min_length=1, description="Ao menos uma citação.")]


class _ItemBase(Contrato):
    """Base de `Flashcard` e `Question`.

    `tipo` é obrigatório na validação de dados (dict/JSON, `model_validate`) e no JSON Schema,
    porque é o discriminador da união `Item`. O construtor Python (`Flashcard(...)`) o preenche
    quando omitido, já que o valor é fixo por classe.
    """

    def __init__(self, /, **dados: Any) -> None:
        dados.setdefault("tipo", type(self).model_fields["tipo"].annotation.__args__[0])
        super().__init__(**dados)

    # Marca o __init__ como o do BaseModel: `model_validate`/JSON não passam por ele e
    # continuam exigindo `tipo`, como o schema exportado.
    __init__.__pydantic_base_init__ = True  # type: ignore[attr-defined]


class Flashcard(_ItemBase):
    tipo: Literal["flashcard"]
    front: TextoNaoVazio
    back: TextoNaoVazio
    bloom_level: BloomLevel
    citations: Citations


def _normalizar_alternativa(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip().casefold()


class Question(_ItemBase):
    """Questão de múltipla escolha. Invariantes: ≥ 2 alternativas únicas e `correct_index` válido."""

    tipo: Literal["question"]
    stem: TextoNaoVazio
    options: list[TextoNaoVazio] = Field(min_length=2)
    correct_index: int = Field(ge=0)
    explanation: TextoNaoVazio
    bloom_level: BloomLevel
    citations: Citations

    @model_validator(mode="after")
    def _bem_formada(self) -> Self:
        if self.correct_index >= len(self.options):
            raise ValueError("correct_index fora do intervalo das alternativas")
        normalizadas = [_normalizar_alternativa(o) for o in self.options]
        if len(set(normalizadas)) != len(normalizadas):
            raise ValueError("alternativas repetidas")
        return self


Item = Annotated[Flashcard | Question, Field(discriminator="tipo")]
"""Item estrito: o único aceito para entrega (E12) e para `ItemRecord.content`."""

_ITEM = TypeAdapter(Item)


class GeneratedCitation(Citation):
    """Limites aplicados somente a conteúdo novo do modelo, nunca ao histórico."""

    evidence: TextoNaoVazio = Field(max_length=1000)


_GeneratedCitations = Annotated[list[GeneratedCitation], Field(min_length=1, max_length=4)]


class GeneratedFlashcard(Flashcard):
    front: TextoNaoVazio = Field(max_length=2000)
    back: TextoNaoVazio = Field(max_length=4000)
    citations: _GeneratedCitations


class GeneratedQuestion(Question):
    stem: TextoNaoVazio = Field(max_length=2000)
    explanation: TextoNaoVazio = Field(max_length=4000)
    options: list[Annotated[TextoNaoVazio, Field(max_length=1000)]] = Field(min_length=2, max_length=6)
    citations: _GeneratedCitations


GeneratedItem = Annotated[GeneratedFlashcard | GeneratedQuestion, Field(discriminator="tipo")]
_GENERATED_ITEM = TypeAdapter(GeneratedItem)


def minimum_item_output_tokens() -> int:
    """Estimativa de pior item: textos máximos + 512 chars JSON, 3 chars/token,
    com 50% de folga e arredondamento para blocos de 1024 tokens.

    A razão é uma estimativa conservadora para prosa, não uma garantia para
    qualquer string Unicode ou tokenizador. MAX_TOKENS continua falhando fechado.
    """
    schema = _GENERATED_ITEM.json_schema()
    defs = schema["$defs"]
    evidence = defs["GeneratedCitation"]["properties"]["evidence"]["maxLength"]
    maxima = []
    for name, fields in (("GeneratedFlashcard", ("front", "back")),
                         ("GeneratedQuestion", ("stem", "explanation"))):
        props = defs[name]["properties"]
        chars = sum(props[f]["maxLength"] for f in fields)
        chars += props["citations"]["maxItems"] * evidence
        if "options" in props:
            chars += props["options"]["maxItems"] * props["options"]["items"]["maxLength"]
        maxima.append(chars)
    # /3 caracteres/token *1.5 folga = /2; ceil e bloco de 1024.
    return ((max(maxima) + 512 + 2047) // 2048) * 1024


def validar_item_gravado(bruto: ItemBruto) -> Flashcard | Question:
    """Valida a forma original persistida, sem os limites novos de geração."""
    return _ITEM.validate_python(bruto)

ItemBruto = Annotated[
    dict[str, JsonValue],
    Field(description="Item como recebido da geração, ainda não validado contra `Item`."),
]


def validar_item(bruto: ItemBruto) -> Flashcard | Question:
    """Valida um item bruto contra `Item`; levanta `pydantic.ValidationError` se inválido.

    Usado por E9/E11 item a item, para rejeitar (ou reparar) só o item ruim.
    """
    bounded = _GENERATED_ITEM.validate_python(bruto)
    return _ITEM.validate_python(bounded.model_dump())


class GenerationOutput(Contrato):
    """Formato pedido ao agente de geração (E8): o `response_schema` da chamada.

    Valida o lote inteiro de uma vez. Para processar a saída recebida item a item, use
    `RawGenerationOutput`.
    """

    itens: list[Item]

    @field_validator("itens", mode="before")
    @classmethod
    def _generation_bounds(cls, value):
        # Os limites são validados de verdade, separadamente do JSON Schema.
        if not isinstance(value, (list, tuple)):
            return value  # O contrato padrão rejeita a forma inválida.
        return [validar_item(i.model_dump() if isinstance(i, (Flashcard, Question)) else i)
                for i in value]

    @classmethod
    def model_json_schema(cls, *args, **kwargs):
        """Schema consumido pelo serviço de geração, com nomes públicos estáveis.

        Não altera o schema dos tipos históricos nem depende dele para validar
        runtime: `_generation_bounds` aplica os limites antes do contrato canônico.
        """
        schema = super().model_json_schema(*args, **kwargs)
        bounded = _GENERATED_ITEM.json_schema()
        aliases = {"GeneratedFlashcard": "Flashcard", "GeneratedQuestion": "Question",
                   "GeneratedCitation": "Citation"}
        def rename(node):
            if isinstance(node, dict):
                return {aliases.get(k, k): ("#/$defs/" + aliases.get(v.rsplit("/", 1)[-1], v.rsplit("/", 1)[-1])
                        if k == "$ref" else rename(v)) for k, v in node.items()}
            if isinstance(node, list):
                return [rename(v) for v in node]
            return node
        schema["$defs"] = rename(bounded["$defs"])
        return schema


class RawGenerationOutput(Contrato):
    """Saída da geração (E8) como recebida: só o envelope é validado.

    Um item inválido não derruba o lote; E9 valida cada item com `validar_item` e
    rejeita ou repara individualmente (RAG-VAL-001, RAG-VAL-002, RAG-JUI-003).
    """

    itens: list[ItemBruto]
