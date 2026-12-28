#!/bin/sh
# Orquestração no host da restauração em pilha nova ou volumes limpos (design.md §9, R3, B7, B8, B9, M1).
set -eu
set -f

if [ "$#" -ne 1 ]; then
  echo "Uso: restaurar-host.sh <nome_ou_caminho_do_diretorio_de_backup>" >&2
  exit 2
fi

BACKUP_NAME="$(basename "$1")"
COMPOSE_FILE="${COMPOSE_FILE:-infra/compose.prod.yaml}"
ENV_FILE="${ENV_FILE:-/etc/training-system/.env.production}"
BACKUP_HOST_DIR="${BACKUP_HOST_DIR:-/var/backups/training-system}"
PROJECT_ARGS=""
if [ -n "${COMPOSE_PROJECT_NAME:-}" ]; then
  PROJECT_ARGS="-p ${COMPOSE_PROJECT_NAME}"
fi

: "${BACKUP_AGE_IDENTITY_FILE:?Defina BACKUP_AGE_IDENTITY_FILE (caminho no host da chave privada age)}"
if [ ! -f "${BACKUP_AGE_IDENTITY_FILE}" ]; then
  echo "ERRO: arquivo de chave privada age não encontrado: ${BACKUP_AGE_IDENTITY_FILE}" >&2
  exit 1
fi

MANIFEST_HOST="${BACKUP_HOST_DIR%/}/${BACKUP_NAME}/manifest.json"
if [ ! -f "${MANIFEST_HOST}" ]; then
  echo "ERRO: manifest.json não encontrado em ${MANIFEST_HOST}" >&2
  exit 1
fi

compose() {
  # shellcheck disable=SC2086
  docker compose ${PROJECT_ARGS} -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" "$@"
}

# B9 / DEP-SUP-001: valida IMAGE_TAG e os 4 digests imutáveis do manifesto antes de derrubar a pilha (zero fallback por tag em produção).
RESTORE_TAG="$(tr -d '\r\n' < "${MANIFEST_HOST}" | sed -n 's/.*"image_tag"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')"
if ! printf '%s' "${RESTORE_TAG}" | grep -Eq '^[0-9a-f]{40}$'; then
  if [ "${ALLOW_LOCAL_TEST_IMAGE_TAG:-0}" = "1" ] && [ "${RESTORE_TAG}" = "t033-local-test" ]; then
    :
  else
    echo "ERRO: image_tag inválido no manifesto (${RESTORE_TAG}); esperado SHA completo de 40 caracteres hexadecimais" >&2
    exit 1
  fi
fi

extract_manifest_digest() {
  svc_key="$1"
  tr -d '\r\n' < "${MANIFEST_HOST}" \
    | sed -n 's/.*"image_digests"[[:space:]]*:[[:space:]]*{\([^}]*\)}.*/\1/p' \
    | sed -n "s/.*\"${svc_key}\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/\1/p"
}

RESTORE_API_DIGEST="$(extract_manifest_digest api)"
RESTORE_WORKER_DIGEST="$(extract_manifest_digest worker)"
RESTORE_WEB_DIGEST="$(extract_manifest_digest web)"
RESTORE_BACKUP_DIGEST="$(extract_manifest_digest backup)"

for svc_pair in \
  "api:${RESTORE_API_DIGEST}" \
  "worker:${RESTORE_WORKER_DIGEST}" \
  "web:${RESTORE_WEB_DIGEST}" \
  "backup:${RESTORE_BACKUP_DIGEST}"; do
  svc_name="${svc_pair%%:*}"
  svc_digest="${svc_pair#*:}"
  if ! printf '%s' "${svc_digest}" | grep -Eq '^sha256:[0-9a-f]{64}$'; then
    echo "ERRO: image_digests.${svc_name} ausente ou inválido no manifesto (${svc_digest}); nenhum fallback por tag em produção (para backups legados, verifique os 4 digests em fonte confiável conforme o runbook)" >&2
    exit 1
  fi
done

if [ "${CONFIRM_WIPE_VOLUMES:-}" != "SIM" ]; then
  echo "ATENÇÃO: esta operação derruba a pilha atual e remove somente os volumes de dados (app_postgres_data, qdrant_data e qdrant_snapshots)." >&2
  echo "Volumes do Caddy (caddy_data, caddy_config) e do Langfuse são preservados." >&2
  echo "Defina CONFIRM_WIPE_VOLUMES=SIM para prosseguir." >&2
  exit 2
fi

if [ ! -f "${ENV_FILE}" ]; then
  echo "ERRO: arquivo de ambiente não encontrado: ${ENV_FILE}" >&2
  exit 1
fi
ENV_DIR="$(dirname "${ENV_FILE}")"
if [ ! -w "${ENV_DIR}" ]; then
  echo "ERRO: diretório de ENV_FILE sem permissão de escrita para persistir digests restaurados: ${ENV_DIR}" >&2
  exit 1
fi

# B7/N-B1: valida credenciais do papel de migração em ENV_FILE antes de derrubar a pilha ou remover volumes.
MIG_USER="$(sed -n 's/^APP_POSTGRES_MIGRATOR_USER=//p' "${ENV_FILE}" | head -n1)"
MIG_PASS="$(sed -n 's/^APP_POSTGRES_MIGRATOR_PASSWORD=//p' "${ENV_FILE}" | head -n1)"
if [ -z "${MIG_USER}" ] || [ -z "${MIG_PASS}" ]; then
  echo "ERRO: APP_POSTGRES_MIGRATOR_USER/PASSWORD ausentes em ${ENV_FILE}" >&2
  exit 1
