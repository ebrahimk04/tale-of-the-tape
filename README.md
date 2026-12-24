# Tale of the Tape

Pick two UFC fighters and see how they match up: reach, striking, takedowns, defense and finish rate, side by side.

Built with Python, FastAPI, SQLite and Docker. Stats come from [Cito API](https://citoapi.com).

## Run it

You need [Docker](https://docs.docker.com/get-started/get-docker/).

```
docker compose up --build
```

Open http://localhost:8000. Without an API key it runs in demo mode with made-up fighters.

**To use real fighters:** get a free Cito key, copy `.env.example` to `.env`, paste the key after `CITO_API_KEY=`, and run the command again.

**If a stat says "No data":** this prints what Cito sent and which stats the app recognized. Add any missing field name to `app/stats.py`.

```
docker compose run --rm web python -m scripts.check_fighter "Islam Makhachev"
```

## How it works

```mermaid
flowchart LR
    Browser --> App[FastAPI app]
    App --> Saved{Saved in the last 7 days?}
    Saved -- yes --> DB[(SQLite)]
    Saved -- no --> Cito[Cito API]
    Cito --> DB
```

| File | What it does |
|---|---|
| `app/main.py` | The web page and its error messages |
| `app/cito.py` | Calls the API and decides when to use saved data |
| `app/store.py` | Saves responses and counts API calls |
| `app/stats.py` | Turns the raw data into comparison rows |

## Design choices

- **Saving responses.** The free plan allows 500 calls a month and a new matchup takes at least 4. Saved fighters cost nothing for a week.
- **A monthly limit.** The app stops at 450 calls, so visitors can't use up the whole plan.
- **Old data over errors.** If Cito is down, the app shows the last saved copy.
- **SQLite.** One small server doesn't need a separate database. Running several copies of the app would mean switching to something like Postgres.
- **No public JSON API.** Cito's terms allow showing the data in an app but not passing it on as a data feed.

## Tests

```
pip install -r requirements-dev.txt
python -m pytest
```

Tests use a fake version of the API, so they don't need a key. GitHub Actions runs them on every push, then builds the container and checks that it starts.

---

Fan project, not affiliated with the UFC.
