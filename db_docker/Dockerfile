# PostgreSQL 18.7 + PostGIS 3.7 on Debian 13 "trixie", pulled Nov. 28, 2026.
# Data lives in /var/lib/postgresql/18/docker - mount volumes at /var/lib/postgresql (NOT .../data).
# PostGIS 3.7 no longer ships postgis_tiger_geocoder; see docs/POSTGRES_18_UPGRADE.md.
FROM postgis/postgis:18-3.7@sha256:57e61cca60b05756e56da5979c23f8360c13d3eb18d1cfbd9e44c467c5926c87

COPY install-aws-cli.sh /tmp/install-aws-cli.sh
RUN sh /tmp/install-aws-cli.sh && rm /tmp/install-aws-cli.sh
COPY restore_db.sh /docker-entrypoint-initdb.d/

# values suitable for docker-compose environment
ENV POSTGRES_PASSWORD anyway
ENV POSTGRES_USER anyway
ENV POSTGRES_DB anyway
ENV DBRESTORE_AWS_BUCKET=dfc-anyway-partial-db-dumps
