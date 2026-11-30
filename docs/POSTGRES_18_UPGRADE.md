# Upgrading the anyway DB to PostgreSQL 18

Runbook for moving the main `anyway` database from PostgreSQL 15 / PostGIS 3.3 to
PostgreSQL 18 / PostGIS 3.7. It covers both repos:

- **anyway** (`data-for-change/anyway`) builds the DB image (`db_docker/Dockerfile`) and the
  backup image (`db_docker/backup.Dockerfile`).
- **dfc-iac** (`data-for-change/dfc-iac`) runs the servers: **dfc2** (`apps-dfc2/anyway`) and the old **dfc** server (`apps/anyway`).

**dfc2 is production.** Since dfc-iac `b144ce7` (6 Nov 2026), `anyway.co.il` and `www.anyway.co.il` resolve to dfc2.
`www` answers `308` → `https://anyway.co.il/`, except API and login paths, which dfc-iac #33 serves directly.
The public site and API read **dfc2's** DB. This was confirmed with `dig` and `curl` on 2026-11-30.
The old dfc server still serves `airflow.`, `airflow-data.`, `reports.` and `ws.anyway.co.il`, with its own Airflow
writing to its own DB. Nobody relies on that any more, and dfc-iac #28 shuts the server down.
So **this migration is done only on dfc2**, and the old dfc server's DB is not migrated. Which hostnames to keep
long-term (the original names or the `*.dfc2` ones) is a DNS question for dfc-iac #28. It doesn't affect these steps.

