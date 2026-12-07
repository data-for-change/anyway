Safety-data local development
=============================

How to run the [safety-data client](https://github.com/data-for-change/safety-data-client) against a **local** anyway backend instead of production.

Use it when you need to change the backend, or test something that needs a logged-in user (e.g. the polygon filter).
For client-only work that needs no login, the client can keep using the production API.

> ⚠️ Don't point local development at production with a logged-in user. Production doesn't accept credentialed requests from localhost, on purpose.

## 1. Run anyway locally

Follow [DOCKER.md](DOCKER.md) until anyway is up at http://127.0.0.1:8080.

Then add this line to your local `.env` (in the anyway root folder) and restart (`docker-compose up anyway`):

```
SERVER_ENV=dev
```

This lets the backend accept requests with the login cookie from `localhost:3000` / `127.0.0.1:3000`.
Never set it on production.

## 2. Load the safety-data tables

The safety-data endpoints (`/involved`, `/involved/groupby`) read the `safety_data_accident` and `safety_data_involved` tables.
They're built from the main tables, so fill them after restoring the DB (and again after each DB refresh):

```bash
docker exec -it anyway python main.py process safety-data-tables
```

Check:

```bash
curl "http://127.0.0.1:8080/involved?sy=2023&ey=2023&count=1"
# {"count": <a number greater than 0>}
```

If the count is 0, your DB copy probably doesn't have that year. Try an older year.

## 3. Point the client at the local backend

In the safety-data-client folder, create `.env.local` (it's git-ignored and overrides the other env files):

```
VITE_API_ANYWAY_URL=http://127.0.0.1:8080
```

Run the client (`npm run dev`) and open it at **http://127.0.0.1:3000**, not `localhost:3000`.

> Why 127.0.0.1 in both places: the login cookie belongs to the host you logged in on.
> If the API is `127.0.0.1` and the client is `localhost`, the browser treats them as different sites and won't send the cookie.

## 4. Log in locally (only if you need a logged-in user)

Login uses Google OAuth, so:

- `GOOGLE_LOGIN_CLIENT_ID` and `GOOGLE_LOGIN_CLIENT_SECRET` must be set in your `.env`.
- That Google OAuth client must allow the redirect URI `http://127.0.0.1:8080/sd-callback/google`.

Ask a maintainer for credentials that allow this redirect URI.

Then log in from the client. The first login creates your safety-data user.

## 5. Give your user a grant (e.g. the polygon filter)

The polygon filter needs the `polygon_filtering` grant.

1. Create the grant if your DB doesn't have it yet:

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
| `401` on `/involved` with a polygon | Not logged in, the cookie isn't sent (see step 3), or the user doesn't have the grant (step 5). The response body names the missing `grant`. |
| CORS error in the browser console | `SERVER_ENV=dev` isn't set (step 1), or the client isn't on port 3000. |
| `/involved` returns empty data | The safety-data tables aren't loaded (step 2). |
| Google says `redirect_uri_mismatch` | The OAuth client doesn't allow `http://127.0.0.1:8080/sd-callback/google` (step 4). |
