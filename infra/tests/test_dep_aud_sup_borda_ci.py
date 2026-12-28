"""Verificações comportamentais de DEP-AUD-001 (borda Caddy) e DEP-SUP-001 (C5/C6 — scanner OCI, promoção sem rebuild e 4 digests).

Plano R2 aprovado pelo humano (T-046, G3).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
from typing import Any

import httpx
import pytest
import yaml

from conftest import (
    BACKUP_SCRIPT,
    CADDYFILE,
    COMPOSE_DEV,
    COMPOSE_PROD,
    ENV_PROD_EXAMPLE,
    INFRA_DIR,
    REPO_ROOT,
    disposable_compose_project,
    find_free_port,
    resolve_compose_config,
    run_compose,
    sample_prod_env,
    write_env_file,
)

CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
OSV_LOCAL_ACTION = REPO_ROOT / ".github" / "actions" / "osv-scan" / "action.yml"
WEB_NPMRC = REPO_ROOT / "apps" / "web" / ".npmrc"
RUNBOOK_DEPLOY = REPO_ROOT / "docs" / "operacao" / "deploy.md"
RESTORE_HOST_SCRIPT = INFRA_DIR / "backup" / "restaurar-host.sh"

CADDY_IMAGE = (
    "docker.io/caddy:2.10.2-alpine"
    "@sha256:4c6e91c6ed0e2fa03efd5b44747b625fec79bc9cd06ac5235a779726618e530d"
)

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
DIGEST_VARS = (
    "API_IMAGE_DIGEST",
    "WORKER_IMAGE_DIGEST",
    "WEB_IMAGE_DIGEST",
    "BACKUP_IMAGE_DIGEST",
)
APP_COMPOSE_SERVICES = ("migrate", "api", "worker", "web", "backup")
ALL_FOUR_IMAGES = ("api", "worker", "web", "backup")

# Dublê de upstream exclusivamente no teste para validar o JSON de log real do Caddy (sem cliente/segredo real).
_CADDY_LOG_PROBE_SERVER = r"""
import http.server
import socketserver

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/probe-ok"):
            body = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header(
                "Set-Cookie",
                "__Host-probe=canary-setcookie-006; Path=/; HttpOnly; Secure; SameSite=Lax",
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = b'{"detail":"not found"}'
        self.send_response(404)
        self.send_header("Content-Type", "application/json")
        self.send_header(
            "Set-Cookie",
            "__Host-probe=canary-setcookie-006; Path=/; HttpOnly; Secure; SameSite=Lax",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

Server(("0.0.0.0", 8000), Handler).serve_forever()
"""

_WEB_DUMMY_SERVER = r"""
import http.server
import socketserver

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

Server(("0.0.0.0", 3000), Handler).serve_forever()
"""


def _load_ci() -> dict[str, Any]:
    assert CI_WORKFLOW.is_file(), f"Workflow ausente: {CI_WORKFLOW.relative_to(REPO_ROOT)}"
    data = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _parse_env_example(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        assert sep == "=", f"Linha inválida em {path.name}: {raw_line!r}"
        entries[key.strip()] = value.strip()
    return entries


def _iter_strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        out: list[str] = []
        for k, v in obj.items():
            out.extend(_iter_strings(k))
            out.extend(_iter_strings(v))
        return out
    if isinstance(obj, list):
        out = []
        for item in obj:
            out.extend(_iter_strings(item))
        return out
    return []


# ---------------------------------------------------------------------------
# C1 (DEP-AUD-001 — Caddy: caddy adapt + log JSON real sanitizado + runbook)
# ---------------------------------------------------------------------------


def test_c1_caddy_adapt_compila_rotacao_e_remocao_de_grupos() -> None:
    """DEP-AUD-001 (C1): `caddy adapt` compila rotação em arquivo e remoção dos grupos sensíveis sem `log_credentials`."""
    proc = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "-e",
            "SITE_ADDRESS=localhost",
            "-e",
            "ACME_EMAIL=operacao@example.invalid",
            "-e",
            "CADDY_TLS=internal",
            "-v",
            f"{CADDYFILE}:/etc/caddy/Caddyfile:ro",
            CADDY_IMAGE,
            "caddy",
            "adapt",
            "--config",
            "/etc/caddy/Caddyfile",
            "--adapter",
            "caddyfile",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, f"`caddy adapt` falhou:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    cfg = json.loads(proc.stdout)

    # log_credentials não pode estar ativo em nenhum servidor HTTP
    http_servers = (cfg.get("apps", {}).get("http", {}).get("servers") or {})
    assert http_servers, "Configuração compilada do Caddy não define servidores HTTP"
    for srv_name, srv_cfg in http_servers.items():
        logs_cfg = srv_cfg.get("logs") or {}
        assert logs_cfg.get("should_log_credentials") is not True, (
            f"Servidor Caddy {srv_name} habilitou log_credentials"
        )

    # Log compilado usa writer file com rotação/retenção e encoder filter -> json removendo grupos sensíveis
    logging_logs = (cfg.get("logging") or {}).get("logs") or {}
    file_logs = [
        log_cfg
        for log_cfg in logging_logs.values()
        if isinstance(log_cfg, dict)
        and (log_cfg.get("writer") or {}).get("output") == "file"
    ]
    assert file_logs, f"Nenhum log com writer `file` encontrado na saída compilada: {logging_logs}"

    log_cfg = file_logs[0]
    writer = log_cfg["writer"]
    assert writer.get("filename") == "/var/log/caddy/access.log"
    assert int(writer.get("roll_size_mb") or 0) > 0, f"roll_size ausente: {writer}"
    assert int(writer.get("roll_keep") or 0) > 0, f"roll_keep ausente: {writer}"
    assert int(writer.get("roll_keep_days") or 0) > 0, f"roll_keep_for ausente: {writer}"

    encoder = log_cfg.get("encoder") or {}
    assert encoder.get("format") == "filter"
    assert (encoder.get("wrap") or {}).get("format") == "json"

    fields = encoder.get("fields") or {}
    for group in (
        "request>headers",
        "resp_headers",
        "request>remote_ip",
        "request>client_ip",
    ):
        assert (fields.get(group) or {}).get("filter") == "delete", (
            f"Filtro compilado deve remover `{group}` com `delete`; encontrado: {fields.get(group)!r}"
        )
    uri_filter = fields.get("request>uri") or {}
    assert uri_filter.get("filter") in ("regexp", "query", "delete"), (
        f"Filtro compilado deve sanitizar `request>uri` (query string); encontrado: {uri_filter!r}"
    )


def test_c1_caddy_real_emite_json_sanitizado_sem_canarios_em_nenhum_campo(tmp_path: Path) -> None:
    """DEP-AUD-001 (C1): prova real com Caddy 2.10.2 e canários inertes — nenhum cabeçalho, IP ou query vaza no JSON."""
    http_port = find_free_port()
    https_port = find_free_port()
    env = sample_prod_env(SITE_ADDRESS="localhost", CADDY_TLS="internal")
    env_file = write_env_file(tmp_path, env)

    override_path = tmp_path / "override-caddy-log-probe.yaml"
    override_doc = {
        "services": {
            "caddy": {
                "ports": [
                    f"127.0.0.1:{http_port}:80",
                    f"127.0.0.1:{https_port}:443",
                ],
                "networks": ["edge", "public"],
            },
            "api": {
                "image": "python:3.13-slim",
                "command": ["python", "-u", "-c", _CADDY_LOG_PROBE_SERVER],
                "depends_on": {},
                "networks": ["edge"],
                "healthcheck": {
                    "test": [
                        "CMD",
                        "python",
                        "-c",
                        "import urllib.request; assert urllib.request.urlopen('http://127.0.0.1:8000/probe-ok').status == 200",
                    ],
                    "interval": "2s",
                    "timeout": "3s",
                    "retries": 15,
                    "start_period": "1s",
                },
            },
            "web": {
                "image": "python:3.13-slim",
                "command": ["python", "-u", "-c", _WEB_DUMMY_SERVER],
                "depends_on": {},
                "networks": ["edge"],
                "healthcheck": {
                    "test": [
                        "CMD",
                        "python",
                        "-c",
                        "import urllib.request; assert urllib.request.urlopen('http://127.0.0.1:3000/').status == 200",
                    ],
                    "interval": "2s",
                    "timeout": "3s",
                    "retries": 15,
                    "start_period": "1s",
                },
            },
        },
        "networks": {
            "edge": {
                "driver": "bridge",
                "internal": True,
            },
        },
    }
    raw_override = yaml.safe_dump(override_doc, sort_keys=False)
    raw_override = raw_override.replace("ports:\n", "ports: !override\n")
    raw_override = raw_override.replace("depends_on: {}\n", "depends_on: !override {}\n")
    raw_override = raw_override.replace("networks:\n    - edge\n    - public\n", "networks: !override\n    - edge\n    - public\n")
    raw_override = raw_override.replace("networks:\n    - edge\n", "networks: !override\n    - edge\n")
    raw_override = raw_override.replace("  edge:\n    driver: bridge\n    internal: true\n", "  edge: !override\n    driver: bridge\n    internal: true\n")
    override_path.write_text(raw_override, encoding="utf-8")

    canaries = {
        "cookie": "canary-cookie-001",
        "csrf": "canary-csrf-002",
        "filename": "canary-file-003.pdf",
        "auth": "canary-auth-004",
        "query": "canary-query-005",
        "set_cookie": "canary-setcookie-006",
    }

    with disposable_compose_project("dep-aud", env_file, extra_files=(override_path,)) as project:
        up = run_compose(
            env_file,
            ["up", "-d", "--wait", "caddy"],
            project=project,
            extra_files=(override_path,),
            check=False,
            timeout=180,
        )
        assert up.returncode == 0, f"Subida do Caddy falhou:\nSTDOUT:\n{up.stdout}\nSTDERR:\n{up.stderr}"

        ca_cert = tmp_path / "caddy-root.crt"
        for _ in range(15):
            ca_proc = run_compose(
                env_file,
                ["exec", "-T", "caddy", "cat", "/data/caddy/pki/authorities/local/root.crt"],
                project=project,
                extra_files=(override_path,),
                check=False,
                timeout=15,
            )
            if ca_proc.returncode == 0 and "BEGIN CERTIFICATE" in ca_proc.stdout:
                ca_cert.write_text(ca_proc.stdout, encoding="utf-8")
                break
            time.sleep(0.5)
        assert ca_cert.is_file(), "Não foi possível obter a CA interna do Caddy"

        headers = {
            "Cookie": f"__Host-probe={canaries['cookie']}",
            "X-CSRF-Token": canaries["csrf"],
            "X-File-Name": canaries["filename"],
            "Authorization": f"Bearer {canaries['auth']}",
        }
        with httpx.Client(verify=str(ca_cert), timeout=20.0) as client:
            r_ok = client.get(
                f"https://localhost:{https_port}/api/probe-ok?probe={canaries['query']}",
                headers=headers,
            )
            assert r_ok.status_code == 200
            assert canaries["set_cookie"] in r_ok.headers.get("set-cookie", "")

            r_404 = client.get(
                f"https://localhost:{https_port}/api/missing-doc?probe={canaries['query']}",
                headers=headers,
            )
            assert r_404.status_code == 404

        log_lines: list[str] = []
        for _ in range(10):
            log_proc = run_compose(
                env_file,
                ["exec", "-T", "caddy", "cat", "/var/log/caddy/access.log"],
                project=project,
                extra_files=(override_path,),
                check=False,
                timeout=15,
            )
            if log_proc.returncode == 0:
                log_lines = [ln for ln in log_proc.stdout.splitlines() if ln.strip()]
                if len(log_lines) >= 2:
                    break
            time.sleep(0.3)

        assert len(log_lines) >= 2, f"Esperado >= 2 eventos JSON em /var/log/caddy/access.log; obtido: {log_lines!r}"

        statuses_seen: set[int] = set()
        uris_seen: list[str] = []
        for raw_line in log_lines:
            event = json.loads(raw_line)
            assert isinstance(event, dict)
            statuses_seen.add(int(event.get("status", 0)))

            req = event.get("request") or {}
            assert "headers" not in req, f"request.headers não foi removido do JSON: {event}"
            assert "resp_headers" not in event, f"resp_headers não foi removido do JSON: {event}"
            assert "remote_ip" not in req, f"request.remote_ip não foi removido do JSON: {event}"
            assert "client_ip" not in req, f"request.client_ip não foi removido do JSON: {event}"

            uri = str(req.get("uri") or "")
            uris_seen.append(uri)
            assert "?" not in uri, f"Query string permaneceu em request.uri: {uri!r}"

            all_strings = "\n".join(_iter_strings(event))
            for label, val in canaries.items():
                assert val not in raw_line and val not in all_strings, (
                    f"Canário {label!r} vazou no evento JSON do Caddy"
                )

        assert {200, 404}.issubset(statuses_seen), f"Status 200 e 404 não observados no log: {statuses_seen}"
        assert any("/api/probe-ok" in u for u in uris_seen), f"Path /api/probe-ok ausente nos eventos: {uris_seen}"
        assert any("/api/missing-doc" in u for u in uris_seen), f"Path /api/missing-doc ausente nos eventos: {uris_seen}"


def test_c1_runbook_descreve_limites_reais_retencao_e_alerta_externo() -> None:
    """DEP-AUD-001 (C1): runbook documenta limites reais do filewriter, rotação externa em baixo tráfego, alerta externo sem IP na borda e --build local."""
    text = RUNBOOK_DEPLOY.read_text(encoding="utf-8")
    lower = text.lower()

    assert "/var/log/caddy/access.log" in text
    assert "rotacionado" in lower and ("arquivo ativo" in lower or "ativo" in lower), (
        "Runbook deve esclarecer que `roll_keep_for` só expira arquivos já rotacionados (não o arquivo ativo)"
    )
    assert "roll_keep" in lower and ("encurtar" in lower or "reduzir" in lower), (
        "Runbook deve esclarecer que `roll_keep` pode encurtar a janela temporal sob alto tráfego"
    )
    assert "caddy reload" not in lower, (
        "Runbook não deve sugerir `caddy reload` como mecanismo de expiração temporal do arquivo ativo"
    )
    assert "copytruncate" in lower or "logrotate" in lower, (
        "Runbook deve documentar rotação externa real (ex.: logrotate/copytruncate) para baixo tráfego"
    )
    assert ("monitoramento externo" in lower or "externo" in lower) and "não há" in lower, (
        "Runbook deve deixar explícito que não há motor/agente de alerta instalado na pilha básica"
    )
    assert "origin_key" in text and "sem ip" in lower, (
        "Runbook deve distinguir eventos agregados sem IP na borda da correlação por origin_key (HMAC) na API"
    )
    assert "up -d --build --wait" in text, (
        "Seção 4.4 do runbook deve usar `up -d --build --wait` na prova local com compose.dev.yaml"
    )
    assert "promoção atômica" not in lower, (
        "Runbook não deve prometer atomicidade de tags no GHCR"
    )
    for code in ("429", "401", "403", "404"):
        assert code in text, f"Runbook deve incluir limiar de alerta cobrindo status {code}"


# ---------------------------------------------------------------------------
# C5 / C6 (DEP-SUP-001 — scanner OCI por digest, candidata -> promoção sem rebuild)
# ---------------------------------------------------------------------------


def test_c5_c6_ci_grafo_scanner_oci_candidata_e_promocao_sem_rebuild(tmp_path: Path) -> None:
    """DEP-SUP-001 (C5/C6): scanner OCI por digest, artefatos visíveis com erro em ausência, validação prévia dos 4 digests antes de promover e sem rebuild."""
    ci = _load_ci()
    jobs: dict[str, dict[str, Any]] = ci["jobs"]

    # 1. Toda invocação do OSV-Scanner usa a action local de container OCI fixada por digest (sem wrapper externo por tag)
    assert OSV_LOCAL_ACTION.is_file(), f"Action local do OSV-Scanner ausente: {OSV_LOCAL_ACTION.relative_to(REPO_ROOT)}"
    action_cfg = yaml.safe_load(OSV_LOCAL_ACTION.read_text(encoding="utf-8"))
    runs_cfg = action_cfg.get("runs") or {}
    assert runs_cfg.get("using") == "docker"
    action_img = str(runs_cfg.get("image") or "")
    assert action_img.startswith("docker://ghcr.io/google/osv-scanner-action") and "@sha256:" in action_img, (
        f"Action local deve fixar a imagem OCI do OSV-Scanner por digest: {action_img!r}"
    )
    _, img_digest = action_img.rsplit("@", 1)
    assert SHA256_DIGEST_RE.match(img_digest), f"Digest inválido na action local do scanner: {img_digest!r}"
    assert runs_cfg.get("entrypoint") in ("/root/osv-scanner", "/bin/sh"), (
        f"Action local deve invocar `/root/osv-scanner` diretamente (sem exit_code_redirect.sh): {runs_cfg!r}"
    )
    assert "/root/osv-scanner" in yaml.safe_dump(runs_cfg) and "exit_code_redirect" not in yaml.safe_dump(runs_cfg), (
        "Action local deve executar `/root/osv-scanner` diretamente para falhar fechado inclusive em exit 128"
    )

    scanner_steps: list[tuple[str, dict[str, Any]]] = []
    for job_id, job in jobs.items():
        for step in job.get("steps", []) or []:
            if not isinstance(step, dict):
                continue
            uses = str(step.get("uses") or "")
            if "osv-scan" in uses or "osv-scanner" in uses:
                scanner_steps.append((job_id, step))

    assert scanner_steps, "CI deve invocar o OSV-Scanner"
    for job_id, step in scanner_steps:
        uses = str(step.get("uses") or "")
        assert uses == "./.github/actions/osv-scan", (
            f"Scanner em {job_id} deve invocar `./.github/actions/osv-scan` (fixado por digest OCI): {uses!r}"
        )
        with_cfg = step.get("with") or {}
        assert "scan-args" not in with_cfg, (
            f"Step do scanner em {job_id} não deve usar `with.scan-args`; use `with.args`"
        )
        assert isinstance(with_cfg.get("args"), str) and with_cfg["args"].strip(), (
            f"Step do scanner em {job_id} deve passar `with.args`"
        )

    # 2. Job de lockfiles cobre uv.lock e apps/web/package-lock.json
    lockfile_jobs = {
        job_id
        for job_id, step in scanner_steps
        if "uv.lock" in str((step.get("with") or {}).get("args") or "")
        and "apps/web/package-lock.json" in str((step.get("with") or {}).get("args") or "")
    }
    assert lockfile_jobs, "CI deve varrer `uv.lock` e `apps/web/package-lock.json` via scanner OCI por digest"

    # 3. Job build-images varre as 4 imagens (api, worker, web, backup) sem push
    build_job = jobs["build-images"]
    build_matrix = {
        e["name"] for e in (build_job.get("strategy", {}).get("matrix", {}).get("include") or [])
    }
    assert set(ALL_FOUR_IMAGES).issubset(build_matrix)
    assert any(
        job_id == "build-images" and "scan image --archive" in str((s.get("with") or {}).get("args") or "")
        for job_id, s in scanner_steps
    ), "build-images deve varrer o arquivo .tar exportado de cada imagem"

    # 4. Separação entre publish-candidates (tag candidata + varredura do digest publicado) e promote-release (sem rebuild)
    assert "publish-candidates" in jobs, "CI deve declarar job `publish-candidates` para tags candidatas"
    assert "promote-release" in jobs, "CI deve declarar job `promote-release` para promoção pós-varredura"

    cand_job = jobs["publish-candidates"]
    cand_needs = set(cand_job.get("needs") or [])
    assert lockfile_jobs & cand_needs and "build-images" in cand_needs

    cand_steps = cand_job.get("steps") or []
    build_idx = next(
        (i for i, s in enumerate(cand_steps) if "docker/build-push-action" in str(s.get("uses") or "")),
        None,
    )
    assert build_idx is not None
    build_with = cand_steps[build_idx].get("with") or {}
    assert build_with.get("push") is True
    assert build_with.get("sbom") is True
    prov = build_with.get("provenance")
    assert prov is True or (isinstance(prov, str) and prov.strip().lower() not in ("", "false"))

    cand_tags = str(build_with.get("tags") or "")
    assert ":candidate-" in cand_tags, f"publish-candidates deve publicar em tag candidata: {cand_tags!r}"
    assert ":latest" not in cand_tags, f"publish-candidates não pode publicar :latest antes da promoção: {cand_tags!r}"

    # Depois do push candidato, deve puxar pelo digest, salvar e varrer com o scanner OCI por digest antes do upload do digest
    pull_save_idx = next(
        (
            i
            for i, s in enumerate(cand_steps)
            if i > build_idx
            and "docker pull" in str(s.get("run") or "")
            and "docker save" in str(s.get("run") or "")
            and "outputs.digest" in yaml.safe_dump(s)
        ),
        None,
    )
    assert pull_save_idx is not None, "publish-candidates deve fazer docker pull pelo digest publicado e docker save"

    scan_cand_idx = next(
        (
            i
            for i, s in enumerate(cand_steps)
            if i > pull_save_idx
            and str(s.get("uses") or "") == "./.github/actions/osv-scan"
            and "scan image --archive" in str((s.get("with") or {}).get("args") or "")
        ),
        None,
    )
    assert scan_cand_idx is not None, "publish-candidates deve varrer o artefato exato puxado pelo digest"

    upload_idx = next(
        (
            i
            for i, s in enumerate(cand_steps)
            if i > scan_cand_idx and "actions/upload-artifact@" in str(s.get("uses") or "")
        ),
        None,
    )
    assert upload_idx is not None, "publish-candidates deve exportar o digest verificado somente após a varredura"
    upload_with = cand_steps[upload_idx].get("with") or {}
    upload_path = str(upload_with.get("path") or "").strip()
    assert upload_path and not any(part.startswith(".") for part in Path(upload_path).parts), (
        f"upload-artifact não pode usar caminho oculto (.* é excluído por padrão): {upload_path!r}"
    )
    assert upload_with.get("if-no-files-found") == "error", (
        f"upload-artifact deve declarar `if-no-files-found: error`: {upload_with!r}"
    )

    # 5. promote-release: sem matrix, depende de publish-candidates, sem build, valida os 4 ANTES de promover via imagetools create
    prom_job = jobs["promote-release"]
    assert "strategy" not in prom_job, "promote-release deve rodar uma única vez após todas as 4 varreduras (sem matrix)"
    assert "publish-candidates" in set(prom_job.get("needs") or [])
    prom_blob = yaml.safe_dump(prom_job)
    assert "docker/build-push-action" not in prom_blob and "docker build " not in prom_blob, (
        "promote-release não pode reconstruir imagens"
    )
    assert "atômica" not in prom_blob.lower() and "atomica" not in prom_blob.lower(), (
        "promote-release não deve prometer atomicidade de tags no GHCR"
    )
    assert "imagetools create" in prom_blob, "promote-release deve promover os 4 digests com `docker buildx imagetools create`"
    for var in DIGEST_VARS:
        assert var in prom_blob, f"promote-release deve declarar {var} no resumo final"

    # 6. Prova comportamental real do script shell de promote-release contra stub de `docker`
    prom_run_steps = [
        s for s in (prom_job.get("steps") or [])
        if isinstance(s, dict) and "imagetools create" in str(s.get("run") or "")
    ]
    assert len(prom_run_steps) == 1
    prom_script = str(prom_run_steps[0]["run"])

    bin_dir = tmp_path / "prom-bin"
    bin_dir.mkdir()
    docker_log = tmp_path / "prom-docker.jsonl"
    fake_docker = bin_dir / "docker"
    fake_docker.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        f"with open({str(docker_log)!r}, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    os.chmod(fake_docker, stat.S_IRWXU)

    def _run_promote(files: dict[str, str]) -> tuple[subprocess.CompletedProcess[str], list[list[str]], str]:
        work = tmp_path / f"prom-case-{len(files)}-{abs(hash(tuple(sorted(files.items())))) % 100000}"
        dig_dir = work / "digests"
        dig_dir.mkdir(parents=True, exist_ok=True)
        for fname, content in files.items():
            (dig_dir / fname).write_text(content, encoding="utf-8")
        summary = work / "summary.md"
        summary.write_text("", encoding="utf-8")
        docker_log.unlink(missing_ok=True)
        sub_env = os.environ.copy()
        sub_env.update(
            {
                "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
                "COMMIT_SHA": "b" * 40,
                "GITHUB_STEP_SUMMARY": str(summary),
            }
        )
        proc = subprocess.run(
            ["bash", "-c", prom_script],
            cwd=work,
            env=sub_env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        calls = (
            [json.loads(ln) for ln in docker_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if docker_log.is_file()
            else []
        )
        return proc, calls, summary.read_text(encoding="utf-8")

    valid_files = {
        "digest-api.txt": "sha256:" + "1" * 64 + "\n",
        "digest-worker.txt": "sha256:" + "2" * 64 + "\n",
        "digest-web.txt": "sha256:" + "3" * 64 + "\n",
        "digest-backup.txt": "sha256:" + "4" * 64 + "\n",
    }

    # Negativo A: 1 arquivo ausente -> falha sem promover nenhuma imagem
    missing_one = {k: v for k, v in valid_files.items() if k != "digest-web.txt"}
    p_miss, calls_miss, _ = _run_promote(missing_one)
    assert p_miss.returncode != 0, "promote-release deveria falhar quando falta 1 artefato de digest"
    assert calls_miss == [], f"promote-release promoveu imagem apesar de artefato ausente: {calls_miss}"

    # Negativo B: 3 digests válidos + 1 inválido -> falha sem promover nenhuma imagem (valida todos os 4 ANTES)
    bad_one = {**valid_files, "digest-web.txt": "latest\n"}
    p_bad, calls_bad, _ = _run_promote(bad_one)
    assert p_bad.returncode != 0, "promote-release deveria falhar quando 1 digest é inválido"
    assert calls_bad == [], f"promote-release promoveu imagem antes de validar todos os 4 digests: {calls_bad}"

    # Positivo: 4 digests válidos -> promove os 4 via imagetools create e grava resumo completo
    p_ok, calls_ok, summary_txt = _run_promote(valid_files)
    assert p_ok.returncode == 0, f"promote-release falhou com 4 digests válidos:\n{p_ok.stdout}\n{p_ok.stderr}"
    assert len(calls_ok) == 4, f"Esperado 4 chamadas `imagetools create`, obtido: {calls_ok}"
    for svc, dig in (
        ("api", "sha256:" + "1" * 64),
        ("worker", "sha256:" + "2" * 64),
        ("web", "sha256:" + "3" * 64),
        ("backup", "sha256:" + "4" * 64),
    ):
        assert any(
            "imagetools" in c and "create" in c and f"ghcr.io/caiquesbrito/training-system/{svc}@{dig}" in c
            for c in calls_ok
        ), f"Promoção de {svc}@{dig} não observada em {calls_ok}"
    for var in DIGEST_VARS:
        assert f"{var}=sha256:" in summary_txt, f"{var} ausente no GITHUB_STEP_SUMMARY: {summary_txt}"

    actionlint = shutil.which("actionlint")
    if actionlint:
        res = subprocess.run([actionlint, str(CI_WORKFLOW)], cwd=REPO_ROOT, capture_output=True, text=True, check=False)
        assert res.returncode == 0, f"actionlint falhou:\n{res.stdout}\n{res.stderr}"


def test_c5_npmrc_carencia_e_rotina_no_runbook() -> None:
    """DEP-SUP-001 (C5): apps/web/.npmrc com data >= 2026-11-26 e rotina de atualização documentada no runbook."""
    npmrc_text = WEB_NPMRC.read_text(encoding="utf-8")
    m = re.search(r"^\s*before\s*=\s*(\d{4}-\d{2}-\d{2})\s*$", npmrc_text, flags=re.MULTILINE)
    assert m, "apps/web/.npmrc deve declarar `before=AAAA-MM-DD`"
    assert m.group(1) >= "2026-11-26", f"Data `before=` desatualizada: {m.group(1)}"

    runbook_text = RUNBOOK_DEPLOY.read_text(encoding="utf-8")
    assert "apps/web/.npmrc" in runbook_text and "before=" in runbook_text


# ---------------------------------------------------------------------------
# C6 (DEP-SUP-001 — compose por digest, backup/restaurar-host com 4 digests)
# ---------------------------------------------------------------------------


def test_c6_compose_prod_puro_exige_digests_sem_build_e_passa_digests_ao_backup(tmp_path: Path) -> None:
    """DEP-SUP-001 (C6): compose.prod.yaml puro sem `build:`, exige os 4 *_IMAGE_DIGEST e os passa ao serviço backup."""
    raw = yaml.safe_load(COMPOSE_PROD.read_text(encoding="utf-8"))
    for svc_name, svc_cfg in raw["services"].items():
        assert "build" not in svc_cfg, f"Serviço {svc_name!r} em compose.prod.yaml não pode ter `build:`"

    resolved = resolve_compose_config(tmp_path, profiles=("ops",))
    services = resolved["services"]
    for svc_name in APP_COMPOSE_SERVICES:
        image = str(services[svc_name].get("image") or "")
        assert re.search(r"@sha256:[0-9a-f]{64}$", image), (
            f"Serviço {svc_name!r} deve usar digest @sha256:<64 hex>: {image!r}"
        )

    backup_env = services["backup"].get("environment") or {}
    sample = sample_prod_env()
    for var in DIGEST_VARS:
        assert backup_env.get(var) == sample[var], f"Serviço backup deve receber {var} em environment"

    # Omitir qualquer *_IMAGE_DIGEST falha em docker compose config nomeando a variável
    for missing_digest in DIGEST_VARS:
        env = sample_prod_env(**{missing_digest: None})
        env_file = write_env_file(tmp_path, env, name=f".env.missing.{missing_digest}")
        res = run_compose(env_file, ["config"], profiles=("ops",), check=False, timeout=60)
        combined = f"{res.stdout}\n{res.stderr}"
        assert res.returncode != 0, f"compose.prod.yaml aceitou ausência de {missing_digest}"
        assert missing_digest in combined, f"Erro não nomeou {missing_digest}:\n{combined}"

    # Override de dev adiciona build: apenas quando combinado explicitamente
    assert COMPOSE_DEV.is_file()
    dev_env_file = write_env_file(tmp_path, sample, name=".env.dev")
    dev_res = run_compose(dev_env_file, ["config"], extra_files=(COMPOSE_DEV,), profiles=("ops",), check=False, timeout=60)
    assert dev_res.returncode == 0, f"compose com COMPOSE_DEV falhou:\n{dev_res.stdout}\n{dev_res.stderr}"
    merged = yaml.safe_load(dev_res.stdout)
    for svc_name in APP_COMPOSE_SERVICES:
        assert "build" in merged["services"][svc_name]

    # .env.production.example documenta os 4 digests vazios
    entries = _parse_env_example(ENV_PROD_EXAMPLE)
    for var in DIGEST_VARS:
        assert var in entries and entries[var] == ""


def test_c6_restaurar_host_falha_fechado_sem_derrubar_pilha_e_repassa_quatro_digests(tmp_path: Path) -> None:
    """DEP-SUP-001 (C6): restaurar-host.sh recusa manifesto sem/com digests inválidos antes do down (sem fallback por tag) e repassa os 4 digests no up final."""
    # Cria stub gravador de `docker` em PATH temporário (dublê dentro do teste)
    bin_dir = tmp_path / "fake-bin"
    bin_dir.mkdir()
    docker_log = tmp_path / "docker-calls.jsonl"
    fake_docker = bin_dir / "docker"
    fake_docker.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        f"log_path = {str(docker_log)!r}\n"
        "entry = {\n"
        "    'argv': sys.argv[1:],\n"
        "    'env': {\n"
        "        k: os.environ.get(k)\n"
        "        for k in ('IMAGE_TAG', 'API_IMAGE_DIGEST', 'WORKER_IMAGE_DIGEST', 'WEB_IMAGE_DIGEST', 'BACKUP_IMAGE_DIGEST')\n"
        "        if k in os.environ\n"
        "    },\n"
        "}\n"
        "with open(log_path, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(entry) + '\\n')\n"
        "args = sys.argv[1:]\n"
        "if 'config' in args and '--format' in args:\n"
        "    print('{\\n  \"name\": \"ts-stub-proj\"\\n}')\n"
        "elif len(args) >= 2 and args[0] == 'volume' and args[1] == 'inspect':\n"
        "    sys.exit(1)\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    os.chmod(fake_docker, stat.S_IRWXU)

    key_file = tmp_path / "dummy.key"
    key_file.write_text("AGE-SECRET-KEY-1DUMMY\n", encoding="utf-8")
    # ENV_FILE começa com digests de uma "versão nova" para provar que rollback não mistura conjuntos e persiste os restaurados
    newer_env = sample_prod_env(
        IMAGE_TAG="f" * 40,
        API_IMAGE_DIGEST="sha256:" + "a" * 64,
        WORKER_IMAGE_DIGEST="sha256:" + "b" * 64,
        WEB_IMAGE_DIGEST="sha256:" + "c" * 64,
        BACKUP_IMAGE_DIGEST="sha256:" + "d" * 64,
    )
    env_file = write_env_file(tmp_path, newer_env, name=".env.restore-stub")
    initial_env_bytes = env_file.read_bytes()
    backups_dir = tmp_path / "backups"
    backups_dir.mkdir()

    def _run_restore(backup_name: str, manifest: dict[str, Any]) -> tuple[subprocess.CompletedProcess[str], list[dict[str, Any]]]:
        docker_log.unlink(missing_ok=True)
        bdir = backups_dir / backup_name
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        sub_env = os.environ.copy()
        sub_env.update(
            {
                "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
                "ENV_FILE": str(env_file),
                "BACKUP_HOST_DIR": str(backups_dir),
                "BACKUP_AGE_IDENTITY_FILE": str(key_file),
                "CONFIRM_WIPE_VOLUMES": "SIM",
            }
        )
        proc = subprocess.run(
            [str(RESTORE_HOST_SCRIPT), backup_name],
            cwd=REPO_ROOT,
            env=sub_env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        calls = (
            [json.loads(ln) for ln in docker_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if docker_log.is_file()
            else []
        )
        return proc, calls

    valid_sha40 = "a" * 40
    valid_digests = {
        "api": "sha256:" + "1" * 64,
        "worker": "sha256:" + "2" * 64,
        "web": "sha256:" + "3" * 64,
        "backup": "sha256:" + "4" * 64,
    }

    # 1. Manifesto legado (só image_tag SHA-40, sem image_digests): falha fechado sem fallback, sem down/rm e sem tocar em ENV_FILE
    proc_legacy, calls_legacy = _run_restore(
        "20261202T010000Z",
        {"image_tag": valid_sha40, "files": {}},
    )
    assert proc_legacy.returncode != 0, "restaurar-host.sh deveria recusar manifesto legado sem image_digests"
    assert not any("down" in c["argv"] or "rm" in c["argv"] for c in calls_legacy), (
        f"restaurar-host.sh derrubou pilha/volume apesar de manifesto legado sem digests: {calls_legacy}"
    )
    assert env_file.read_bytes() == initial_env_bytes, "ENV_FILE foi alterado apesar da falha em manifesto legado"

    # 2. Manifesto com 1 digest inválido: falha fechado sem down/rm e sem tocar em ENV_FILE
    bad_digests = {**valid_digests, "web": "latest"}
    proc_bad, calls_bad = _run_restore(
        "20261202T020000Z",
        {"image_tag": valid_sha40, "image_digests": bad_digests, "files": {}},
    )
    assert proc_bad.returncode != 0, "restaurar-host.sh deveria recusar digest inválido"
    assert not any("down" in c["argv"] or "rm" in c["argv"] for c in calls_bad), (
        f"restaurar-host.sh derrubou pilha/volume apesar de digest inválido: {calls_bad}"
    )
    assert env_file.read_bytes() == initial_env_bytes, "ENV_FILE foi alterado apesar de digest inválido"

    # 3. Manifesto completo com 4 digests válidos: usa BACKUP_IMAGE_DIGEST restaurado no próprio backup, persiste em ENV_FILE (0600) e sobe com os 4 digests
    proc_ok, calls_ok = _run_restore(
        "20261202T030000Z",
        {"image_tag": valid_sha40, "image_digests": valid_digests, "files": {}},
    )
    assert proc_ok.returncode == 0, (
        f"restaurar-host.sh falhou com manifesto completo:\nSTDOUT:\n{proc_ok.stdout}\nSTDERR:\n{proc_ok.stderr}"
    )

    restore_runs = [c for c in calls_ok if "restaurar.sh" in c["argv"]]
    assert restore_runs, f"Invocação de `backup restaurar.sh` não observada: {calls_ok}"
    assert restore_runs[0]["env"].get("BACKUP_IMAGE_DIGEST") == valid_digests["backup"], (
        f"Contêiner backup na restauração não usou o BACKUP_IMAGE_DIGEST do manifesto: {restore_runs[0]['env']}"
    )

    final_ups = [c for c in calls_ok if c["argv"][-3:] == ["up", "-d", "--wait"]]
    assert final_ups, f"Invocação final `up -d --wait` não observada: {calls_ok}"
    final_env = final_ups[-1]["env"]
    assert final_env.get("API_IMAGE_DIGEST") == valid_digests["api"]
    assert final_env.get("WORKER_IMAGE_DIGEST") == valid_digests["worker"]
    assert final_env.get("WEB_IMAGE_DIGEST") == valid_digests["web"]
    assert final_env.get("BACKUP_IMAGE_DIGEST") == valid_digests["backup"]
    assert final_env.get("IMAGE_TAG") == valid_sha40

    # ENV_FILE persistido com os 4 digests + IMAGE_TAG restaurados, modo 0600 e demais segredos preservados
    assert (os.stat(env_file).st_mode & 0o777) == 0o600, "ENV_FILE perdeu permissão 0600 após restauração"
    persisted = _parse_env_example(env_file)
    assert persisted.get("IMAGE_TAG") == valid_sha40
    assert persisted.get("API_IMAGE_DIGEST") == valid_digests["api"]
    assert persisted.get("WORKER_IMAGE_DIGEST") == valid_digests["worker"]
    assert persisted.get("WEB_IMAGE_DIGEST") == valid_digests["web"]
    assert persisted.get("BACKUP_IMAGE_DIGEST") == valid_digests["backup"]
    assert persisted.get("QDRANT_API_KEY") == newer_env["QDRANT_API_KEY"]
    assert persisted.get("APP_POSTGRES_APP_PASSWORD") == newer_env["APP_POSTGRES_APP_PASSWORD"]

    # 4. backup.sh grava image_digests e runbook documenta 4 digests + recuperação de backups legados via fonte confiável
    bkp_txt = BACKUP_SCRIPT.read_text(encoding="utf-8")
    assert "image_digests" in bkp_txt
    for var in DIGEST_VARS:
        assert var in bkp_txt

    runbook_text = RUNBOOK_DEPLOY.read_text(encoding="utf-8")
    assert "legado" in runbook_text.lower() and "fonte confiável" in runbook_text.lower(), (
        "Runbook deve documentar recuperação de backups legados com os 4 digests verificados por fonte confiável"
    )
