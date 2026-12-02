#!/usr/bin/env bash
# Loads the test data into an empty test DB. The single source of the DB init steps:
# CI (.github/workflows/Tests.yml) and docs/TESTS.md both run this script.
#
# Usage: bin/init_test_db.sh CONTAINER
#   CONTAINER  the app container to run the steps in: "anyway" in CI (docker-compose.yml),
#              "anyway-tests" locally (docker-compose-tests.yml)
#
# Run it on an empty DB: the cbs load fails if accidents already exist. To start clean locally:
#   docker compose -f docker-compose-tests.yml down -v
set -euo pipefail

CONTAINER="${1:?usage: bin/init_test_db.sh CONTAINER (anyway in CI, anyway-tests locally)}"

run() {
  echo "+ docker exec $CONTAINER $*"
  docker exec "$CONTAINER" "$@"
}

run alembic upgrade head
run ./main.py process cities
run ./main.py process streets
run ./main.py process registered-vehicles
run ./main.py process cbs --source local_dir_for_tests_only
run ./main.py process road-segments
run ./main.py process junctions
