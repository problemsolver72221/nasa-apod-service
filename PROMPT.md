# NASA APOD Service — Prompt History

Cursor (an AI assistant) was used to implement this take-home assignment.

The complete prompt history is recorded below. No secrets or API keys other than the public `DEMO_KEY` are included. Hidden chain-of-thought is not included.

## Prompt 1

You are a senior Python/Django engineer completing a time-boxed take-home assignment.

Build the complete application directly in this repository. Do not merely describe the solution or give me code snippets. Create all required source files, configuration, migrations, tests, documentation, and Docker files. Run the test suite and fix failures before finishing.

# Time constraint

Treat this as a maximum 3-hour implementation. Prioritize a clean, reliable, reviewable MVP over unnecessary features or abstraction.

Do not add a frontend, authentication system, background task queue, Redis, Kubernetes configuration, or other infrastructure that is not required.

# Assignment

Develop a Django application using Django REST Framework that does the following:

1. Retrieves NASA's Astronomy Picture of the Day using the official NASA APOD API.
2. Uses the APOD title or explanation to retrieve additional information about the subject.
3. Persists the NASA response and supplemental information in a relational database.
4. Exposes a REST API endpoint with an optional date parameter.
5. Includes unit tests.
6. Runs in Docker and listens on port 8080.
7. Includes a README documenting setup, assumptions, design decisions, limitations, and possible future improvements.
8. Includes the complete AI prompt history in PROMPT.md.

# Technical decisions

Use these implementation choices unless a genuine compatibility issue requires a small adjustment:

- Python 3.12
- Django
- Django REST Framework
- SQLite for the relational database
- `requests` for external HTTP requests
- `unittest`, Django `TestCase`, and `unittest.mock`
- Gunicorn for the Docker production server
- Wikipedia's MediaWiki API for supplemental information
- Environment variables for configuration
- Exact dependency versions pinned in `requirements.txt`

Use a Django project named `config` and a Django app named `apod`.

# Required API endpoint

Implement:

GET /api/apod/

It accepts an optional query parameter:

GET /api/apod/?date=YYYY-MM-DD

Behavior:

- When `date` is supplied, validate that it is a real ISO date in `YYYY-MM-DD` format.
- Reject malformed dates with HTTP 400.
- Reject dates before NASA APOD's supported starting date, 1995-06-16, with HTTP 400.
- Reject future dates with HTTP 400.
- When no date is supplied, call NASA without a date parameter so NASA determines the current APOD.
- Retrieve APOD data from:

  https://api.nasa.gov/planetary/apod

- Read the NASA API key from the `NASA_API_KEY` environment variable.
- Fall back to `DEMO_KEY` when `NASA_API_KEY` is not set so the application can be evaluated easily.
- Document the DEMO_KEY rate-limit assumption in the README.
- Use an HTTP timeout rather than allowing requests to hang indefinitely.
- Do not expose the configured API key in API responses or logs.

# Persistence and caching

Create a model similar to `AstronomyPicture`, using sensible field names and constraints.

It must persist at least:

- APOD date, unique
- title
- explanation
- media type
- NASA media URL
- NASA HD URL, when present
- copyright, when present
- service version, when present
- complete NASA response in a JSONField
- complete structured supplemental result in a JSONField
- supplemental source name
- created timestamp
- updated timestamp

The complete NASA API response must be preserved, including fields not explicitly represented as model columns.

For a request containing a specific date:

- Return the persisted record when one already exists.
- Do not make duplicate NASA or Wikipedia network requests for a cached date.
- Return an indicator such as `"cached": true` in this case.

For a newly retrieved APOD:

- Fetch NASA data.
- Fetch supplemental information.
- Save both in the database.
- Return `"cached": false`.

Use `update_or_create` or an equivalent safe persistence approach so a unique date cannot create duplicate records.

# Supplemental Wikipedia information

Do not use a paid service or require another API key.

Use Wikipedia's MediaWiki API:

https://en.wikipedia.org/w/api.php

Implement the supplemental lookup in a dedicated service module.

Suggested flow:

1. Use the NASA APOD title as the initial Wikipedia search query.
2. Call MediaWiki with `action=query`, `list=search`, `format=json`, and `srsearch`.
3. Select the first sensible search result.
4. Fetch an introductory plain-text extract and canonical page URL using another MediaWiki query, for example with:
   - `action=query`
   - `prop=extracts|info`
   - `exintro=1`
   - `explaintext=1`
   - `inprop=url`
5. Return structured data similar to:

{
  "source": "Wikipedia",
  "query": "search term",
  "page_title": "Article title",
  "summary": "Introductory extract",
  "page_url": "https://...",
  "page_id": 123,
  "search_result_count": 10
}

If the title produces no result, make one reasonable fallback search based on the NASA explanation. Keep the fallback deterministic and simple; do not add an LLM dependency.

Send a descriptive User-Agent header and use an HTTP timeout.

Supplemental lookup failure must not discard a successfully retrieved NASA APOD. When Wikipedia is unavailable or returns no suitable result:

- Persist a structured supplemental object explaining the failure or lack of results.
- Return the NASA information successfully with HTTP 200.
- Do not return a fake Wikipedia summary.