fi

ENV_TMP=""
cleanup() {
  rc=$?
  unset PGPASSWORD
  if [ -n "${ENV_TMP}" ] && [ -f "${ENV_TMP}" ]; then
    rm -f "${ENV_TMP}"
  fi
  return "${rc}"
}
on_signal() {
  sig_rc="$1"
  cleanup || true
  trap - EXIT
  exit "${sig_rc}"
}
trap cleanup EXIT
trap 'on_signal 129' HUP
trap 'on_signal 130' INT
trap 'on_signal 143' TERM

# Descobre o nome efetivo do projeto Compose para remover apenas os 3 volumes autorizados (R3/B8).
if [ -n "${COMPOSE_PROJECT_NAME:-}" ]; then
  EFFECTIVE_PROJECT="${COMPOSE_PROJECT_NAME}"
else
  EFFECTIVE_PROJECT="$(compose config --format json | sed -n 's/^[[:space:]]*"name":[[:space:]]*"\([^"]*\)".*/\1/p' | head -n1)"
fi
if [ -z "${EFFECTIVE_PROJECT}" ]; then
  echo "ERRO: não foi possível determinar o nome do projeto Compose" >&2
  exit 1
fi

# R3/B8/N-B2: NUNCA usar `down -v`; derruba contêineres/redes, remove apenas os 3 volumes de dados e falha fechado se algum persistir.
compose down --remove-orphans
for vol in app_postgres_data qdrant_data qdrant_snapshots; do
  vol_name="${EFFECTIVE_PROJECT}_${vol}"
  if docker volume inspect "${vol_name}" >/dev/null 2>&1; then
    docker volume rm -f "${vol_name}" >/dev/null
  fi
  if docker volume inspect "${vol_name}" >/dev/null 2>&1; then
    echo "ERRO: volume ${vol_name} ainda existe após tentativa de remoção" >&2
    exit 1
  fi
done

# DEP-SUP-001 (R3): exporta o conjunto restaurado de 4 digests + IMAGE_TAG também para o próprio contêiner `backup` na restauração (sem misturar conjuntos).
export IMAGE_TAG="${RESTORE_TAG}"
export API_IMAGE_DIGEST="${RESTORE_API_DIGEST}"
export WORKER_IMAGE_DIGEST="${RESTORE_WORKER_DIGEST}"
export WEB_IMAGE_DIGEST="${RESTORE_WEB_DIGEST}"
export BACKUP_IMAGE_DIGEST="${RESTORE_BACKUP_DIGEST}"

compose up -d --wait app-postgres qdrant
export PGPASSWORD="${MIG_PASS}"
compose --profile ops run --rm \
  -e "PGUSER=${MIG_USER}" \
  -e PGPASSWORD \
  -e "BACKUP_AGE_IDENTITY_FILE=/run/secrets/backup-age.key" \
  -v "${BACKUP_AGE_IDENTITY_FILE}:/run/secrets/backup-age.key:ro" \
  backup restaurar.sh "/backup/${BACKUP_NAME}"
unset PGPASSWORD

# DEP-SUP-001 (R3): persiste atomicamente (modo 0600) os 4 digests + IMAGE_TAG restaurados em ENV_FILE para próximos `up` e `backup-host.sh`.
ENV_TMP="$(umask 077 && mktemp "${ENV_DIR%/}/.env.restore-XXXXXX")"
awk \
  -v v_tag="${RESTORE_TAG}" \
  -v v_api="${RESTORE_API_DIGEST}" \
  -v v_worker="${RESTORE_WORKER_DIGEST}" \
  -v v_web="${RESTORE_WEB_DIGEST}" \
  -v v_backup="${RESTORE_BACKUP_DIGEST}" '
  BEGIN { s_tag=0; s_api=0; s_worker=0; s_web=0; s_backup=0 }
  /^IMAGE_TAG=/ { print "IMAGE_TAG=" v_tag; s_tag=1; next }
  /^API_IMAGE_DIGEST=/ { print "API_IMAGE_DIGEST=" v_api; s_api=1; next }
  /^WORKER_IMAGE_DIGEST=/ { print "WORKER_IMAGE_DIGEST=" v_worker; s_worker=1; next }
  /^WEB_IMAGE_DIGEST=/ { print "WEB_IMAGE_DIGEST=" v_web; s_web=1; next }
  /^BACKUP_IMAGE_DIGEST=/ { print "BACKUP_IMAGE_DIGEST=" v_backup; s_backup=1; next }
  { print }
  END {
    if (!s_tag) print "IMAGE_TAG=" v_tag
    if (!s_api) print "API_IMAGE_DIGEST=" v_api
    if (!s_worker) print "WORKER_IMAGE_DIGEST=" v_worker
    if (!s_web) print "WEB_IMAGE_DIGEST=" v_web
    if (!s_backup) print "BACKUP_IMAGE_DIGEST=" v_backup
  }
' "${ENV_FILE}" > "${ENV_TMP}"
chmod 0600 "${ENV_TMP}"
mv "${ENV_TMP}" "${ENV_FILE}"
ENV_TMP=""

compose up -d --wait
