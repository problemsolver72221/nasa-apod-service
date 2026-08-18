# NASA APOD Service

Django REST API that fetches NASA's Astronomy Picture of the Day, enriches it with Wikipedia context, persists both payloads in SQLite, and returns JSON.

This implementation is intentionally scoped to a **three-hour MVP**. AI assistance (Cursor) was used; the complete prompt history is in [`PROMPT.md`](PROMPT.md).

## Requirements implemented

| Requirement | How it is implemented |
| --- | --- |
| NASA APOD retrieval | `apod/services/nasa.py` calls `https://api.nasa.gov/planetary/apod` |
| Supplemental details | `apod/services/wikipedia.py` uses the MediaWiki API (no extra API key) |
| Relational persistence | Django model `AstronomyPicture` on SQLite |
| REST endpoint with optional date | `GET /api/apod/` and `GET /api/apod/?date=YYYY-MM-DD` |
| Unit tests | Django `TestCase` + `unittest.mock` (27 tests) |
| Docker on port 8080 | `Dockerfile` + Gunicorn via `entrypoint.sh` |

## Project overview

`GET /api/apod/` returns one APOD entry.

- With a valid `date`, a stored row is returned without calling NASA or Wikipedia again (`"cached": true`).
- With a new date, or with no date, the service calls NASA, then Wikipedia, stores both results, and returns `"cached": false`.
- Wikipedia failures do not drop a successful NASA payload.

## Architecture and request flow

```
Client
  -> GET /api/apod/  or  GET /api/apod/?date=YYYY-MM-DD
     -> date validation
     -> retrieve_astronomy_picture
          -> SQLite cache (explicit dates only)
          -> NASA APOD API
          -> Wikipedia MediaWiki API
          -> AstronomyPicture.update_or_create
     -> JSON: media_url + nasa + supplemental + cached
```

1. Validate optional `date` (ISO `YYYY-MM-DD`, not before 1995-06-16, not in the future).
2. If an explicit date already exists in SQLite, return it with `"cached": true`.
3. Otherwise call NASA. If no date was provided, omit NASA's `date` query parameter so NASA chooses the current APOD.
4. Search Wikipedia using the APOD title; if that misses, retry once with a short phrase from the explanation.
5. Persist both JSON payloads with `update_or_create` on `apod_date`.
6. Return JSON.

## Technology choices

| Choice | Version / note |
| --- | --- |
| Python | 3.12 (`python:3.12-slim` in Docker; `.python-version` for Vercel) |
| Django | 4.2.23 LTS |
| Django REST Framework | 3.15.2 |
| Database | SQLite |
| HTTP client | `requests` 2.32.5 |
| Tests | `unittest`, Django `TestCase`, `unittest.mock` |
| Docker server | Gunicorn on `0.0.0.0:8080` |
| Supplemental source | Wikipedia MediaWiki API |
| Hosting | Docker locally; Vercel Functions in the cloud |

## API keys

Only **one** external API key is used:

