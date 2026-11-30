#!/bin/bash

set -e

( [ "${DBRESTORE_AWS_ACCESS_KEY_ID}" == "" ] || [ "${DBRESTORE_AWS_SECRET_ACCESS_KEY}" == "" ] || [ "${DBRESTORE_AWS_BUCKET}" == "" ] ) && echo missing AWS env vars && exit 1
export AWS_ACCESS_KEY_ID="${DBRESTORE_AWS_ACCESS_KEY_ID}"
export AWS_SECRET_ACCESS_KEY="${DBRESTORE_AWS_SECRET_ACCESS_KEY}"

if [ "${DBRESTORE_FILE_NAME}" == "" ]; then
  # dumps are not created every day, so find the most recent date that has both a partial dump
  # and its partial_schema dump, each at least 200 bytes. That rejects an empty or cut-off upload (a gzipped
  # empty file is ~20 bytes) without rejecting a small but valid schema dump: a few tables gzip to well
  # under 1 KB. A dump with only pg_dump's header (~400 bytes, no tables) also passes; it restores cleanly.
  # `NF == 4` skips keys with spaces (e.g. '..._anyway_partial.pgdump.gz copy'), which would otherwise
  # count as a second file for that date. `|| true` lets a failed `aws s3 ls` reach the message below
  # instead of stopping the script silently under `set -e` / the entrypoint's `pipefail`.
  echo "DBRESTORE_FILE_NAME not set, looking for the latest complete partial dump in s3://${DBRESTORE_AWS_BUCKET}"
  DBRESTORE_LATEST_DATE="$(aws s3 ls "s3://${DBRESTORE_AWS_BUCKET}/" \
    | awk '$3 >= 200 && NF == 4 {print $4}' \
    | sed -nE 's/^([0-9]{4}-[0-9]{2}-[0-9]{2})_anyway_partial(_schema)?\.pgdump\.gz$/\1/p' \
    | sort | uniq -d | tail -1 || true)"
  [ "${DBRESTORE_LATEST_DATE}" == "" ] && echo "no complete partial dump found in s3://${DBRESTORE_AWS_BUCKET} (or listing the bucket failed)" && exit 1
  export DBRESTORE_FILE_NAME="${DBRESTORE_LATEST_DATE}_anyway_partial.pgdump"
  echo "using latest dump: ${DBRESTORE_FILE_NAME}"
fi

if [[ "$DBRESTORE_FILE_NAME" == *"partial.pgdump"* ]]; then
  DBRESTORE_SCHEMA_FILE_NAME="${DBRESTORE_FILE_NAME/partial.pgdump/partial_schema.pgdump}"
else
  DBRESTORE_SCHEMA_FILE_NAME=""
fi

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
  psql -f "${DBRESTORE_FILE_NAME}" &&\
  if [ "${DBRESTORE_SCHEMA_FILE_NAME}" != "" ]; then
    echo restoring truncated tables schema &&\
    aws s3 cp "s3://${DBRESTORE_AWS_BUCKET}/${DBRESTORE_SCHEMA_FILE_NAME}.gz" ./ &&\
    gzip -d "${DBRESTORE_SCHEMA_FILE_NAME}.gz" &&\
    psql -f "${DBRESTORE_SCHEMA_FILE_NAME}"
  fi &&\
  if [ "${DBRESTORE_SET_ANYWAY_PASSWORD}" != "" ]; then
    echo setting anyway role password &&\
    echo "alter role anyway with password '${DBRESTORE_SET_ANYWAY_PASSWORD}'" | psql
  fi
  [ "$?" != "0" ] && echo failed && exit 1
popd
rm -rf $TEMPDIR