# Response shape

Return JSON with this general structure:

{
  "media_url": "https://...",
  "nasa": {
    "...": "the complete original NASA API response"
  },
  "supplemental": {
    "...": "the structured Wikipedia information or structured error"
  },
  "cached": false
}

Requirements:

- `nasa` must contain the complete original NASA APOD response.
- `supplemental` must contain the persisted supplemental result.
- `media_url` should use NASA's `hdurl` for image APODs when available; otherwise use NASA's `url`.
- APOD entries can have `media_type` equal to `video`; do not assume every APOD has an `hdurl`.
- Return JSON, not an HTML template.

# Error handling

Use clear, consistent JSON errors.

At minimum handle:

- Invalid date: HTTP 400
- Unsupported date before 1995-06-16: HTTP 400
- Future date: HTTP 400
- NASA timeout: HTTP 502
- NASA connection failure: HTTP 502
- NASA non-2xx response: HTTP 502
- Invalid or incomplete NASA JSON response: HTTP 502
- Database errors: do not silently swallow them

A suitable error shape is:

{
  "error": {
    "code": "invalid_date",
    "message": "The date must use YYYY-MM-DD format."
  }
}

Do not leak stack traces, secrets, or raw internal exceptions in API responses.

# Suggested structure

Use a clear structure similar to:

.
├── apod/
│   ├── migrations/
│   │   └── 0001_initial.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── nasa.py
│   │   └── wikipedia.py
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_api.py
│   │   ├── test_models.py
│   │   └── test_services.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── serializers.py
│   ├── urls.py
│   └── views.py
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── README.md
├── PROMPT.md
├── entrypoint.sh
├── manage.py
└── requirements.txt

Small deviations are acceptable when they improve clarity, but keep NASA and Wikipedia API logic out of the view.

# Testing requirements

Write meaningful unit tests. Tests must never call the real NASA or Wikipedia services.

Use `unittest.mock.patch` or another standard-library mocking mechanism to mock HTTP calls.

Cover at least:

1. A valid explicit date returns HTTP 200.
2. A request without a date returns HTTP 200.
3. The response contains `media_url`, the complete NASA object, supplemental data, and `cached`.
4. A malformed date returns HTTP 400.
5. A date before 1995-06-16 returns HTTP 400.
6. A future date returns HTTP 400.
7. A NASA image response prefers `hdurl` for `media_url`.
8. A NASA video response works without `hdurl`.
9. A NASA timeout or connection error returns HTTP 502.
10. A NASA non-success response returns HTTP 502.
11. A Wikipedia success is persisted and returned.
12. A Wikipedia failure still returns the NASA data with structured supplemental error information.
13. A second request for the same explicit date uses the database and does not call either external service again.
14. The APOD date is unique in the database.
15. The complete NASA JSON payload is persisted without dropping extra fields.

Prefer testing observable behavior over testing implementation details.

Run:

python manage.py makemigrations --check
python manage.py migrate
python manage.py test

Fix any failures.

# Docker requirements

Create a production-oriented Dockerfile that:

- Uses an official Python 3.12 slim base image.
- Installs dependencies from `requirements.txt`.
- Avoids running as root in the final container when reasonably practical.
- Copies the application into the image.
- Exposes port 8080.
- Uses Gunicorn.
- Binds to `0.0.0.0:8080`.
- Runs database migrations before starting Gunicorn, using an `entrypoint.sh` or equivalent.
- Has an executable entrypoint script.
- Uses unbuffered Python output.

The following commands should work:

docker build -t nasa-apod-service .
docker run --rm -p 8080:8080 -e NASA_API_KEY=DEMO_KEY nasa-apod-service

After starting the container, this should work:

curl "http://localhost:8080/api/apod/"
curl "http://localhost:8080/api/apod/?date=2024-01-01"

Also create `.dockerignore` so virtual environments, caches, Git metadata, local database files, and test artifacts are not copied into the image.

Build the Docker image if Docker is available in the environment. If Docker is unavailable, inspect the Dockerfile carefully and document that the image could not be executed locally.

# Configuration requirements

Create `.env.example` containing documented example variables such as:

NASA_API_KEY=DEMO_KEY
DJANGO_SECRET_KEY=replace-me
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

Do not commit a real secret.

Settings should:

- Read configuration from environment variables without requiring a heavy settings package.
- Use a safe default secret only for local challenge evaluation and clearly document that it must be replaced in production.
- Parse DEBUG as a boolean.
- Parse allowed hosts from a comma-separated environment value.
- use SQLite by default.
- support running tests without additional setup.

# README.md requirements

Write a polished README containing:

1. Project overview.
2. Architecture and request flow.
3. Technology choices.
4. Local setup instructions.
5. Docker build and run instructions.
6. API endpoint documentation.
7. Query parameter documentation.
8. Example curl commands.
9. Example success and error responses.
10. Test instructions.
11. Environment variables.
12. Database model summary.
13. External API behavior and caching behavior.
14. Error-handling behavior.
15. A clearly labeled `Assumptions` section.
16. A clearly labeled `Trade-offs and limitations` section.
17. A clearly labeled `What I would improve with more time` section.
18. A note that the implementation was intentionally scoped to a three-hour MVP.
19. A note explaining that AI assistance was used and that the prompt history is available in `PROMPT.md`.

