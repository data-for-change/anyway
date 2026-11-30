#!/bin/bash

set -e

# This file is NOT executable on purpose: the postgres entrypoint sources it while initializing
# a new (empty) data directory, so we use `return` to skip, because `exit` would abort the entrypoint.

# NOTE: if the restore fails below, `exit 1` aborts the entrypoint after initdb already ran. With
# `restart: always` the next start sees an initialized data dir and comes up with an EMPTY (or partly
# restored) DB that looks healthy. Check the container log for "failed" and, if needed, remove the volume.

# Set DBRESTORE_SKIP=yes (exactly "yes") to start with an empty DB, e.g. when restoring by hand
# (see docs/POSTGRES_18_UPGRADE.md).
if [ "${DBRESTORE_SKIP}" == "yes" ]; then
  echo "DBRESTORE_SKIP=yes, skipping DB restore"
  return 0 2>/dev/null || exit 0
fi

if [ "${DBRESTORE_AWS_ACCESS_KEY_ID}" == "" ] || [ "${DBRESTORE_AWS_SECRET_ACCESS_KEY}" == "" ] || [ "${DBRESTORE_AWS_BUCKET}" == "" ]; then
  echo "WARNING: missing DBRESTORE_AWS_* env vars, skipping DB restore (starting with an empty DB)"
  return 0 2>/dev/null || exit 0
fi
export AWS_ACCESS_KEY_ID="${DBRESTORE_AWS_ACCESS_KEY_ID}"
export AWS_SECRET_ACCESS_KEY="${DBRESTORE_AWS_SECRET_ACCESS_KEY}"

if [ "${DBRESTORE_FILE_NAME}" == "" ]; then
  # Dumps are not created every day (they may be monthly), so instead of today's dump use the most
  # recent date that has BOTH a partial dump and its partial_schema dump, each at least 200 bytes. That
  # rejects an empty or cut-off upload (a gzipped empty file is ~20 bytes) without rejecting a small but
  # valid schema dump: a few tables gzip to well under 1 KB. A dump with only pg_dump's header (~400 bytes,
  # no tables) also passes; it restores cleanly. Dumps with a DBDUMP_S3_FILE_PREFIX (e.g. testing_) are ignored.
  # The listing is `|| true` so a failed `aws s3 ls` reaches the message below instead of aborting
  # silently under the entrypoint's `set -Eeo pipefail` (based on PR #2965). `NF == 4` skips keys with
  # spaces (e.g. '..._anyway_partial.pgdump.gz copy'), which would otherwise count as a second file.
  echo "DBRESTORE_FILE_NAME not set, looking for the latest complete partial dump in s3://${DBRESTORE_AWS_BUCKET}"
  DBRESTORE_LATEST_DATE="$(aws s3 ls "s3://${DBRESTORE_AWS_BUCKET}/" \
    | awk '$3 >= 200 && NF == 4 {print $4}' \
    | sed -nE 's/^([0-9]{4}-[0-9]{2}-[0-9]{2})_anyway_partial(_schema)?\.pgdump\.gz$/\1/p' \
    | sort | uniq -d | tail -1 || true)"
  if [ "${DBRESTORE_LATEST_DATE}" == "" ]; then
    echo "WARNING: no complete partial dump found in s3://${DBRESTORE_AWS_BUCKET} (or listing the bucket failed), skipping DB restore (starting with an empty DB)"
    return 0 2>/dev/null || exit 0
  fi
  export DBRESTORE_FILE_NAME="${DBRESTORE_LATEST_DATE}_anyway_partial.pgdump"
  echo "using latest complete dump: ${DBRESTORE_FILE_NAME}"
fi

if [[ "$DBRESTORE_FILE_NAME" == *"partial.pgdump"* ]]; then
  DBRESTORE_SCHEMA_FILE_NAME="${DBRESTORE_FILE_NAME/partial.pgdump/partial_schema.pgdump}"
else
  DBRESTORE_SCHEMA_FILE_NAME=""
fi

# psql continues past SQL errors and still exits 0, so errors in the dump don't fail the restore.
# Some errors are expected (e.g. "already exists" for objects the PostGIS image creates, OWNER TO roles
# that exist only in production, postgis_tiger_geocoder which PostGIS 3.7 no longer has), but others
# may mean missing objects. Collect psql's stderr and print a summary at the end (based on PR #2961).
DBRESTORE_PSQL_STDERR="`mktemp`"
dbrestore_psql() {
  psql -f "$1" 2>> "${DBRESTORE_PSQL_STDERR}"
}

# to create a dump from old anyway DB server:
# cd `mktemp -d`
# chown postgres .
# su postgres -c "pg_dumpall" > "`date +%Y-%m-%d`_anyway.pgdump"
# gzip *.pgdump
# s3cmd -c /etc/anyway-s3cfg put *.gz s3://anyway-db-dumps
# rm *.gz

TEMPDIR=`mktemp -d`
pushd $TEMPDIR
  aws s3 cp "s3://${DBRESTORE_AWS_BUCKET}/${DBRESTORE_FILE_NAME}.gz" ./ &&\
  gzip -d "${DBRESTORE_FILE_NAME}.gz" &&\
  dbrestore_psql "${DBRESTORE_FILE_NAME}" &&\
  if [ "${DBRESTORE_SCHEMA_FILE_NAME}" != "" ]; then
    echo restoring truncated tables schema &&\
    aws s3 cp "s3://${DBRESTORE_AWS_BUCKET}/${DBRESTORE_SCHEMA_FILE_NAME}.gz" ./ &&\
    gzip -d "${DBRESTORE_SCHEMA_FILE_NAME}.gz" &&\
    dbrestore_psql "${DBRESTORE_SCHEMA_FILE_NAME}"
  fi &&\
  if [ "${DBRESTORE_SET_ANYWAY_PASSWORD}" != "" ]; then
    # ON_ERROR_STOP makes psql exit non-zero on an SQL error (e.g. no `anyway` role), and its stderr goes to
    # the summary below. Without them such an error was neither counted nor reported as a failure.
    echo setting anyway role password &&\
    echo "alter role anyway with password '${DBRESTORE_SET_ANYWAY_PASSWORD}'" | psql -v ON_ERROR_STOP=1 2>> "${DBRESTORE_PSQL_STDERR}"
  # `&& ... || ...` keeps errexit from stopping here if the last step fails, so the summary below still prints
  fi && DBRESTORE_RC=0 || DBRESTORE_RC="$?"
  DBRESTORE_ERROR_COUNT="`grep -c 'ERROR:' "${DBRESTORE_PSQL_STDERR}" || true`"
  DBRESTORE_UNEXPECTED_COUNT="`grep 'ERROR:' "${DBRESTORE_PSQL_STDERR}" | grep -vc 'already exists' || true`"
  if [ -s "${DBRESTORE_PSQL_STDERR}" ]; then
    echo "----- psql messages during restore -----"
    cat "${DBRESTORE_PSQL_STDERR}"
    echo "----------------------------------------"
  fi
  if [ "${DBRESTORE_ERROR_COUNT}" != "0" ]; then
    echo "WARNING: DB restore finished with ${DBRESTORE_ERROR_COUNT} SQL error(s), ${DBRESTORE_UNEXPECTED_COUNT} of them not 'already exists'. See the list above."
  fi
  rm -f "${DBRESTORE_PSQL_STDERR}"
  [ "${DBRESTORE_RC}" != "0" ] && echo failed && exit 1
popd
rm -rf $TEMPDIR
# this file is sourced, so don't leave the S3 credentials and the helper in the entrypoint's shell
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
unset -f dbrestore_psql
