"""Casos NOVOS de infraestrutura para T-044 (G3) — restore com limpeza pendente e fonte recente de recibos.

Cobre DEP-LGPD-001 / DEP-BKP-001 (ADR-0020 §6.6): R2-14.
Somente declara casos; importar este arquivo não executa restore, rede nem Docker.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
from typing import Any

from conftest import INFRA_DIR, REPO_ROOT, sample_prod_env, write_env_file

RESTORE_HOST_SCRIPT = INFRA_DIR / "backup" / "restaurar-host.sh"
RUNBOOK_DEPLOY = REPO_ROOT / "docs" / "operacao" / "deploy.md"


def _build_docker_stub(
    bin_dir: Path,
    docker_log: Path,
    *,
    pending_erasure_jobs: int = 0,
    failed_erasure_jobs: int = 0,
    doing_erasure_jobs: int = 0,
    reconcile_exit_code: int = 0,
    reconcile_stdout: str = "",
) -> Path:
    """Dublê gravador de `docker` em PATH temporário para testar comportamento observável de restaurar-host.sh."""
    fake_docker = bin_dir / "docker"
    fake_docker.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        f"log_path = {str(docker_log)!r}\n"
        f"pending_cnt = {pending_erasure_jobs!r}\n"
        f"failed_cnt = {failed_erasure_jobs!r}\n"
        f"doing_cnt = {doing_erasure_jobs!r}\n"
        f"reconcile_rc = {reconcile_exit_code!r}\n"
        f"reconcile_out = {reconcile_stdout!r}\n"
        "args = sys.argv[1:]\n"
        "entry = {\n"
        "    'argv': args,\n"
        "    'env': {\n"
        "        k: os.environ.get(k)\n"
        "        for k in (\n"
        "            'IMAGE_TAG', 'API_IMAGE_DIGEST', 'WORKER_IMAGE_DIGEST',\n"
        "            'WEB_IMAGE_DIGEST', 'BACKUP_IMAGE_DIGEST',\n"
        "            'RESTORE_ERASURE_RECEIPTS_FILE',\n"
        "        )\n"
        "        if k in os.environ\n"
        "    },\n"
        "}\n"
        "with open(log_path, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(entry) + '\\n')\n"
        "joined = ' '.join(args)\n"
        "if 'config' in args and '--format' in args:\n"
        "    print('{\\n  \"name\": \"ts-t044-stub\"\\n}')\n"
        "    sys.exit(0)\n"
        "if len(args) >= 2 and args[0] == 'volume' and args[1] == 'inspect':\n"
        "    sys.exit(1)\n"
        "if 'procrastinate_jobs' in joined and 'training.erasure.cleanup' in joined:\n"
        "    print(f'{pending_cnt + failed_cnt + doing_cnt}')\n"
        "    sys.exit(0)\n"
        "if 'erasure' in joined and ('reconcil' in joined or 'drain' in joined or 'restore' in joined):\n"
        "    if reconcile_out:\n"
        "        print(reconcile_out)\n"
        "    sys.exit(reconcile_rc)\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    os.chmod(fake_docker, stat.S_IRWXU)
    return fake_docker


def _opened_public_traffic(calls: list[dict[str, Any]]) -> bool:
    """Detecta se `docker compose up` foi chamado para abrir tráfego (pilha completa ou api/web/caddy)."""
    for call in calls:
        argv = call["argv"]
        if "up" not in argv:
            continue
        up_idx = argv.index("up")
        tail = [tok for tok in argv[up_idx + 1 :] if not tok.startswith("-")]
        if not tail:
            # `compose up -d --wait` sem serviços específicos sobe toda a pilha (abre tráfego)
            return True
        if set(tail) & {"api", "web", "caddy"}:
            return True
    return False


def test_DEP_LGPD_001_R2_14_restore_bloqueia_trafego_com_cleanup_pendente_failed_ou_sem_fonte_recibos(
    tmp_path: Path,
) -> None:
    """DEP-LGPD-001 (R2-14): restore mantém tráfego fechado sem fonte de recibos, com cleanup pendente/failed/doing órfão ou sem drenagem Qdrant."""
    key_file = tmp_path / "dummy.key"
    key_file.write_text("AGE-SECRET-KEY-1DUMMY\n", encoding="utf-8")
    env_file = write_env_file(tmp_path, sample_prod_env(), name=".env.t044-restore")

    backups_dir = tmp_path / "backups"
    backup_name = "20261203T030000Z"
    bdir = backups_dir / backup_name
    bdir.mkdir(parents=True)
    valid_sha40 = "a" * 40
    valid_digests = {
        "api": "sha256:" + "1" * 64,
        "worker": "sha256:" + "2" * 64,
        "web": "sha256:" + "3" * 64,
        "backup": "sha256:" + "4" * 64,
    }
    (bdir / "manifest.json").write_text(
        json.dumps({"image_tag": valid_sha40, "image_digests": valid_digests, "files": {}}),
        encoding="utf-8",
    )

    receipts_file = tmp_path / "recent-erasure-receipts.json"
    canary_raw_owner = "00000000-0000-4000-8000-canaryowner1"
    receipts_file.write_text(
        json.dumps(
            {
                "exported_at_utc": "2026-12-03T12:00:00Z",
                "receipts": [
                    {
                        "receipt_id": "11111111-1111-4111-8111-111111111111",
                        "scope": "owner",
                        "owner_hmac": "b" * 64,
                        "target_hmac": None,
                        "erased_at_utc": "2026-12-03T10:00:00Z",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    os.chmod(receipts_file, 0o600)

    def _run_case(
        case_name: str,
        *,
        with_receipts_file: bool,
        pending: int = 0,
        failed: int = 0,
        doing: int = 0,
        reconcile_rc: int = 0,
        reconcile_out: str = "",
    ) -> tuple[subprocess.CompletedProcess[str], list[dict[str, Any]]]:
        bin_dir = tmp_path / f"bin-{case_name}"
        bin_dir.mkdir(exist_ok=True)
        docker_log = tmp_path / f"docker-{case_name}.jsonl"
        docker_log.unlink(missing_ok=True)
        _build_docker_stub(
            bin_dir,
            docker_log,
            pending_erasure_jobs=pending,
            failed_erasure_jobs=failed,
            doing_erasure_jobs=doing,
            reconcile_exit_code=reconcile_rc,
            reconcile_stdout=reconcile_out,
        )
        sub_env = os.environ.copy()
        sub_env.pop("RESTORE_ERASURE_RECEIPTS_FILE", None)
        sub_env.update(
            {
                "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
                "ENV_FILE": str(env_file),
                "BACKUP_HOST_DIR": str(backups_dir),
                "BACKUP_AGE_IDENTITY_FILE": str(key_file),
                "CONFIRM_WIPE_VOLUMES": "SIM",
            }
        )
        if with_receipts_file:
            sub_env["RESTORE_ERASURE_RECEIPTS_FILE"] = str(receipts_file)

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

    # 1. Sem fonte recente de recibos preservada -> falha fechado e tráfego permanece fechado
    proc_no_src, calls_no_src = _run_case("no-receipts", with_receipts_file=False)
    assert proc_no_src.returncode != 0, (
        "restaurar-host.sh deve recusar abrir tráfego sem fonte recente de recibos preservada (R2-14)"
    )
    assert not _opened_public_traffic(calls_no_src), (
        f"Tráfego foi aberto sem fonte recente de recibos: {calls_no_src}"
    )

    # 2. Com job cleanup pendente (`todo`), `failed` ou `doing` órfão após restore -> tráfego permanece fechado
    for label, counts in (
        ("pending-todo", {"pending": 1}),
        ("failed-job", {"failed": 1}),
        ("orphan-doing", {"doing": 1}),
    ):
        proc_blk, calls_blk = _run_case(label, with_receipts_file=True, **counts)
        assert proc_blk.returncode != 0, (
            f"restaurar-host.sh deve manter tráfego fechado com obrigação de limpeza {label}"
        )
        assert not _opened_public_traffic(calls_blk), (
            f"Tráfego foi aberto apesar de obrigação de limpeza {label}: {calls_blk}"
        )

    # 3. Falha na reconciliação/drenagem Qdrant -> não infere conclusão pelo receipt e mantém tráfego fechado
    proc_qfail, calls_qfail = _run_case(
        "qdrant-not-drained",
        with_receipts_file=True,
        reconcile_rc=1,
    )
    assert proc_qfail.returncode != 0, (
        "restaurar-host.sh deve falhar fechado quando a drenagem/reconciliação Qdrant não confirma conclusão"
    )
    assert not _opened_public_traffic(calls_qfail), (
        f"Tráfego foi aberto sem confirmação de drenagem Qdrant: {calls_qfail}"
    )

    # 4. Com fonte recente de recibos + obrigações drenadas (0 pendentes/failed/doing) -> abre tráfego sem IDs brutos na saída
    proc_ok, calls_ok = _run_case(
        "drained-ok",
        with_receipts_file=True,
        reconcile_rc=0,
        reconcile_out='{"reapplied_receipts":["11111111-1111-4111-8111-111111111111"],"drained_jobs":1}',
    )
    assert proc_ok.returncode == 0, (
        f"restaurar-host.sh falhou com fonte de recibos e obrigações drenadas:\n"
        f"STDOUT:\n{proc_ok.stdout}\nSTDERR:\n{proc_ok.stderr}"
    )
    assert _opened_public_traffic(calls_ok), "Tráfego deveria abrir somente após drenar obrigações"
    combined_out = f"{proc_ok.stdout}\n{proc_ok.stderr}"
    assert canary_raw_owner not in combined_out, "Saída do restore não pode expor ID operacional bruto"


def test_DEP_LGPD_001_R2_14_runbook_documenta_restore_com_obrigacoes_retomada_failed_e_retencao_cifrada() -> None:
    """DEP-LGPD-001 (R2-14): runbook documenta fonte recente de recibos, bloqueio de tráfego, retomada failed e retenção cifrada."""
    text = RUNBOOK_DEPLOY.read_text(encoding="utf-8")
    lower = text.lower()

    assert "erasure_receipt" in text or "recibo" in lower, (
        "Runbook deve documentar preservação da fonte recente de recibos de exclusão antes da restauração"
    )
    assert "training.erasure.cleanup" in text, (
        "Runbook deve referenciar explicitamente a tarefa `training.erasure.cleanup` na restauração e retomada"
    )
    assert "failed" in lower and ("retomada" in lower or "requeue" in lower), (
        "Runbook deve documentar a retomada administrativa restrita de jobs `failed` da limpeza"
    )
    assert "tráfego" in lower and ("fechado" in lower or "bloqueado" in lower), (
        "Runbook deve exigir manter tráfego fechado enquanto faltarem recibos recentes, chave ou drenagem Qdrant"
    )
    assert "receipt_id" in text, (
        "Runbook deve exigir relatório de reaplicação apenas por `receipt_id` e contagens (sem IDs brutos)"
    )
    assert "cifrad" in lower and "backup" in lower, (
        "Runbook deve documentar que payloads pendentes em backups seguem a retenção cifrada"
    )