Document at least these assumptions:

- SQLite is acceptable as the required relational database for this time-boxed challenge.
- `DEMO_KEY` is used when no NASA key is configured and is subject to NASA's rate limits.
- Wikipedia's first relevant search result is adequate supplemental information for an MVP.
- Supplemental lookup failure should not make otherwise valid NASA data unavailable.
- An APOD may be an image or a video.
- Cached records are not automatically refreshed during this MVP.
- The server's current date is used to reject future explicit dates.
- The application stores external API payloads in JSONFields to preserve the complete collected data.

The `What I would improve with more time` section should mention realistic improvements such as:

- PostgreSQL support and production database configuration
- retries with exponential backoff
- background refresh jobs
- cache expiry or manual refresh behavior
- richer entity extraction for Wikipedia searches
- API schema/OpenAPI documentation
- metrics, tracing, and structured logging
- pagination or list/history endpoints
- rate limiting
- CI pipeline
- security hardening and secret management

Do not claim features were implemented when they were not.

# PROMPT.md requirements

Create `PROMPT.md`.

It must contain:

- A heading identifying the project.
- A brief statement that Cursor or another AI assistant was used.
- This entire initial prompt copied verbatim under a heading such as `Prompt 1`.
- Any subsequent prompts supplied during this implementation, in chronological order.
- Do not include secrets, API keys other than the public `DEMO_KEY`, hidden chain-of-thought, or fabricated prompts.
- If no follow-up prompts exist, explicitly state that there were no additional prompts.

The assignment asks for the complete prompt history, so do not replace the prompt with a short summary.

# Code quality

Follow these standards:

- Keep functions focused.
- Add type hints where useful.
- Use clear names.
- Use Django conventions.
- Avoid needless abstractions.
- Do not leave TODO placeholders for required functionality.
- Do not commit generated cache files or a populated local SQLite database.
- Do not hardcode secrets.
- Use logging for external-service failures, while avoiding sensitive values.
- Add concise docstrings where they improve readability.
- Format the code consistently.
- Ensure imports and files are clean.
- Register the model in Django admin as a small usability improvement, but do not spend significant time customizing admin.

# Completion checklist

Before finishing:

1. Inspect all generated files for consistency.
2. Ensure the initial migration is committed.
3. Run migration checks.
4. Run the complete test suite.
5. Fix all test failures.
6. Confirm the endpoint routing includes `/api/apod/`.
7. Confirm the application listens on port 8080 in Docker.
8. Confirm no real secrets are present.
9. Confirm README has assumptions and future-improvements sections.
10. Confirm PROMPT.md contains this complete prompt.
11. Confirm the NASA response is retained completely.
12. Confirm repeated explicit-date requests use persisted data.
13. Confirm Wikipedia failure does not cause loss of valid NASA data.
14. Provide a final concise report listing:
    - files created,
    - commands run,
    - test results,
    - Docker validation result,
    - assumptions or limitations that remain.

Start implementing now. Make reasonable decisions independently and complete the repository without waiting for further confirmation.

## Subsequent prompts

Prompts are listed in chronological order. Secrets were redacted. The public `DEMO_KEY` is the only API key value included in this file.

### Prompt 2

please install docker and run the application

### Prompt 3

tell me what all apis key you need

### Prompt 4

this is my api key [REDACTED]

The NASA API key supplied in chat was not copied into this file.

### Prompt 5

please push this changes to vercel and github and make sure everything is working before pushing make sure you created readme with all details about this project and apis and apis with all details and give curl request and make sure it works in vercel too and make sure this all you have implemented * Documentation: If you made any assumptions while building your script, document them in the README.
* AI Tool Usage: You should utilize an AI assistant (Claude Code, Cursor, Github Copilot, Gemini), please include the complete prompt history in a Markdown file named PROMPT.md.
* Optional Post-Challenge Notes: Include a section detailing any features or improvements you would have implemented with more time.

Develop a Django application using Django Rest Framework that meets the following requirements:

1. NASA APOD Retrieval: Fetch the Astronomy Picture of the Day (APOD) using the official NASA API.
2. Supplemental Data Gathering: Based on the APOD's title or description, retrieve additional details about the photo. You may use any external source(s), such as:
 * Wikipedia (using its API: https://www.mediawiki.org/wiki/API)
 * Google Search results
 * An LLM (Large Language Model)
3. Data Persistence: Store both the collected NASA and supplemental data in a Model, utilizing a Relational Database (e.g., PostgreSQL, MySQL, SQLite).
4. API Endpoint Creation: Implement an API endpoint that accepts an optional date parameter and returns a JSON response containing:
 * A link to the photo/media.
 * The complete information from the NASA API.
 * The additional information gathered in step 2.
5. Testing: Include unit tests for the application. While unittest is preferred, pytest is an acceptable alternative.
6. Dockerize: Include a Dockerfile that will deploy your application, listening on port :8080
