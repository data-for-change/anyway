Safety-data local development
=============================

How to run the [safety-data client](https://github.com/data-for-change/safety-data-client) against a **local** anyway backend instead of production.

Use it when you need to change the backend, or test something that needs a logged-in user (e.g. the polygon filter).
For client-only work that needs no login, the client can keep using the production API.

> ⚠️ Production doesn't accept the login cookie from localhost, on purpose. Features that need login can only be tested against a local backend.

> **Requires** anyway [#2974](https://github.com/data-for-change/anyway/pull/2974) (backend: `SERVER_ENV` and login settings in docker-compose, CORS with credentials, local cookies)
> and safety-data-client [#118](https://github.com/data-for-change/safety-data-client/pull/118) (the client sends the login cookie).

## 1. Run anyway locally

Follow [DOCKER.md](DOCKER.md) until anyway is up at http://127.0.0.1:8080.

Add these lines to your local `.env` (in the anyway root folder):

```
SERVER_ENV=dev
GOOGLE_LOGIN_CLIENT_ID=...
GOOGLE_LOGIN_CLIENT_SECRET=...
APP_SECRET_KEY=<any long random string>
```

- `SERVER_ENV=dev` lets the backend accept the login cookie from `127.0.0.1:3000` / `localhost:3000`. Never set it on production.
- The Google login values are needed only if you log in locally (step 4).

Then start only the DB and the backend:

```bash
docker-compose up --no-deps db anyway
```

`--no-deps` matters: `docker-compose up anyway` also starts the infographics app, which takes port 3000, the port the safety-data client needs.

## 2. Check the safety-data tables

The safety-data endpoints (`/involved`, `/involved/groupby`) read the `safety_data_accident` and `safety_data_involved` tables.
The restored DB copy usually already has them. Check:

```bash
curl "http://127.0.0.1:8080/involved?sy=2023&ey=2023&count=1"
# {"count": <a number greater than 0>}
```

If the count is 0 (or you changed the main tables), rebuild them from the main tables:

```bash
docker exec -it anyway python main.py process safety-data-tables
```

The command prints nothing and exits successfully even if loading failed. If the count is still 0, check `docker logs anyway` for an error,
or try an older year that your DB copy has.

## 3. Point the client at the local backend

In the safety-data-client folder, on the `dev` branch (where client development happens), create `.env.local` (git-ignored; a `.env.dev_local` file, if you have one, would take precedence):

```
VITE_API_ANYWAY_URL=http://127.0.0.1:8080
```

Run the client on 127.0.0.1, port 3000 exactly:

```bash
npm run dev -- --host 127.0.0.1 --strictPort
```

and open **http://127.0.0.1:3000**.

> Why: locally the login cookie is `SameSite=Lax` (browsers reject `SameSite=None` cookies on plain HTTP).
> A Lax cookie is sent only between pages and APIs of the same site. `127.0.0.1:3000` and `127.0.0.1:8080` are the same site (ports don't count),
> but `localhost` and `127.0.0.1` are not. `--strictPort` makes the client fail instead of silently moving to another port,
> which the backend wouldn't allow.

## 4. Log in locally (only if you need a logged-in user)

Login uses Google OAuth:

- Set `GOOGLE_LOGIN_CLIENT_ID`, `GOOGLE_LOGIN_CLIENT_SECRET` and `APP_SECRET_KEY` in your `.env` (step 1).
- That Google OAuth client must allow the redirect URI `http://127.0.0.1:8080/sd-callback/google`.

Ask a maintainer for credentials that allow this redirect URI.

Then log in from the client. The first login creates your safety-data user.

## 5. Give your user a grant (e.g. the polygon filter)

The polygon filter needs the `polygon_filtering` grant. The restored DB copy usually already has it.

1. Create the grant only if it's missing:

   ```bash
   docker exec -it db psql -U anyway -d anyway -c "INSERT INTO grants (name, app, description) SELECT 'polygon_filtering', 1, 'Filter by polygon' WHERE NOT EXISTS (SELECT 1 FROM grants WHERE name = 'polygon_filtering' AND app = 1);"
   ```

   (`app = 1` is the safety-data app.)

2. Add your user (the email you logged in with) to the grant:

   ```bash
   docker exec -it anyway python main.py sd-user add-user-to-grant --email you@example.com --grant polygon_filtering
   ```

3. Log out and log in again in the client.

## Troubleshooting

| Problem | Likely cause |
|---|---|
| `401` on `/involved` with a polygon | Not logged in, the cookie isn't sent (step 3: use 127.0.0.1 for both), or the user doesn't have the grant (step 5). The response body names the missing `grant`. |
| CORS error in the browser console | `SERVER_ENV=dev` isn't set (step 1), or the client isn't on `127.0.0.1:3000` / `localhost:3000` (step 3). |
| Port 3000 is already in use | The infographics container is running: start with `--no-deps` (step 1), or `docker stop anyway-newsflash-infographics`. |
| Login doesn't stick | `APP_SECRET_KEY` isn't set (step 1), or the client and API hosts differ (step 3). |
| `/involved` returns empty data | The safety-data tables are empty (step 2). |
| Old CBS-format data (old columns or values) | The DB was restored from the old dfc1 dump bucket (`dfc-anyway-partial-db-dumps`). The default is now the dfc2 bucket. The DB is restored only into an empty volume, so start over: `docker-compose down`, `docker volume rm <project>_db_data` (see `docker volume ls`), `docker-compose build db`, then step 1 again. |
| Google says `redirect_uri_mismatch` | The OAuth client doesn't allow `http://127.0.0.1:8080/sd-callback/google` (step 4). |
