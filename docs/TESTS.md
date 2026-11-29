# Anyway Tests

This document details all the tests which you can run to validate the code.

> **Note:** these steps were updated in Nov 2026 to match the CI workflow (`.github/workflows/Tests.yml`) and the
> PostgreSQL 18 DB image. They were checked against the repo, but **not run end to end locally**. If something
> doesn't work, compare with `Tests.yml`, which is what CI runs, and please fix this file.

## Automated Tests

The automated tests run using Docker Compose, so install it following instructions in [DOCKER.md](DOCKER.md).

The tests run in a separate testing environment (`docker-compose-tests.yml`: containers `anyway-tests` and
`db-tests`, ports 8081 and 9877), so they don't touch your dev DB. Start it:

```
docker compose -f docker-compose-tests.yml up -d --build
```

The test DB starts empty in its own volume (`db_tests_data_pg18`). If you used the test environment before the
PostgreSQL 18 upgrade, the old `db_tests_data` volume is no longer used. Remove it with
`docker volume rm anyway_db_tests_data`.

Wait for the DB to be available:

```
until docker exec db-tests psql -U anyway -d anyway -c "select 1" >/dev/null 2>&1; do sleep 5; done
```

Initialize the DB for tests. These are the same steps CI runs:

```
docker exec anyway-tests alembic upgrade head
docker exec anyway-tests ./main.py process cities
docker exec anyway-tests ./main.py process streets
docker exec anyway-tests ./main.py process registered-vehicles
docker exec anyway-tests ./main.py process cbs --source local_dir_for_tests_only
docker exec anyway-tests ./main.py process road-segments
docker exec anyway-tests ./main.py process junctions
```

`process cities` downloads data from the public OpenStreetMap Overpass API. It sometimes answers
`429 Too Many Requests`. If it fails, wait a few minutes and run it again.

Install test dependencies:

```
docker exec anyway-tests pip install -r ./test_requirements.txt
```

Run the full testing suite:

```
docker exec anyway-tests pytest -v tests -m "not browser"
```

Tests that need Twitter or Google Maps keys (`TWITTER_CONSUMER_SECRET`, `GOOGLE_MAPS_KEY`) skip themselves when
the keys aren't set, so they're optional locally.

Pytest has many options for filtering and running specific tests, some examples:

Run a specific test from a specific file with full verbose debug output:

```
docker exec anyway-tests pytest -svv tests/test_flask.py::test_markers
```

Pytest has a lot of options, see [pytest docs](https://docs.pytest.org/) for more details.

## Lint

The linters also run using the docker-compose test environment, so follow the automated tests instructions to set it up

Run the linters:

```
docker exec anyway-tests bin/pylint.sh
docker exec anyway-tests bin/black.sh
```
