#!/bin/sh
set -e

# Both database images (db and db_backup) are based on Debian 13 "trixie" (PostgreSQL 18),
# so the regular Debian and PGDG apt repositories work - no archive.debian.org workaround needed.

apt-get update
apt-get install -y --no-install-recommends ca-certificates curl unzip
rm -rf /var/lib/apt/lists/*
curl -fsSL https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip -o awscliv2.zip
unzip -q awscliv2.zip
./aws/install
rm -rf aws awscliv2.zip
aws --version
