#!/usr/bin/env bash
# Deploy the latest main on the production server: pull, build, migrate, restart.
# GitHub Actions runs this over SSH as the `deploy` user (a forced command in
# ~/.ssh/authorized_keys). It can also be run by hand.

set -euo pipefail

# The whole body sits in main(), called on the last line, so bash has read the
# entire file before `git pull` can rewrite it.
main() {
  cd "$(dirname "$(readlink -f "$0")")"

  # Volume names (app_app-db-data, app_traefik-certificates) come from the
  # project name, so it must never change.
  export COMPOSE_PROJECT_NAME=app
  export COMPOSE_FILE=compose.yml:compose.deploy.yml

  git pull --ff-only

  docker compose build
  docker compose run --rm backend bash scripts/prestart.sh
  docker compose up -d --remove-orphans --wait
  docker image prune -f
}

main "$@"; exit