**Before any DB step:** wait for the first monthly backup (1 Dec, 00:10 server time) and check it. With monthly backups
(dfc-iac #24) it's the only fresh dump for a month. Check that `2026-12-01_anyway.pgdump.gz` is in
`dfc2-anyway-full-db-dumps`, and that `2026-12-01_anyway_partial.pgdump.gz` plus `…_partial_schema.pgdump.gz` are in
`dfc2-anyway-partial-db-dumps`, all with a sane size. dfc-iac's "Monitor DB backups" workflow checks this too.

**Branches:** the team works on `new-cbs-format`, which deploys to dfc2 (`apps-dfc2`).
The anyway-side code changes (step 2) are in PR #2964 (branch `claude/gallant-archimedes-nwlpao`). It targets
`new-cbs-format` and builds on PR #2965 (newest complete dump for local restores), which is merged. It replaces the DB
part of PR #2961 (the Postgres 15 + bookworm workaround) and the bullseye-archive workaround from PR #2962, and
they keep #2961's restore error summary. `master` deploys to the old dfc server (`apps`) and is behind `new-cbs-format`.

### Merge order (all related PRs)

| # | PR | What | Why at this point |
|---|---|---|---|
| ✅ | dfc-iac #27 | Deploy workflows only from `main` | **Merged** 2026-11-30. Manual "Run workflow" runs are also limited to `main` (job-level `if:` added in #24). |
| ✅ | dfc-iac #24 | Monthly dumps, 1-year S3 expiry, one-time thinning of daily dumps | **Merged and done** 2026-11-30: the 1-year expiry rules are applied, and the thinning deleted 155.4 GB. For any later `terraform apply`: Terraform 1.17.2 (#34) and targeted applies only. |
| ✅ | dfc-iac #30 (replaced #25) | Uptime and backup monitors | **Merged and done** 2026-11-30: the monitors run, and the paid Route53 health checks, their alarms and the SNS topic are removed. |
| ✅ | dfc-iac #33, #34, #35, #37, #38, #41 | `www` API/login without redirect; Terraform 1.17.2; workflow keepalive; Airflow log and Docker image cleanup; pinned checkout; DKIM records | **Merged** 2026-11-30. No effect on these steps, except that #37 frees disk space on dfc2 (see step 1, "Disk"). |
| ✅ | dfc-iac #39 (replaced #29) | dfc2's unused 500 GB data disk removed | **Done** 2026-11-30. On dfc2, `/data` was never on that disk: it's on the **100 GB root disk**. The migration's disk space comes from there: measure it in step 1. |
| ✅ | anyway #2965, #2966, #2967, #2968 | Newest complete dump for local restores; CORS for `https://anyway.co.il`; deploy images to `ghcr.io`; CI actions pinned | **Merged** 2026-11-30 into `new-cbs-format`, which is now anyway's default branch. #2965 is deployed to dfc2: the app and nginx were recreated, the `db` container wasn't touched. #2967 still publishes `db:sha-<7>` and `db_backup:sha-<7>`. |
| 1 | dfc-iac #42 | Backup image from `hasadna` to `data-for-change/anyway/db_backup:sha-a2e64b9` (still PG 15) | Any time before step 3. Step 3 later changes the same `PIN_DB_BACKUP_IMAGE` line to #2964's PG 18 tag. |
| 2 | 1 Dec backup | First monthly dump | Wait for it and check it before any DB step (see above). Don't merge anything around 00:10 server time. |
| 3 | anyway #2964 | PG 18 images, the migration fix, this runbook | Merges cleanly; no rebase needed, because #2965 was merged with a merge commit. Merging changes no DB: it adds no new alembic revision, and deploys never touch `PIN_DB_*`. After merging, note the `db:sha-<7>` / `db_backup:sha-<7>` tags. Then close #2961, once Ziv agrees. |
| 4 | dfc-iac PRs from this runbook (steps 3, 4, 7) | The actual PG 18 migration, **on dfc2 only** | After the 1 Dec backup is checked and #2964 is merged. |
| 5 | dfc-iac #28 | Shut down the old dfc server (move Vault, Redash, the state DB and DNS to dfc2) | After PG 18, so the migration only deals with the anyway DB. It adds Vault, Redash and state DB data to dfc2's root disk. |
| 6 | dfc-iac #26 | dfc2 instance type m6a.large → t3a.large | Last, and **never between the step 5 rehearsal and the step 6 window**: on t3a the rehearsal timings no longer hold, and a long `pg_restore`/`vacuumdb` at 100% CPU bills surplus CPU credits. |
---

## 0. Background: read this before you start

| Fact | Why it matters |
|---|---|
| Both servers run `PIN_DB_IMAGE=ghcr.io/hasadna/anyway/db:sha-6dfd43b` and `PIN_DB_BACKUP_IMAGE=ghcr.io/hasadna/anyway/db_backup:sha-6dfd43b` (`apps-dfc2/anyway/.env` and `apps/anyway/.env`). dfc-iac #42 (open) changes the backup image to `ghcr.io/data-for-change/anyway/db_backup:sha-a2e64b9`, still PG 15; `PIN_DB_IMAGE` stays as it is until the step 7 cutover. Commit `6dfd43b` ("enable deploy pipeline to build/push only the db images", 4 Dec 2022) is a commit on the PR #2300 branch. That PR was squash-merged into `dev` as `3ed91df8`, which is why `6dfd43b` itself isn't in `dev` history. Its `db_docker/Dockerfile` is `postgis/postgis:15-3.3` with **the same digest as `dev` today**, and the backup image is `postgres:15.1`. `dev` and `master` are also on 15-3.3, unchanged since #2300 (Dec 2022). | Production is almost certainly on **PG 15.1 / PostGIS 3.3**. Still confirm it on the server in step 1. |
| `bin/update_anyway_env.py` (called by anyway's `deploy.yml`) never touches `PIN_DB_*`. | Merging the anyway PR does **not** change the production DB. Only a manual edit in dfc-iac does. |
| Any push to `apps/anyway/**` in dfc-iac runs `.github/workflows/anyway.yml` → `bin/apps.py deploy_app anyway` → `docker compose up -d` on **all** services. The same goes for `apps-dfc2/**` and `anyway-dfc2.yml`. Every anyway merge to `new-cbs-format` also pushes `apps-dfc2/anyway/.env`, and every merge to `master` pushes `apps/anyway/.env`. Each of those triggers a deploy. Since dfc-iac #27, only pushes to dfc-iac `main` deploy. | **A dfc-iac commit is a production deploy.** Freeze anyway merges during the window. |
| The PG 18 image keeps its data in `/var/lib/postgresql/18/docker` (`VOLUME /var/lib/postgresql`). It **refuses to start** if something is mounted at `/var/lib/postgresql/data`. | The current mount `/data/anyway/db/dbdata:/var/lib/postgresql/data` must change. |
| A PG 18 server can't read a PG 15 data directory. | You need a data migration, not just an image bump. |
| On a fresh data directory, `db_docker/restore_db.sh` runs automatically. When `DBRESTORE_FILE_NAME` isn't set, it uses the **newest complete partial dump** in the `dfc-anyway-partial-db-dumps` bucket (`ENV` in the Dockerfile). Complete means both the partial and the `_partial_schema` file exist and are at least 200 bytes (PR #2965). If there is none, it warns and starts empty. The partial dump has the users/roles tables empty. | If a new empty directory is pointed at production without a skip switch, prod comes up on a partial dump and looks healthy. Step 2 adds `DBRESTORE_SKIP`. |
| `restore_db.sh` is not executable, so the entrypoint **sources** it. Its `exit 1` (for example when AWS creds are missing) kills the first start. `restart: always` then brings up an empty DB. That's how local dev and CI work today. | Step 2 makes this explicit. |
| Debian bullseye support ended on 2026-08-31, so the old `postgis/postgis:15-3.3` image only builds with the archive workaround from PR #2962. PR #2961 proposed staying on 15 by moving to bookworm. | Going straight to 18 (Debian 13 "trixie") fixes the build properly. |
| **PostGIS 3.7 no longer ships `postgis_tiger_geocoder`.** The 15-3.3 image installed it, with `fuzzystrmatch`, in every new DB, so the production `anyway` DB most likely has it and its `tiger` / `tiger_data` schemas. The app doesn't use it: geocoding goes through Google Maps. | A restore into 18 fails on those objects. Steps 5 and 6 filter them out of `pg_restore`, and the automatic `restore_db.sh` lists them as errors you can ignore. Tested: see "Tested" below. |
| **anyway-etl** (`data-for-change/anyway-etl`) is only a DB client: SQLAlchemy 1.3.17 + psycopg2 2.8.6 (libpq supports SCRAM), plain SQL (`TRUNCATE`, `INSERT … SELECT`, `ST_SetSRID`, `ST_MakePoint`), connecting via `SQLALCHEMY_URL` to the `anyway-db` hostname. It installs anyway code from `anyway-master-commit.txt`, which anyway's `deploy.yml` updates automatically. Airflow's own `airflow-db` (`postgres:13`) is a separate database. | **No change needed in anyway-etl.** Stop Airflow during the window (step 6). Make sure the DB role in its `DATABASE_URL` isn't on MD5 (step 1). |
| If the automatic `restore_db.sh` restore fails (dump missing from S3, `gzip`/`psql` error), the entrypoint aborts. `restart: always` then finds an initialized data dir and starts **an empty or half-restored DB that looks healthy**. This is old behavior, not caused by the upgrade. | Never rely on the automatic restore for prod/dfc2: the runbook sets `DBRESTORE_SKIP=yes` and restores by hand. For dev: if the DB looks empty, check `docker logs db` for `failed`, then remove the volume and start again. |
| `pg_dump` refuses to dump a server **newer** than itself. `pg_dump 18` can dump a 15 server. | Upgrade the backup image **before** the server. |
| Dumps from `pg_dump` ≥ 17.6 / 18 contain `\restrict`, `\unrestrict` and `SET transaction_timeout`. Older `psql` and servers print errors on these and carry on. | After the upgrade, dev/CI must also use the 18 image or restores get noisy. Ship the dev change in the same PR. |
| dfc2 (`main_docker.tf`) has `/data`, Docker and the OS on one **100 GB gp3 root disk** (75% full on 2026-11-30; its separate data disk was never used and was removed in dfc-iac #39), an m6a.large (2 vCPU), a monthly AWS snapshot with only 1 kept, and port 9002 open to `0.0.0.0/0`. | Check free space on the root disk (grow it only if short), take a manual snapshot before cutover, use `-j 2`, and re-check `pg_hba.conf`. |

**Method chosen:** logical dump/restore (`pg_dump -Fd` / `pg_restore -j`) into a new data
directory, done blue/green. We don't use `pg_upgrade` for three reasons. The PG 18 image has no PostGIS 3.3
libraries. The Debian base changes (bullseye → trixie, new glibc), which means reindexing every text index. And a dump/restore rebuilds the indexes and leaves the old directory untouched for rollback.

---

## 1. Inventory: read-only, on dfc2

SSH to the server, then:

```bash
cd ~/apps/anyway
```

```bash
docker compose exec db psql -U postgres -c "select version();"
```

```bash
docker compose exec db psql -U postgres -d anyway -c "select postgis_full_version();"
```

```bash
docker compose exec db psql -U postgres -c "select datname, pg_size_pretty(pg_database_size(datname)) from pg_database order by 1;"
```

```bash
docker compose exec db psql -U postgres -d anyway -c "select extname, extversion from pg_extension order by 1;"
```

If `postgis_tiger_geocoder` is listed (expected), check that nobody loaded real geocoder data into it.
These schemas are skipped by the restore in steps 5–6, and anything in them won't come over:

```bash
docker compose exec db psql -U postgres -d anyway -c "select table_schema, count(*) from information_schema.tables where table_schema like 'tiger%' group by 1;"
```

```bash
docker compose exec db psql -U postgres -d anyway -c "select pg_size_pretty(sum(pg_total_relation_size(c.oid))) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname like 'tiger%';"
```

A few MB means only the default lookup tables, which is fine to drop. Gigabytes means someone loaded data. Stop and decide before going on.

Roles still on MD5 passwords. Check especially the roles used by the app, anyway-etl/Airflow (`DATABASE_URL` / `SQLALCHEMY_URL` in Vault), the backup (`DBDUMP_USER`) and Redash:

```bash
docker compose exec db psql -U postgres -c "select rolname from pg_authid where rolcanlogin and rolpassword like 'md5%';"
```

The default `pg_hba.conf` in both the old and the new image uses `scram-sha-256`, so MD5 roles can only log in
today if `pg_hba.conf` was customized to `md5`. On a fresh 18 cluster with the default `pg_hba.conf` they **will fail**.

**If any are listed, re-hash them on the 15 server now, before any dump**, with the *same* password from Vault.
Clients don't change. PG 15 stores it as SCRAM, which works with both `md5` and `scram-sha-256` rules in `pg_hba.conf`,
and every later dump (`globals.sql`) then carries SCRAM:

```bash
docker compose exec db psql -U postgres -c "ALTER ROLE <name> PASSWORD '<same password from vault>';"
```

Then re-run the MD5 query above. It must return no rows.

Non-default server settings. **These are not carried by a dump**:

```bash
docker compose exec db psql -U postgres -c "select name, setting, source, sourcefile from pg_settings where source not in ('default','override','client','session','environment variable') order by 1;"
```

```bash
docker compose exec db bash -c 'cat $PGDATA/pg_hba.conf | grep -v "^#" | grep -v "^$"; echo ---; cat $PGDATA/postgresql.auto.conf'
```

Who connects to the DB. Note the Redash host/IP and anything coming in on port 9002:

```bash
docker compose exec db psql -U postgres -c "select usename, datname, client_addr, application_name, count(*) from pg_stat_activity group by 1,2,3,4;"
```

Disk. You need free space for roughly **2× the DB size** (dump + new data dir), with the old directory still in place:

```bash
df -h /data && sudo du -sh /data/anyway/db/dbdata
```

On dfc2, `/data` is on the 100 GB root disk. Estimate from 2026-11-30: the data dir is about 22 GB, the compressed
`-Fd` dump about 1–3 GB (the full `.gz` dump is 0.8 GB), and the new PG 18 data dir about the same size as the old one
or smaller. So you need roughly **data dir size + dump + 10 GB margin, about 35 GB free**. After dfc-iac #37's log
cleanup and image prune, dfc2 should have about 35–40 GB free, so it most likely fits.
**Only if** `df -h /data` shows less than that, grow the root disk first (no downtime): the steps are in dfc-iac
`docs/DFC2_DISKS.md` ("The root disk stays 100 GB"). EBS disks can't shrink, and AWS allows one size change per volume
every ~6 hours.

Write all the results down. Steps 4–7 depend on them. If `version()` turns out to be anything other
than 15, stop and re-check this plan. The method still works, but the notes about the backup image change.

---

## 2. PR to `data-for-change/anyway` (#2964, open, into `new-cbs-format`)

Branch `claude/gallant-archimedes-nwlpao`. It targets `new-cbs-format`, on top of the merged PR #2965. What it changes:

| File | Change |
|---|---|
| `db_docker/Dockerfile` | `postgis/postgis:18-3.7@sha256:57e61cca…` (PostgreSQL 18.7, PostGIS 3.7.0, Debian 13 trixie). |
| `db_docker/backup.Dockerfile` | `postgres:18-trixie@sha256:64c8b0d3…` (pg_dump 18.7). The bullseye `ca-certificates` bootstrap hack from #2962 is removed. |
| `db_docker/install-aws-cli.sh` | The bullseye archive `sed` lines are removed, because they would fail on trixie, which has no `/etc/apt/sources.list`. Only `ca-certificates curl unzip` and the awscli are installed. |
| `db_docker/restore_db.sh` | `DBRESTORE_SKIP=yes` skips the restore. Missing AWS creds now skip with a warning instead of `exit 1`, which used to abort the first start and rely on `restart: always`. Without `DBRESTORE_FILE_NAME`, it restores the newest date that has **both** partial files, each at least 200 bytes (from PR #2965, including its `|| true` on the listing and `NF == 4`). If there is none, or the S3 listing fails, it prints a warning and starts empty: on top of #2965, #2964 only changes `exit 1` to `return 0` there. psql errors are collected and printed as a summary with a count, based on PR #2961. The restore still doesn't fail on SQL errors in the dumps, because "already exists" and tiger errors are expected. The last step, setting the `anyway` role password, does fail on an SQL error (`ON_ERROR_STOP`): the error is in the summary and the script prints `failed`. |
| `docker-compose.yml`, `docker-compose-tests.yml` | Mounted at `/var/lib/postgresql`. The volumes are renamed to `db_data_pg18` / `db_tests_data_pg18`, so nobody mounts an old PG 15 volume. |
| `docs/DOCKER.md` | Volume name updated to `anyway_db_data_pg18`. |

**Local dev after merging:** rebuild the DB image first (`docker compose build db`). Otherwise Compose may reuse an old local PG 15 `db:latest` image. Your DB starts fresh in the new `anyway_db_data_pg18` volume. It restores the newest complete
partial dump if your `.env` has the `DBRESTORE_AWS_*` keys, and starts empty otherwise. Remove the old volume with
`docker volume rm anyway_db_data` when you no longer need it.

**Tested** in a sandbox. The awscli/apt step wasn't tested there because the Debian mirrors were blocked, so GitHub CI covers it.
- A fresh start with no AWS creds skips the restore, without a restart loop, and gives PG 18.7 with `postgis` and `postgis_topology` 3.7.0.
- A mount at `/var/lib/postgresql/data` is refused by the image, as expected.
- `DBRESTORE_SKIP=yes` skips the restore even with creds set.
- A PG 15.1 / PostGIS 3.3 DB (with tiger) was dumped with pg_dump 18 the way `dumpdb.sh` does it, then restored by `restore_db.sh`. Data and views came over. The summary listed 6 tiger errors and 1 pre-existing `users_id_seq already exists`.
- The step 5/6 `pg_restore -L` path (tiger filtered out) restored with **zero** errors.
- Newest-complete-dump selection, with a fake S3:
  - The newest partial has no schema file → it uses the previous complete date.
  - The newest dump is complete → it uses that one.
  - The newest schema file is an empty gzip → it uses the previous complete date.
  - Empty bucket → warning, empty DB.
  - Failed listing → AWS's error plus the warning.
  - A schema file between 200 bytes and 1 KB → accepted.
  - No case caused a restart. A realistic 6-table schema dump is about 1.6 KB gzipped, a header-only dump about 400 bytes and an empty gzip 20 bytes, so the 200-byte minimum rejects only empty or cut-off files.
- A failing password step (a password with a quote; no `anyway` role) → the error is in the summary, and the script prints `failed`.

**After merge to `new-cbs-format`**, `deploy.yml` publishes:

- `ghcr.io/data-for-change/anyway/db:sha-<short>`
- `ghcr.io/data-for-change/anyway/db_backup:sha-<short>`

Write down `<short>`. **Neither image reaches a server yet**, because `PIN_DB_*` in dfc-iac is only changed by hand.
`master` (production code) gets these changes when `new-cbs-format` is merged into it. The production DB image
can use the same `sha-<short>` tags either way.

---

## 3. dfc-iac PR #1: backup image to 18, still on the PG 15 server

`pg_dump 18` can dump a 15 server, so this is safe and takes backups off the cutover path.

In `apps-dfc2/anyway/.env` (dfc2 only; the old dfc server isn't migrated):

```
PIN_DB_BACKUP_IMAGE=ghcr.io/data-for-change/anyway/db_backup:sha-<short>
```

Merge it. The workflow redeploys and rewrites `/etc/cron.d/anyway-db-backup-cronjob`.

**Run one backup by hand right away.** Don't wait for the schedule: backups may be monthly (dfc-iac PR #24),
so the next scheduled run could be weeks away. See the current schedule with `cat /etc/cron.d/anyway-db-backup-cronjob`.
The backup is a full `pg_dumpall` plus two `pg_dump`s against the live DB, so, as in step 5, **don't run it while the
weekly `cbs` Airflow DAG runs**, or pause that DAG first. On the server:

```bash
cd ~/apps/anyway && docker compose run --rm db-backup-cronjob
```

It must end with `Great Success`. **Then check:**
- The dump files in `dfc2-anyway-full-db-dumps` / `dfc2-anyway-partial-db-dumps` are present and about the same size as before.
- Test-restore the new partial dump into a throwaway PG 18 container, using the image's own `restore_db.sh`.
  `secrets/db.env` supplies the S3 reader credentials. Its values are written as `KEY="value"`, and `docker run --env-file`
  would keep the quotes, so the `sed` strips them. The restored DB and the downloaded dump go to two new directories
  under `/data`. Without the `-v` mounts they would land in an anonymous Docker volume and in the container's
  `/tmp`, which are hard to find and clean up (on dfc2 all of these are on the same root disk). The restore runs as the `postgres` user, so the `/tmp` directory must be
  world-writable (`chmod 1777`). Set the bucket and the file name from the backup you just ran:
  ```bash
  cd ~/apps/anyway
  sudo mkdir /data/anyway/pg18test /data/anyway/pg18test-tmp
  sudo chmod 1777 /data/anyway/pg18test-tmp
  docker run -d --name pg18test --shm-size=1g \
    -v /data/anyway/pg18test:/var/lib/postgresql \
    -v /data/anyway/pg18test-tmp:/tmp \
    --env-file <(sed -E 's/^([A-Za-z_][A-Za-z0-9_]*)="(.*)"$/\1=\2/' ./secrets/db.env) \
    -e DBRESTORE_AWS_BUCKET=dfc2-anyway-partial-db-dumps \
    -e DBRESTORE_FILE_NAME=<YYYY-MM-DD>_anyway_partial.pgdump \
    ghcr.io/data-for-change/anyway/db:sha-<short>
  docker logs -f pg18test
  ```
  Wait for the second `database system is ready to accept connections`.
  Check the `----- psql messages during restore -----` summary: only `already exists`, tiger and `OWNER TO` errors are expected.
  Remove the container and its two directories when you're done. Type the paths exactly as written here:
  ```bash
  docker rm -fv pg18test
  sudo rm -rf /data/anyway/pg18test /data/anyway/pg18test-tmp
  ```

Leave the PG 15 server running like this for a few days.

---

## 4. dfc-iac PR #2: add a parallel `db18` service (no downtime)

In `apps-dfc2/anyway/.env` add:

```
PIN_DB18_IMAGE=ghcr.io/data-for-change/anyway/db:sha-<short>
```

In `apps-dfc2/anyway/compose.yaml` add the service below. **Don't change `db`.**

```yaml
  db18:
    hostname: anyway-db18
    image: ${PIN_DB18_IMAGE}
    restart: unless-stopped
    environment:
      POSTGRES_USER: postgres
      POSTGRES_DB: postgres
      DBRESTORE_SKIP: "yes"          # REQUIRED: otherwise it auto-restores a partial dump
      # POSTGRES_INITDB_ARGS: "--no-data-checksums"   # decide: PG18 enables checksums by default
    env_file:
      - ./secrets/db.env              # same POSTGRES_PASSWORD as the old db
    volumes:
      - /data/anyway/db18:/var/lib/postgresql
      - /data/anyway/db18-dump:/dump
    tmpfs:
      - /dev/shm:size=1024m
    networks: [dfc]
    # no ports: not exposed until cutover
```

Merge it. Then on the server, check that the new container started with an empty cluster:

```bash
cd ~/apps/anyway && docker compose logs db18 | tail -20
```

```bash
docker compose exec db18 psql -U postgres -c "select version();"
```

**Checksums:** PG 18 turns on data checksums by default. They catch corruption, at the cost of a little
more WAL on heavy ETL writes. Pick one before the first start of `db18`. Changing it later means another initdb.

---

## 5. Rehearsal on the live server (no downtime)

This measures how long the restore takes and finds errors while 15 is still serving traffic.
Run it all inside `db18`, which has the 18 client tools.

**Don't change dfc2's instance type (dfc-iac #26) between this rehearsal and the step 6 window.** The timings
you measure here are only valid on the same instance type.

**Timing:** `pg_dump` holds share locks on every table until it finishes. The weekly `cbs` Airflow DAG runs
`TRUNCATE` on the `*_hebrew` tables (anyway-etl `cbs/import_to_datastore.py`). If the DAG runs during the dump,
the `TRUNCATE` waits, app reads of those tables queue behind it, and a parallel dump worker can fail with
`could not obtain lock`. Run the rehearsal when the `cbs` DAG isn't scheduled, or pause it in the Airflow UI
for the duration.

**Password for the old server:** `PGPASSWORD` below is only used for `-h anyway-db`, the old PG 15 server. Local
connections inside `db18` don't need it. `POSTGRES_PASSWORD` only applied when the old cluster was first created,
and the old cluster was later loaded from a dump that set its own `postgres` password. So use the password the
backup job uses: `DBDUMP_PASSWORD` from Vault (`projects/anyway/dfc2/k8s-secret-db-backup`).
Check it before the rehearsal. Running `docker compose exec db psql -h anyway-db -U postgres -c 'select 1'` prompts for it and must print `1`.

```bash
docker compose exec db18 bash
```

Inside the container:

```bash
read -rsp "old server postgres password (DBDUMP_PASSWORD): " PGPASSWORD; echo; export PGPASSWORD
rm -rf /dump/*
time pg_dumpall -h anyway-db -U postgres --globals-only > /dump/globals.sql
time pg_dump -h anyway-db -U postgres -d anyway -Fd -j 2 -f /dump/anyway.dir
psql -U postgres -d postgres -f /dump/globals.sql > /dump/globals.log 2>&1
pg_restore -l /dump/anyway.dir | grep -vE " tiger(_data)? |postgis_tiger_geocoder" > /dump/restore.list
time pg_restore -U postgres -d postgres -C -j 2 -L /dump/restore.list /dump/anyway.dir > /dump/restore.log 2>&1; echo "pg_restore exit code: $?"
grep -hi error /dump/*.log | grep -v "already exists"
time vacuumdb -U postgres --all --analyze-in-stages
```

Notes:
- The `restore.list` step leaves out `postgis_tiger_geocoder` and its `tiger` / `tiger_data` schemas, which PostGIS 3.7 no longer has (see step 1).
- `-C` creates the `anyway` database from `template0`. That avoids the PostGIS objects the image puts into `postgres` / `template_postgis`.
- If step 1 listed databases other than `anyway`, `postgres` and the templates, repeat `pg_dump` / `pg_restore` for each of them.
- `globals.log` will contain `role "postgres" already exists`. That's expected.
- `grep -i` also catches client-side failures such as `pg_restore: error: …` and `psql: error: …`. A non-zero `pg_restore` exit code means the restore isn't complete, even if the grep looks clean.
- Optional: the 3.3 tiger extension added `tiger` to the DB's `search_path`. The schema no longer exists, so this is harmless. To tidy it up: `psql -U postgres -c "ALTER DATABASE anyway SET search_path = \"\$user\", public, topology;"`.
- **Any other `ERROR` line has to be understood before the real window.**

### Verify the rehearsal

Still inside `db18`:

```bash
psql -h anyway-db -U postgres -d anyway -At -c "select format('select %L, count(*) from %I.%I;', schemaname||'.'||relname, schemaname, relname) from pg_stat_user_tables where schemaname not like 'tiger%' order by 1" > /dump/count.sql
psql -h anyway-db -U postgres -d anyway -At -f /dump/count.sql > /dump/counts_old.txt
psql -U postgres -d anyway -At -f /dump/count.sql > /dump/counts_new.txt
diff /dump/counts_old.txt /dump/counts_new.txt
```

During the rehearsal the live DB keeps receiving writes, so small differences in tables the ETL writes to are fine.
**A table that is empty or missing is not.**

```bash
psql -U postgres -d anyway -c "select postgis_full_version();"
```

```bash
psql -U postgres -d anyway -c "select * from alembic_version;"
```

The `alembic_version` row must match the old DB.

```bash
psql -U postgres -d anyway -c "select extname, extversion from pg_extension order by 1;"
```

Re-apply the settings from step 1 and test them on `db18`:
- **`pg_hba.conf`:** edit `/var/lib/postgresql/18/docker/pg_hba.conf`, then run `select pg_reload_conf();`.
- **Tuning settings:** these go into the compose `command:` in step 7, for example
  `command: ["postgres", "-c", "shared_buffers=2GB", ...]`.
- **MD5 roles:** there should be none, because step 1 re-hashed them on the 15 server. If `globals.log` shows `WARNING: setting an MD5-encrypted password`, a role was missed. Fix it on the **15 server** as in step 1. Fixing it only on `db18` would be undone by the next `globals.sql`.

Optional app smoke test against 18: temporarily run an app container with
`DATABASE_URL=postgresql://...@anyway-db18/anyway`, and point a Redash test data source at it.

**Write down how long dump + restore + analyze took.** That's your downtime estimate.

---

## 6. Maintenance window: actual migration

Announce the window. **Freeze merges to anyway `new-cbs-format`**, which deploys dfc2 (and `master`, to be safe), and don't push to
dfc-iac `apps-dfc2/anyway/**`. Any of those redeploys everything mid-window.

**Pause the uptime monitor** (dfc-iac #30, merged). Otherwise it opens a "site down" issue while the site is down:

```bash
gh workflow disable monitor-uptime.yml --repo data-for-change/dfc-iac
```

Or disable it under Actions → Monitor uptime → "…" → Disable workflow. Re-enable it at the end of step 7.

On the server:

```bash
cd ~/apps/anyway
```

1. **Disable the scheduled backup cron.** The cutover deploy in step 7 recreates it.
   ```bash
   sudo mv /etc/cron.d/anyway-db-backup-cronjob ~/anyway-db-backup-cronjob.disabled
   ```

2. **Stop everything that writes.** The app runs alembic on start, so keep the same app image throughout.
   ```bash
   docker compose stop airflow-scheduler airflow-webserver anyway-main anyway-secondary nginx
   ```
   Then check that nothing else is connected (Redash, external clients on port 9002):
   ```bash
   docker compose exec db psql -U postgres -c "select usename, client_addr, application_name from pg_stat_activity where datname='anyway';"
   ```

3. **Take a final PG 15 safety dump to S3** under a distinct name. This uses the 18 backup image from step 3.
   ```bash
   docker compose run --rm -e DBDUMP_S3_FILE_PREFIX=pre-pg18-final_ db-backup-cronjob
   ```
   Check that `<date>_pre-pg18-final_anyway.pgdump.gz` is in the full-dumps bucket. With dfc-iac #24 the bucket
   expires dumps after **365 days**. That's enough for rollback, but copy the file somewhere without that rule if
   it must be kept longer. #24's thinning script keeps it, because it's its own `pre-pg18-final_` series.

4. **Take a manual EBS snapshot** of dfc2's **root volume** (the instance's `/dev/sda1`, which holds `/data`; dfc2 has
   no separate data volume since dfc-iac #39) in the AWS console. The automatic snapshot is monthly with only 1 kept,
   so don't rely on it.

5. **Real dump and restore** into `db18`: the same commands as step 5, starting with a drop of the rehearsal DB.
   ```bash
   docker compose exec db18 bash
   ```
   ```bash
   read -rsp "old server postgres password (DBDUMP_PASSWORD): " PGPASSWORD; echo; export PGPASSWORD
   rm -rf /dump/*
   psql -U postgres -d postgres -c "DROP DATABASE IF EXISTS anyway WITH (FORCE);"
   pg_dumpall -h anyway-db -U postgres --globals-only > /dump/globals.sql
   pg_dump -h anyway-db -U postgres -d anyway -Fd -j 2 -f /dump/anyway.dir
   psql -U postgres -d postgres -f /dump/globals.sql > /dump/globals.log 2>&1
   pg_restore -l /dump/anyway.dir | grep -vE " tiger(_data)? |postgis_tiger_geocoder" > /dump/restore.list
   pg_restore -U postgres -d postgres -C -j 2 -L /dump/restore.list /dump/anyway.dir > /dump/restore.log 2>&1; echo "pg_restore exit code: $?"
   grep -hi error /dump/*.log | grep -v "already exists"
   vacuumdb -U postgres --all --analyze-in-stages
   ```
   `pg_hba.conf` changes from step 5 survive the `DROP DATABASE`.
   Role passwords are replaced by `globals.sql`. That's correct as long as step 1 re-hashed MD5 roles on the 15 server.
   Check with `psql -U postgres -c "select rolname from pg_authid where rolpassword like 'md5%';"`, which must return no rows.

6. **Verify**, using the queries from step 5. This time the row counts must match **exactly**, because nothing was writing.

7. **Stop and remove `db18`, and stop the old `db`.**
   ```bash
   docker compose stop db18 db && docker compose rm -f db18
   ```
   > ⚠️ Never let two Postgres containers run on `/data/anyway/db18` at the same time. That can corrupt
   > the cluster. `db18` must be gone before the cutover deploy starts `db` on the same directory.

---

## 7. dfc-iac PR #3: cutover

The `db` service now points at the new directory and image, and the temporary `db18` service is removed.

`apps-dfc2/anyway/.env`:

```
PIN_DB_IMAGE=ghcr.io/data-for-change/anyway/db:sha-<short>
```

Remove the `PIN_DB18_IMAGE` line.

`apps-dfc2/anyway/compose.yaml`, the `db` service:

```yaml
  db:
    hostname: anyway-db
    image: ${PIN_DB_IMAGE:?set PIN_DB_IMAGE in .env}   # no fallback: a missing pin must fail, not pull an old :latest
    restart: unless-stopped
    # command: ["postgres", "-c", "<setting>=<value>"]   # tuning from step 1, if any
    environment:
      POSTGRES_USER: postgres
      POSTGRES_DB: postgres
      DBRESTORE_SKIP: "yes"
    env_file:
      - ./secrets/db.env
    volumes:
      - /data/anyway/db18:/var/lib/postgresql      # was /data/anyway/db/dbdata:/var/lib/postgresql/data
    tmpfs:
      - /dev/shm:size=1024m
    networks: [dfc]
    ports:
      - "9002:5432"
```

Delete the `db18` service block. Merge it. The workflow runs `docker compose up -d` for everything
and re-installs the backup cron.

### Right after the deploy

```bash
cd ~/apps/anyway && docker compose ps
```

```bash
docker compose logs db | tail -30
```

```bash
docker compose exec db psql -U postgres -c "select version();"
```

```bash
docker compose exec anyway-main getent hosts anyway-db
```

`getent` must return exactly one address, the new container's.

```bash
docker compose logs anyway-main | tail -50
```

There must be no alembic errors.

Then check the services:
- The site loads at `https://anyway.co.il/` (and `www.dfc2.anyway.co.il`), including the newsflash and infographics pages.
- Airflow: trigger one light DAG and watch it finish.
- Redash: run a query on the anyway data source as the `redash` read-only user.
- `safety-data.*` and `reports.*` work.

Undo the manual cron move from step 6.1. The deploy has already recreated the cron file:

```bash
ls /etc/cron.d/anyway-db-backup-cronjob && sudo rm ~/anyway-db-backup-cronjob.disabled
```

Unfreeze anyway merges. Re-enable the uptime monitor if you paused it:

```bash
gh workflow enable monitor-uptime.yml --repo data-for-change/dfc-iac
```

---

## 8. After the cutover

- **Right after the cutover:** run one backup by hand, so the first PG 18 backup doesn't wait for the schedule, which may be monthly. Not while the `cbs` DAG runs; see step 3:
  ```bash
  cd ~/apps/anyway && docker compose run --rm db-backup-cronjob
  ```
  It must end with `Great Success`. Check that the new dumps exist and have a sane size, and test-restore the partial
  dump into a throwaway 18 container (see step 3, including its clean-up of `/data/anyway/pg18test*`).
- **At the next scheduled run:** confirm the cron job itself produced dumps.
- **For a few days:** watch DB logs for MD5 deprecation warnings and auth failures, and watch query speed.
  If queries are slow, run `ANALYZE` again.
- **After 2 weeks or more of clean operation:**
  ```bash
  sudo rm -rf /data/anyway/db/dbdata /data/anyway/db18-dump
  ```
  Keep the `pre-pg18-final_` dump longer. It expires after 365 days under dfc-iac #24's lifecycle rule, so copy it
  somewhere else if you need it beyond that.

## 9. Rollback

This applies only while the old directory `/data/anyway/db/dbdata` still exists.

1. On the server:
   ```bash
   cd ~/apps/anyway && docker compose stop db
   ```
2. Revert dfc-iac PR #3. `db` goes back to the old image and `/data/anyway/db/dbdata:/var/lib/postgresql/data`. Merge it so it deploys.
   The revert also brings back the temporary `db18` service, which starts again on `/data/anyway/db18`. That's harmless, because it's a different directory and has no port. Stop it with `docker compose stop db18`, or revert only the `db` block.
3. **Data written to the 18 DB after cutover is lost**, unless you dump it from 18 and load it back by hand.
4. If the old directory is damaged, use the `pre-pg18-final_` dump or the EBS snapshot from step 6.

## 10. The old dfc server

There's nothing to migrate there. dfc2 is production (see the top of this runbook), and nobody relies on the old
server's Airflow, Reports or DB any more. Leave its PG 15 DB as it is until dfc-iac #28 shuts the server down.
If you want a last copy first, run its backup once by hand on that server
(`cd ~/apps/anyway && docker compose run --rm -e DBDUMP_S3_FILE_PREFIX=dfc-final_ db-backup-cronjob`).

## 11. Follow-ups (separate tickets, not blockers)

- `airflow-db` is on `postgres:13`, which reached end of life in November 2025 (`apps/*/anyway/compose.yaml`).
- The Redash metadata DB is on `postgres:9.6` (`apps/redash/compose.yaml`).
- The Terraform state DB is on `postgres:14` (`apps/cluster-admin/compose.yaml`).
- On `master`, the app image is still Ubuntu 20.04 (end of life) with `postgresql-client` 12 and `psycopg2==2.8.5`. It works with 18, but should be upgraded. `new-cbs-format` already has `python:3.10-slim-bookworm` with `postgresql-client` 15 and `psycopg2>=2.9,<2.10`, so this is done once `new-cbs-format` is merged to `master`.
- Port 9002 (anyway DB) is open to `0.0.0.0/0` in `modules/dfc/main_docker.tf`. Restrict it to known clients.
- `deploy.yml` still uses `docker.pkg.github.com` and `docker/build-push-action@v1`. Move to `ghcr.io` and a current action version.
