#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STATE_FILE="${ROOT_DIR}/.deploy-state"
IMAGE_NAME="${IMAGE_NAME:-market-data-api}"

compose_up() {
  IMAGE_NAME="${IMAGE_NAME}" IMAGE_TAG="$1" docker compose -f "${ROOT_DIR}/docker-compose.yml" up -d --no-build api
}

wait_healthy() {
  local container_id="$1"
  local attempt
  for attempt in $(seq 1 30); do
    local status
    status="$(docker inspect --format '{{.State.Health.Status}}' "${container_id}" 2>/dev/null || true)"
    if [[ "${status}" == "healthy" ]]; then
      return 0
    fi
    if [[ "${status}" == "unhealthy" ]]; then
      return 1
    fi
    sleep 2
  done
  return 1
}

deploy_tag() {
  local target_tag="$1"
  local current_tag=""
  local container_id
  if [[ -f "${STATE_FILE}" ]]; then
    IFS= read -r current_tag < "${STATE_FILE}" || true
  fi

  if [[ -n "${current_tag}" && ! "${current_tag}" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]*$ ]]; then
    echo "Invalid tag in ${STATE_FILE}" >&2
    exit 1
  fi

  export IMAGE_TAG="${target_tag}"
  docker compose -f "${ROOT_DIR}/docker-compose.yml" pull api
  compose_up "${target_tag}"
  container_id="$(docker compose -f "${ROOT_DIR}/docker-compose.yml" ps -q api)"
  if [[ -z "${container_id}" ]] || ! wait_healthy "${container_id}"; then
    echo "New deployment failed its health check; restoring the previous image." >&2
    if [[ -n "${current_tag}" ]]; then
      compose_up "${current_tag}"
    fi
    exit 1
  fi

  printf '%s\n' "${target_tag}" "${current_tag}" > "${STATE_FILE}"
  echo "Deployment ${target_tag} is healthy."
}

case "${1:-}" in
  deploy)
    if [[ -z "${2:-}" || ! "${2}" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]*$ ]]; then
      echo "Usage: $0 deploy <image-tag>" >&2
      exit 2
    fi
    deploy_tag "$2"
    ;;
  rollback)
    if [[ ! -f "${STATE_FILE}" ]]; then
      echo "No deployment state found; nothing to roll back." >&2
      exit 1
    fi
    mapfile -t tags < "${STATE_FILE}"
    if [[ "${#tags[@]}" -lt 2 || -z "${tags[1]}" ]]; then
      echo "No previous deployment tag is available." >&2
      exit 1
    fi
    deploy_tag "${tags[1]}"
    ;;
  *)
    echo "Usage: $0 {deploy <image-tag>|rollback}" >&2
    exit 2
    ;;
esac
