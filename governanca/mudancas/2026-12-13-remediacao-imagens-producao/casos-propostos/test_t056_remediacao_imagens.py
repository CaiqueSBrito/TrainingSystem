"""Casos focais e oraculos da T-056 para DEP-IMG-002, DEP-IMG-003 e DEP-SUP-005.

Escritos antes da alteracao dos pins (etapa 4), sem alterar casos historicos.
Reusam o contrato de exportacao do uv.lock e a politica estrita do scanner fixado.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
CHANGE_DIR = REPO_ROOT / "governanca" / "mudancas" / "2026-12-13-remediacao-imagens-producao"
EVIDENCE_DIR = CHANGE_DIR / "evidencias" / "T-056"

API_DOCKERFILE = REPO_ROOT / "apps" / "api" / "Dockerfile"
WORKER_DOCKERFILE = REPO_ROOT / "apps" / "worker" / "Dockerfile"
WEB_DOCKERFILE = REPO_ROOT / "apps" / "web" / "Dockerfile"
BACKUP_DOCKERFILE = REPO_ROOT / "infra" / "backup" / "Dockerfile"
COMPOSE_PROD = REPO_ROOT / "infra" / "compose.prod.yaml"

API_MODELS_REQ = REPO_ROOT / "apps" / "api" / "models-requirements.txt"
WORKER_MODELS_REQ = REPO_ROOT / "apps" / "worker" / "models-requirements.txt"

PREFLIGHT_JSON = EVIDENCE_DIR / "preflight-metadados.json"
INVENTARIO_JSON = EVIDENCE_DIR / "inventario-snapshot-candidato.json"
OSV_MATRIZ_JSON = EVIDENCE_DIR / "osv-matriz-snapshot.json"

REQUIRED_SERVICES = ("api", "worker", "web", "backup")

FILELOCK_433_HASHES = {
    "a03c1dac54ffe24bd0e8478b37aa19d8f89186a9ccc90e2acac88ad809deb3b3",
    "91d2427a74e2a5e78a1c94fc348dc8803b5f3f64dc5d6e6bab10bad29278650f",
}

EXPECTED_PYTHON_BASE = (
    "docker.io/library/python:3.13.18-slim-bookworm"
    "@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3"
)
EXPECTED_NODE_BASE = (
    "docker.io/library/node:22.23.5-bookworm-slim"
    "@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb"
)
EXPECTED_POSTGRES_BASE = (
    "docker.io/postgres:17.11-alpine"
    "@sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0"
)

ELIGIBLE_DEBIAN_PINS = (
    "libzstd1=1.5.4+dfsg2-5+deb12u1",
    "zlib1g=1:1.2.13.dfsg-1+deb12u1",
    "libpam0g=1.5.2-6+deb12u3",
    "libpam-modules=1.5.2-6+deb12u3",
    "libpam-modules-bin=1.5.2-6+deb12u3",
    "libpam-runtime=1.5.2-6+deb12u3",
)

ELIGIBLE_ALPINE_PINS = (
    "busybox=1.37.0-r32",
    "busybox-binsh=1.37.0-r32",
    "ssl_client=1.37.0-r32",
    "krb5-libs=1.22.3-r0",
    "libxml2=2.13.9-r5",
    "libxslt=1.1.43-r4",
    "libcrypto3=3.5.10-r0",
    "libssl3=3.5.10-r0",
    "zlib=1.4-r0",
)


def evaluate_image_osv_gate(
    expected_digests: dict[str, str],
    scan_results: dict[str, dict[str, Any]],
) -> tuple[str, list[str]]:
    """Oraculo estrito de DEP-SUP-005 para o gate local de imagens."""
    reasons: list[str] = []
    for svc in REQUIRED_SERVICES:
        expected_digest = expected_digests.get(svc)
        if not expected_digest or not re.fullmatch(r"sha256:[0-9a-f]{64}", expected_digest):
            reasons.append(f"{svc}: digest esperado ausente ou invalido")
            continue
        res = scan_results.get(svc)
        if not isinstance(res, dict):
            reasons.append(f"{svc}: resultado de varredura ausente")
            continue
        if res.get("oci_platform_manifest_digest") != expected_digest:
            reasons.append(
                f"{svc}: digest varrido ({res.get('oci_platform_manifest_digest')}) "
                f"diverge do digest do snapshot ({expected_digest})"
            )
        if not res.get("complete", False):
            reasons.append(f"{svc}: resultado incompleto ou erro operacional")
        exit_code = res.get("exit_code")
        if exit_code != 0:
            reasons.append(f"{svc}: scanner retornou exit {exit_code}")
        vuln_count = res.get("vuln_count")
        if vuln_count is None or int(vuln_count) > 0:
            reasons.append(f"{svc}: {vuln_count} achados encontrados")
    return ("Passou", []) if not reasons else ("Falhou", reasons)


# ---------------------------------------------------------------------------
# DEP-IMG-002 — Pins corretivos elegiveis e verificaveis
# ---------------------------------------------------------------------------


def test_dep_img_002_preflight_metadados_oficiais_e_carencia() -> None:
    """DEP-IMG-002: pre-voo registra fontes oficiais, UTC, carencia de 7 dias e bloqueios Go/SO."""
    assert PREFLIGHT_JSON.is_file(), f"Pre-voo ausente: {PREFLIGHT_JSON}"
    data = json.loads(PREFLIGHT_JSON.read_text(encoding="utf-8"))
    assert data["quarantine_days"] == 7
    for name, entry in data["base_images"].items():
        if entry.get("adopted"):
            assert entry.get("eligible_7d") is True, f"Base adotada sem carencia de 7 dias: {name}"
    assert data["base_images"]["node:22.24.0-bookworm-slim"]["adopted"] is False
    assert data["base_images"]["postgres:17.12-alpine"]["adopted"] is False
    assert data["base_images"]["postgres:17.12-alpine3.24"]["adopted"] is False
    assert data["debian12_packages"]["libc6=2.36-9+deb12u15"]["adopted"] is False
    assert data["debian12_packages"]["util-linux=1:2.38.1-5+deb12u4"]["adopted"] is False
    for binary in ("/usr/local/bin/gosu", "/usr/bin/age", "/usr/bin/age-inspect", "/usr/bin/age-keygen"):
        info = data["go_binaries_backup_preflight"][binary]
        assert info["blocked_in_scope"] is True
        assert re.fullmatch(r"[0-9a-f]{64}", info["sha256"])
        assert info["go_version"].startswith("go1.")


def test_dep_img_002_dockerfiles_fixam_bases_e_pins_corretivos_elegiveis() -> None:
    """DEP-IMG-002: bases por tag+digest, preservando majors/distros e aplicando apenas pins elegiveis."""
    api_text = API_DOCKERFILE.read_text(encoding="utf-8")
    worker_text = WORKER_DOCKERFILE.read_text(encoding="utf-8")
    web_text = WEB_DOCKERFILE.read_text(encoding="utf-8")
    backup_text = BACKUP_DOCKERFILE.read_text(encoding="utf-8")

    # Python 3.13.18 slim Bookworm (elegivel) nos estagios Python
    for name, text in (("api", api_text), ("worker", worker_text), ("web", web_text)):
        assert EXPECTED_PYTHON_BASE in text, f"{name}/Dockerfile deve fixar {EXPECTED_PYTHON_BASE}"
        assert "python:3.13.11-slim-bookworm" not in text, f"{name}/Dockerfile ainda usa 3.13.11"
        assert "trixie" not in text.lower(), f"{name}/Dockerfile nao pode trocar distribuicao para trixie"

    # Node 22.23.5 Bookworm slim preservado (22.24.0 nao elegivel)
    assert EXPECTED_NODE_BASE in web_text
    assert "node:22.24.0" not in web_text

    # Postgres 17.11 Alpine preservado (17.12 nao elegivel + contrato Compose)
    assert EXPECTED_POSTGRES_BASE in backup_text
    assert "postgres:17.12" not in backup_text
    assert EXPECTED_POSTGRES_BASE in COMPOSE_PROD.read_text(encoding="utf-8")

    # Pins Debian 12 elegiveis no runtime de api, worker e web (sem libc6 u15 / util-linux u4)
    for name, text in (("api", api_text), ("worker", worker_text), ("web", web_text)):
        for pin in ELIGIBLE_DEBIAN_PINS:
            assert pin in text, f"{name}/Dockerfile deve fixar pin elegivel {pin}"
        assert "2.36-9+deb12u15" not in text, f"{name}/Dockerfile nao pode adotar libc6 u15 (<7d)"
        assert "2.38.1-5+deb12u4" not in text, f"{name}/Dockerfile nao pode adotar util-linux u4 (<7d)"

    # Pins Alpine 3.24 elegiveis no backup (mantendo curl, jq, age fixados)
    for pin in ELIGIBLE_ALPINE_PINS:
        assert pin in backup_text, f"infra/backup/Dockerfile deve fixar pin elegivel {pin}"
    for pkg in ("curl=8.23.0-r0", "jq=1.8.2-r0", "age=1.3.2-r1"):
        assert pkg in backup_text, f"infra/backup/Dockerfile deve preservar {pkg}"


@pytest.mark.parametrize(
    ("service", "req_path"),
    [("api", API_MODELS_REQ), ("worker", WORKER_MODELS_REQ)],
)
def test_dep_img_002_models_requirements_filelock_433_com_hashes(service: str, req_path: Path) -> None:
    """DEP-IMG-002: ambos os models-requirements.txt usam filelock==4.3.3 com hashes SHA-256 oficiais."""
    text = req_path.read_text(encoding="utf-8")
    assert "filelock==4.2.11" not in text, f"{service} ainda fixa filelock==4.2.11"
    m = re.search(r"filelock==4\.3\.3\s*\\\n((?:\s+--hash=sha256:[0-9a-f]{64}\s*\\?\n)+)", text)
    assert m is not None, f"{service} nao contem bloco filelock==4.3.3 com hashes SHA-256"
    found_hashes = set(re.findall(r"--hash=sha256:([0-9a-f]{64})", m.group(1)))
    assert found_hashes == FILELOCK_433_HASHES, f"Hashes divergentes em {service}: {found_hashes}"


# ---------------------------------------------------------------------------
# DEP-IMG-003 — Compatibilidade do snapshot candidato
# ---------------------------------------------------------------------------


def test_dep_img_003_snapshot_candidato_compatibilidade_e_inventario() -> None:
    """DEP-IMG-003: digests OCI novos, nao-root, pip duplo, Go buildinfo, ausencia ADR-0022 e provas focais."""
    if not INVENTARIO_JSON.is_file():
        pytest.fail(f"Evidencia do snapshot candidato ainda nao gerada: {INVENTARIO_JSON}")

    preflight = json.loads(PREFLIGHT_JSON.read_text(encoding="utf-8"))
    inv = json.loads(INVENTARIO_JSON.read_text(encoding="utf-8"))

    images = inv["images"]
    for svc in REQUIRED_SERVICES:
        item = images[svc]
        digest = item["oci_platform_manifest_digest"]
        assert re.fullmatch(r"sha256:[0-9a-f]{64}", digest), f"Digest invalido em {svc}: {digest}"
        hist = preflight["historical_digests_t046"][svc]["oci_platform_manifest"]
        assert digest != hist, f"{svc} nao gerou novo artefato (digest igual ao historico T-046)"
        assert item["uid"] != 0, f"{svc} rodou como root"
        assert item["orjson_present"] is False, f"{svc} contem orjson"
        assert item["diskcache_present"] is False, f"{svc} contem diskcache"
        assert item["env_files_in_layers"] == 0, f"{svc} contem .env nas camadas"

    # Dois locais de pip em api e worker
    for svc in ("api", "worker"):
        pip_info = images[svc]["pip_locations"]
        assert pip_info["site_packages_version"] == "26.2.2"
        assert "pip-26.2.2-py3-none-any.whl" in pip_info["ensurepip_bundled_files"]

    # Go buildinfo lido diretamente dos binarios do backup
    go_bins = images["backup"]["go_binaries"]
    for binary in ("/usr/local/bin/gosu", "/usr/bin/age", "/usr/bin/age-inspect", "/usr/bin/age-keygen"):
        b = go_bins[binary]
        assert re.fullmatch(r"[0-9a-f]{64}", b["sha256"])
        assert b["go_version"].startswith("go1.")
        assert len(b["modules"]) >= 1

    # Provas focais vinculadas ao mesmo snapshot
    proofs = inv["functional_proofs"]
    assert proofs["openapi_web"]["status"] == "Passou"
    assert proofs["reranker_offline_api"]["status"] == "Passou"
    assert proofs["retrieval_init_api"]["status"] == "Passou"
    assert proofs["worker_imports_offline"]["status"] == "Passou"
    assert proofs["backup_restore_isolated"]["status"] == "Passou"
    assert proofs["compose_render_no_build"]["status"] == "Passou"
    assert proofs["compose_render_no_build"]["build_directives_count"] == 0
    for svc in REQUIRED_SERVICES:
        assert proofs["compose_render_no_build"]["digests_used"][svc] == images[svc]["oci_platform_manifest_digest"]


# ---------------------------------------------------------------------------
# DEP-SUP-005 — Varredura estrita por digest
# ---------------------------------------------------------------------------


def test_dep_sup_005_oraculo_estrito_cenarios_sinteticos() -> None:
    """DEP-SUP-005: somente 4 resultados completos, exit 0, 0 achados e digest exato aprovam o gate."""
    digests = {svc: f"sha256:{str(i) * 64}" for i, svc in enumerate(REQUIRED_SERVICES, start=1)}
    clean = {
        svc: {
            "oci_platform_manifest_digest": digests[svc],
            "complete": True,
            "exit_code": 0,
            "vuln_count": 0,
        }
        for svc in REQUIRED_SERVICES
    }
    status, reasons = evaluate_image_osv_gate(digests, clean)
    assert status == "Passou" and reasons == []

    # Cenario 2: qualquer achado (mesmo 1 Low) reprova
    with_one = json.loads(json.dumps(clean))
    with_one["web"]["exit_code"] = 1
    with_one["web"]["vuln_count"] = 1
    status, reasons = evaluate_image_osv_gate(digests, with_one)
    assert status == "Falhou" and any("web" in r for r in reasons)

    # Cenario 3a: digest divergente (ex.: historico) reprova
    wrong_digest = json.loads(json.dumps(clean))
    wrong_digest["api"]["oci_platform_manifest_digest"] = "sha256:" + "0" * 64
    status, reasons = evaluate_image_osv_gate(digests, wrong_digest)
    assert status == "Falhou" and any("diverge" in r for r in reasons)

    # Cenario 3b: resultado ausente ou incompleto reprova
    missing = json.loads(json.dumps(clean))
    del missing["backup"]
    status, reasons = evaluate_image_osv_gate(digests, missing)
    assert status == "Falhou" and any("backup" in r for r in reasons)


def test_dep_sup_005_matriz_osv_snapshot_candidato_integridade_e_gate() -> None:
    """DEP-SUP-005: confere vinculo de digest e avaliacao estrita da matriz OSV do snapshot candidato."""
    if not OSV_MATRIZ_JSON.is_file() or not INVENTARIO_JSON.is_file():
        pytest.fail(f"Matriz OSV ou inventario ausentes em {EVIDENCE_DIR}")

    preflight = json.loads(PREFLIGHT_JSON.read_text(encoding="utf-8"))
    inv = json.loads(INVENTARIO_JSON.read_text(encoding="utf-8"))
    matriz = json.loads(OSV_MATRIZ_JSON.read_text(encoding="utf-8"))

    expected_digests = {svc: inv["images"][svc]["oci_platform_manifest_digest"] for svc in REQUIRED_SERVICES}
    for svc in REQUIRED_SERVICES:
        entry = matriz["results"][svc]
        hist = preflight["historical_digests_t046"][svc]["oci_platform_manifest"]
        assert entry["oci_platform_manifest_digest"] != hist, f"{svc}: scanner repetido sobre digest historico"
        assert entry["oci_platform_manifest_digest"] == expected_digests[svc]
        assert (EVIDENCE_DIR / entry["raw_output_file"]).is_file()
        assert (EVIDENCE_DIR / entry["exit_file"]).is_file()

    gate_status, reasons = evaluate_image_osv_gate(expected_digests, matriz["results"])
    assert matriz["gate_status"] == gate_status, (
        f"Status registrado ({matriz['gate_status']}) diverge do oraculo estrito ({gate_status}): {reasons}"
    )
    # O oraculo do gate exige aprovacao limpa nas 4 imagens: falha se qualquer imagem tiver achado.
    assert gate_status == "Passou", f"Gate DEP-SUP-005 bloqueado por achados remanescentes: {reasons}"