| Key | Required | Where to get it | Used for |
| --- | --- | --- | --- |
| `NASA_API_KEY` | No (falls back to `DEMO_KEY`) | [https://api.nasa.gov](https://api.nasa.gov) | NASA APOD |

Wikipedia does **not** require an API key. Do not commit a real NASA key. Put it in `.env` locally or in Vercel project environment variables.

`DEMO_KEY` is NASA's shared demo credential and is rate-limited (typically about 30 requests per hour). Use a personal key for evaluation or production.

## External APIs used by this service

### 1. NASA Astronomy Picture of the Day

- **Docs:** [https://api.nasa.gov](https://api.nasa.gov)
- **Endpoint:** `GET https://api.nasa.gov/planetary/apod`
- **Auth:** query parameter `api_key`
- **Query parameters sent by this app:**
  - `api_key` — from `NASA_API_KEY`, or `DEMO_KEY`
  - `date` — only when the client supplied `?date=YYYY-MM-DD`

The NASA JSON body is stored and returned **in full**, including fields this app does not map to columns (for example nested `resource` objects).

Typical NASA fields: `date`, `title`, `explanation`, `url`, `hdurl` (images only), `media_type` (`image` or `video`), `copyright`, `service_version`.

The API key is never written to logs or HTTP responses.

### 2. Wikipedia MediaWiki API

- **Docs:** [https://www.mediawiki.org/wiki/API](https://www.mediawiki.org/wiki/API)
- **Endpoint:** `GET https://en.wikipedia.org/w/api.php`
- **Auth:** none. A descriptive `User-Agent` is sent.

**Search request**

- `action=query`
- `list=search`
- `format=json`
- `srsearch=<APOD title>`

The first non-disambiguation hit is used. If the title search is empty, one fallback search is made from the first sentence of the NASA explanation (capped at 12 words).

**Extract request**

- `action=query`
- `prop=extracts|info`
- `exintro=1`
- `explaintext=1`
- `inprop=url`
- `pageids=<id>`

Returned supplemental object (success):

```json
{
  "source": "Wikipedia",
  "query": "search term",
  "page_title": "Article title",
  "summary": "Introductory extract",
  "page_url": "https://en.wikipedia.org/wiki/...",
  "page_id": 123,
  "search_result_count": 10
}
```

On Wikipedia failure the NASA data is still returned with HTTP 200 and a structured `supplemental.error`. No fake summary is invented.

## This application's REST API

Base paths:

| Environment | Base URL |
| --- | --- |
| Local Django / Docker | `http://localhost:8080` |
| Vercel production | `https://nasa-apod-service.vercel.app` |

### `GET /`

Service discovery JSON pointing at the APOD endpoint.

### `GET /api/apod/`

Returns one Astronomy Picture of the Day plus Wikipedia supplemental data.

#### Query parameters

| Parameter | Required | Description |
| --- | --- | --- |
| `date` | No | ISO date `YYYY-MM-DD`. When omitted, NASA selects the current APOD. |

Validation:

- Must match `YYYY-MM-DD` and be a real calendar date.
- Must not be before NASA APOD's start date `1995-06-16`.
- Must not be after the server's current date.

#### Success response shape

```json
{
  "media_url": "https://...",
  "nasa": { "...": "complete original NASA APOD JSON" },
  "supplemental": { "...": "Wikipedia result or structured error" },
  "cached": false
}
```

- `media_url` uses NASA `hdurl` for images when present; otherwise NASA `url`.
- Video APODs work without `hdurl`.
- `cached` is `true` only when an explicit date was already in the database.

#### Error response shape

```json
{
  "error": {
    "code": "invalid_date",
    "message": "The date must use YYYY-MM-DD format."
  }
}
```

| Situation | HTTP | Code |
| --- | --- | --- |
| Malformed date | 400 | `invalid_date` |
| Date before 1995-06-16 | 400 | `unsupported_date` |
| Future date | 400 | `future_date` |
| NASA timeout | 502 | `nasa_timeout` |
| NASA connection failure | 502 | `nasa_connection_error` |
| NASA non-2xx response | 502 | `nasa_http_error` |
| Invalid or incomplete NASA JSON | 502 | `nasa_invalid_response` |
| Unexpected server/database errors | 500 | `internal_error` |

## Example curl requests

Replace `BASE` with `http://localhost:8080` or your Vercel URL.

```bash
# Current APOD (NASA chooses the date)
curl "$BASE/api/apod/"

# Specific date
curl "$BASE/api/apod/?date=2024-01-01"

# Pretty-print
curl -sS "$BASE/api/apod/?date=2024-01-01" | python3 -m json.tool

# Invalid date (expect HTTP 400)
curl -i "$BASE/api/apod/?date=01-01-2024"

# Too early (expect HTTP 400)
curl -i "$BASE/api/apod/?date=1995-06-15"

# Future date (expect HTTP 400)
curl -i "$BASE/api/apod/?date=2099-01-01"
```

Local / Docker:

```bash
curl "http://localhost:8080/api/apod/"
curl "http://localhost:8080/api/apod/?date=2024-01-01"
```

Vercel (production):

```bash
curl "https://nasa-apod-service.vercel.app/api/apod/"
curl "https://nasa-apod-service.vercel.app/api/apod/?date=2024-01-01"
```

### Example success body

```json
{
  "media_url": "https://apod.nasa.gov/apod/image/galaxy_hd.jpg",
  "nasa": {
    "date": "2024-01-01",
    "title": "NGC 1234: A Nearby Galaxy",
    "explanation": "NGC 1234 is a spiral galaxy.",
    "url": "https://apod.nasa.gov/apod/image/galaxy.jpg",
    "hdurl": "https://apod.nasa.gov/apod/image/galaxy_hd.jpg",
    "media_type": "image",
    "service_version": "v1",
    "copyright": "Example Observer"
  },
  "supplemental": {
    "source": "Wikipedia",
    "query": "NGC 1234: A Nearby Galaxy",
    "page_title": "Spiral galaxy",
    "summary": "A spiral galaxy is a type of galaxy characterized by a spiral structure.",
    "page_url": "https://en.wikipedia.org/wiki/Spiral_galaxy",
    "page_id": 42481,
    "search_result_count": 10
  },
  "cached": false
}
```

## Local setup

Python 3.10+ recommended (3.12 preferred).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
export NASA_API_KEY=DEMO_KEY
export DJANGO_SECRET_KEY=replace-me
export DJANGO_DEBUG=true
export DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
python manage.py migrate
python manage.py runserver 8080
```

## Docker

```bash
docker build -t nasa-apod-service .
docker run --rm -p 8080:8080 -e NASA_API_KEY=DEMO_KEY nasa-apod-service
```

The image runs migrations, then starts Gunicorn on `0.0.0.0:8080` as a non-root user with unbuffered Python output.

On this machine the image was built and the container was verified with live curl against port 8080.

## Vercel

Vercel detects Django via `manage.py` and serves `config/wsgi.py` as a Function.

Cloud-specific behavior:

- `VERCEL=1` is set by the platform.
- SQLite is written to `/tmp/nasa-apod.sqlite3` because the app filesystem is read-only.
- Migrations run on Function cold start.
- `ALLOWED_HOSTS` includes `.vercel.app`.
- Function `maxDuration` is 60 seconds in `vercel.json` so NASA + Wikipedia can finish.

Set these project environment variables (Production and Preview):

- `NASA_API_KEY`
- `DJANGO_SECRET_KEY`

```bash
vercel env add NASA_API_KEY
vercel env add DJANGO_SECRET_KEY
vercel --prod
```

SQLite on Vercel is **ephemeral**. Cache does not survive new instances. Docker/local SQLite is the durable store for this MVP. PostgreSQL would be the production follow-up.

## Tests

Tests mock NASA and Wikipedia HTTP calls. They never hit the live APIs.

```bash
python manage.py makemigrations --check
python manage.py migrate
python manage.py test
```

Covered behavior includes valid/missing dates, malformed/early/future dates, image `hdurl` vs video `url`, NASA 502 paths, Wikipedia success and failure, cache-on-repeat explicit date, unique `apod_date`, and full NASA JSON persistence.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `NASA_API_KEY` | `DEMO_KEY` | NASA APOD API key |
| `DJANGO_SECRET_KEY` | evaluation default | Django signing secret; replace in production |
| `DJANGO_DEBUG` | `false` | Boolean (`1`/`true`/`yes`/`on`) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hosts; Vercel adds `.vercel.app` |
| `DJANGO_DB_PATH` | `db.sqlite3` locally, `/tmp/nasa-apod.sqlite3` on Vercel | SQLite file |
| `EXTERNAL_HTTP_TIMEOUT` | `10` | Seconds for NASA and Wikipedia |
| `DJANGO_LOG_LEVEL` | `INFO` | `apod` logger level |

## Database model

`AstronomyPicture` stores one row per APOD date:

- `apod_date` (unique)
- `title`, `explanation`, `media_type`
- `nasa_url`, optional `nasa_hdurl`
- optional `copyright`, optional `service_version`
- `nasa_payload` (complete NASA JSON)
- `supplemental_payload` (Wikipedia result or structured error)
- `supplemental_source`
- `created_at`, `updated_at`

## Assumptions

- SQLite is acceptable as the relational database for this time-boxed challenge.
- `DEMO_KEY` is used when no NASA key is configured and is subject to NASA's rate limits.
- Wikipedia's first relevant search result is adequate supplemental information for an MVP. Google Search and LLMs were not used so the app needs no extra paid keys.
- Supplemental lookup failure should not make otherwise valid NASA data unavailable.
- An APOD may be an image or a video. `media_url` uses `hdurl` for images when present; otherwise it uses `url`.
- Cached records are not automatically refreshed during this MVP.
- The server's current date is used to reject future explicit dates.
- External API payloads are stored in JSONFields to preserve the complete collected data.
- NASA's "current" APOD is defined by NASA when no date is sent.
- On Vercel, SQLite in `/tmp` is acceptable for a demo Function; it is not durable across instances.
- Docker remains the assignment's primary production-shaped runtime (port 8080). Vercel is an additional cloud deploy.

## Trade-offs and limitations

- SQLite and a single Gunicorn worker are not a multi-node topology.
- Vercel cache is ephemeral.
- No authentication, rate limiting, list endpoint, or cache expiry.
- Wikipedia matching is title/first-sentence search, not entity extraction.
- Django admin static files are not a focus of the Docker image.
- The default `DJANGO_SECRET_KEY` is evaluation-only.

## What I would improve with more time

Optional post-challenge notes:

- PostgreSQL support and production database configuration (especially for Vercel)
- Retries with exponential backoff for NASA and Wikipedia
- Background refresh jobs
- Cache expiry or a manual refresh parameter
- Richer entity extraction for Wikipedia searches
- API schema / OpenAPI documentation
- Metrics, tracing, and structured logging
- Pagination or list/history endpoints
- Rate limiting
- A CI pipeline
- Security hardening and secret management (no default secret, health checks, tighter `ALLOWED_HOSTS`)

None of the items above are claimed as implemented.
