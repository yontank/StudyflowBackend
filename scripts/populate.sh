#! /usr/bin/env bash

# Load a folder of courses into the database and S3, from a one-off backend container.
#
# Usage: scripts/populate.sh <data_folder>
#
# The folder is mounted read-only at /data, and the container runs
# backend/scripts/populate/main.py on it. Before that it rebuilds the backend
# image so it holds the current code, starts db (and s3, locally) if they
# aren't running, applies the migrations, and makes sure the bucket exists.
#
# The compose files default to compose.yml + compose.override.yml. On the server:
#   COMPOSE_FILE=compose.yml:compose.deploy.yml scripts/populate.sh <data_folder>

# Exit in case of error
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "usage: $0 <data_folder>" >&2
    exit 1
fi

if [ ! -d "$1" ]; then
    echo "Data folder not found: $1" >&2
    exit 1
fi

# Docker mounts only absolute paths
data_dir="$(cd "$1" && pwd)"

# The compose files are in the repo root
cd "$(dirname "${BASH_SOURCE[0]}")/.."

docker compose run --rm --build \
    --volume "$data_dir:/data:ro" \
    backend \
    bash -c '
        set -e
        alembic upgrade head
        python -c "from app.services.s3 import get_s3_service; get_s3_service().ensure_bucket_exists()"
        python -m scripts.populate.main /data
    '
