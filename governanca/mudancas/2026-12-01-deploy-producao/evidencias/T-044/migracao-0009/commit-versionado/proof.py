"""Prova única do commit versionado da 0009 R3 em PostgreSQL descartável."""

from hashlib import sha256
from inspect import getfile, signature
import json
import os
from pathlib import Path
import runpy
import sys
from uuid import UUID, uuid4

from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

from training_contracts.documentos import EstadoPedido, FormatoDocumento, MotivoPedido
from training_contracts.ingestao import IngestionAuditEvent
from training_lineage import LineageRepository, migrate
from training_lineage.documentos import DocumentRequestRepository

ROOT = Path(os.environ["T044_ROOT"])
TESTS = ROOT / "packages/lineage/tests"
SUPPORT = runpy.run_path(str(TESTS / "erasure_support_t044.py"))
BUILDERS = runpy.run_path(str(TESTS / "test_ressalvas_persistencia.py"))

CONTENT = SUPPORT["CONTENT"]
TARGET_HASH = sha256(CONTENT).hexdigest()
OTHER_CONTENT = b"# Outro material\n\nConteudo sintetico com hash distinto.\n"
OTHER_HASH = sha256(OTHER_CONTENT).hexdigest()

# O único grafo do cenário pertence à versão alvo. Nenhuma reserva, job de
# reconciliação, ack de indexação ou dado de chat é necessário para este commit.
ERASED_LINEAGE = {
    "document_version": 1,
    "chunk": 1,
    "canonical_text": 1,
    "canonical_span": 3,
    "chunk_provenance": 1,
    "embedding_input": 1,
    "ingestion_audit_event": 3,
    "effective_chunk_decision": 1,
}
RECEIPT_TABLES = set(SUPPORT["TABLES"]) - {
    "app_user", "auth_access_token", "chat_rate_event", "erasure_receipt",
}
OBSERVED_TABLES = SUPPORT["TABLES"]


def build_graph(owner):
    records = list(BUILDERS["bundle"](f"version-{uuid4()}", owner))
    records[0] = records[0].model_copy(update={"sha256": TARGET_HASH})
    events = BUILDERS["events"](records, attempt=str(uuid4()), previous=None)
    return records, events


def inspect_constructors():
    for obj in (LineageRepository, DocumentRequestRepository, IngestionAuditEvent, migrate):
        source = Path(getfile(obj)).resolve()
        assert source.is_relative_to(ROOT), source
        print(f"Fonte local: {source.relative_to(ROOT)}")
    params = signature(DocumentRequestRepository.finish).parameters
    assert params["state"].annotation is EstadoPedido
    assert params["reason"].annotation == MotivoPedido | None
    assert EstadoPedido.FALHOU.terminal and MotivoPedido.ERRO_INTERNO.value == "erro_interno"
    assert IngestionAuditEvent.model_fields["supersedes_decision_id"].is_required()
    records, events = build_graph(str(uuid4()))
    triage, judge, decision = events
    assert all(event.supersedes_decision_id is None for event in events)
    assert (decision.triage_event_id, decision.judge_event_id) == (triage.event_id, judge.event_id)
    assert decision.input_sha256 == sha256(BUILDERS["formatted"](records).encode()).hexdigest()
    print("Preparação sem banco: primeira decisão com supersedes_decision_id=None, referências do "
          "construtor e assinatura dos enums conferidas.")


def snapshot(connection):
    return {
        table: [dict(row) for row in
                connection.execute(text(f"SELECT * FROM public.{table} ORDER BY 1")).mappings()]
        for table in OBSERVED_TABLES
    }


def create_other_hash(connection, owner):
    request_id = uuid4()
    job_id = SUPPORT["enqueue_ingestion"](connection, request_id)
    repo = DocumentRequestRepository(connection)
    repo.create(request_id=request_id, owner_id=owner, filename="outro-material.md",
                format=FormatoDocumento.MARKDOWN, data=OTHER_CONTENT, job_id=job_id)
    claim = repo.claim(request_id, job_id=job_id)
    assert claim is not None and claim.content == OTHER_CONTENT and claim.sha256 == OTHER_HASH
    return request_id


