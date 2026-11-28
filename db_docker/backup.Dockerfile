# PostgreSQL 18.7 on Debian 13 "trixie", pulled Nov. 28, 2026.
# pg_dump 18 can dump older servers (15) but not newer ones, so this must be >= the DB server version.
FROM postgres:18-trixie@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328

COPY install-aws-cli.sh /tmp/install-aws-cli.sh
RUN sh /tmp/install-aws-cli.sh && rm /tmp/install-aws-cli.sh
COPY dumpdb.sh /
ENTRYPOINT ["/dumpdb.sh"]