def prove(db):
    owner = SUPPORT["user"](db)
    other_owner = SUPPORT["user"](db)
    records, events = build_graph(owner)
    version = records[0].document_version_id
    make_request = SUPPORT["request"]

    with db.begin() as c:
        repo = LineageRepository(c)
        BUILDERS["persist"](repo, records)
        decision = repo.append_assessment(events, 0, evaluated_input=BUILDERS["formatted"](records))
        assert decision is not None and decision.decision_event_id == events[-1].event_id

        target, _ = make_request(c, owner, state="pronto", version=version)
        linked, _ = make_request(c, owner, state="pronto", version=version)
        failed, failed_job = make_request(c, owner, state="processando")
        pending, _ = make_request(c, owner)
        other_hash_request = create_other_hash(c, owner)
        other_owner_request, _ = make_request(c, other_owner, state="processando")
        assert DocumentRequestRepository(c).finish(
            failed, job_id=failed_job, state=EstadoPedido.FALHOU,
            reason=MotivoPedido.ERRO_INTERNO, document_version_id=None,
        )

    with db.connect() as c:
        before = snapshot(c)
    assert before["erasure_receipt"] == []
    before_versions = {row["document_version_id"]: (row["owner_id"], row["sha256"])
                       for row in before["document_version"]}
    assert before_versions == {version: (owner, TARGET_HASH)}, before_versions
    stored_decision, = [row for row in before["ingestion_audit_event"] if row["stage"] == "decision"]
    assert stored_decision["event_id"] == events[-1].event_id
    assert stored_decision["supersedes_decision_id"] is None
    assert {table: len(before[table]) for table in ERASED_LINEAGE} == ERASED_LINEAGE
    survivors = {
        failed: (owner, TARGET_HASH, "falhou", "erro_interno", None),
        pending: (owner, TARGET_HASH, "pendente", None, None),
        other_hash_request: (owner, OTHER_HASH, "processando", None, None),
        other_owner_request: (other_owner, TARGET_HASH, "processando", None, None),
    }
    expected_requests = {
        **survivors,
        target: (owner, TARGET_HASH, "pronto", None, version),
        linked: (owner, TARGET_HASH, "pronto", None, version),
    }

    def request_scope(rows):
        return {row["request_id"]: (row["owner_id"], row["sha256"], row["state"],
                                   row["reason"], row["document_version_id"]) for row in rows}

    assert request_scope(before["document_request"]) == expected_requests
    expected_contents = {pending: CONTENT, other_hash_request: OTHER_CONTENT, other_owner_request: CONTENT}
    assert {row["request_id"]: bytes(row["content"])
            for row in before["document_request_content"]} == expected_contents
    print("Dados confirmados antes da exclusão: uma versão, dois pedidos vinculados, quatro "
          "sem vínculo e primeira decisão persistida com supersedes_decision_id NULL.")

    with db.begin() as c:
        receipt_id = SUPPORT["erase"](c, owner, target)
        assert isinstance(receipt_id, UUID), receipt_id
    print(f"COMMIT da chamada única de erase_document confirmado. Recibo retornado: {receipt_id}")

    with db.connect() as c:
        after = snapshot(c)
    receipt, = after["erasure_receipt"]
    assert set(receipt) == {"receipt_id", "scope", "owner_hmac", "target_hmac", "erased_at", "counts"}
    assert receipt["receipt_id"] == receipt_id and receipt["scope"] == "document"
    assert receipt["owner_hmac"] == SUPPORT["digest"](b"erasure-owner-v1:", owner)
    assert receipt["target_hmac"] == SUPPORT["digest"](b"erasure-target-v1:", target)
    assert receipt["erased_at"] >= max(row["finished_at"] for row in before["document_request"]
                                       if row["request_id"] in (target, linked))

    expected_after = dict(before)
    expected_after["erasure_receipt"] = [receipt]
    for table in ERASED_LINEAGE:
        expected_after[table] = []
    expected_after["document_request"] = [row for row in before["document_request"]
                                          if row["request_id"] in survivors]
    assert after == expected_after, [table for table in after if after[table] != expected_after[table]]
    assert request_scope(after["document_request"]) == survivors
    assert {row["request_id"]: bytes(row["content"])
            for row in after["document_request_content"]} == expected_contents

    expected_counts = dict.fromkeys(RECEIPT_TABLES, 0)
    expected_counts.update(ERASED_LINEAGE, document_request=2)
    observed_counts = {table: len(before[table]) - len(after[table]) for table in RECEIPT_TABLES}
    assert all(type(count) is int for count in receipt["counts"].values())
    assert receipt["counts"] == expected_counts == observed_counts, (receipt["counts"], observed_counts)
    print("Contagens exatas do recibo conferidas contra o delta persistido:")
    print(json.dumps(receipt["counts"], sort_keys=True))
    print("Passou — versão e dois pedidos vinculados removidos. Pedidos ativos de outro hash e "
          "de outro titular, pedidos pendente e falho do mesmo hash sem vínculo, e os três "
          "conteúdos ativos foram preservados.")


def main():
    if sys.argv[1:] == ["--inspect"]:
        inspect_constructors()
        return
    assert not sys.argv[1:]
    admin_url = URL.create("postgresql+psycopg", host="127.0.0.1", port=int(os.environ["T044_PORT"]),
                           username="postgres", database="postgres")
    admin = create_engine(admin_url, poolclass=NullPool, hide_parameters=True)
    db = create_engine(admin_url.set(username="training_migrator", database="commit_versionado"),
                       poolclass=NullPool, hide_parameters=True)
    try:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
            assert c.scalar(text("SHOW server_version_num")) == "170011"
            c.execute(text("CREATE ROLE training_migrator LOGIN NOSUPERUSER NOCREATEDB "
                           "NOCREATEROLE NOREPLICATION NOBYPASSRLS"))
            c.execute(text("CREATE DATABASE commit_versionado OWNER training_migrator TEMPLATE template0"))
        migrate(db, "0009")
        with db.connect() as c:
            assert c.scalar(text("SELECT version_num FROM alembic_version")) == "0009"
            principal = c.execute(text("SELECT session_user, current_user, rolsuper FROM pg_roles "
                                       "WHERE rolname = current_user")).one()
            assert principal == ("training_migrator", "training_migrator", False), principal
        print("PostgreSQL 17.11, migração 0009 aplicada, sessão training_migrator sem superusuário.")
        prove(db)
    finally:
        db.dispose()
        admin.dispose()


if __name__ == "__main__":
    main()
