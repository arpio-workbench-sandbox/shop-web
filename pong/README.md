# Pong

A browser Pong game (React + canvas) with a Python (FastAPI) leaderboard API backed by
DynamoDB. The leaderboard shows the **top 10 scores from the past 7 days**.

## How to play

You control the left paddle (mouse, touch, `W`/`S`, or `↑`/`↓`; space pauses) against a CPU
paddle. Each point you win is +1. The ball speeds up with every paddle hit. The game ends when
the CPU has scored 3, and then you can save your score under your name.

## Layout

```
pong/
  backend/   FastAPI app (leaderboard/), Lambda entry point, pytest suite (moto)
    scripts/local_table.py   creates a DynamoDB Local table from the CloudFormation template
  frontend/  Vite + React app, src/game/engine.js (pure, unit-tested game logic)
  infra/     template.yaml (CloudFormation) and deploy.sh
```

## API

| Method | Path               | Body / response |
|--------|--------------------|-----------------|
| GET    | `/api/leaderboard` | `{"window_days": 7, "scores": [{"player", "score", "created_at"}, ...]}`, at most 10, highest first, ties go to the earlier score |
| POST   | `/api/scores`      | `{"player": "Ada", "score": 7}` → `201` with the stored entry. Player is 1–20 chars (whitespace collapsed); score is an integer from 0 to 1000 |

## DynamoDB design

One table, defined in `infra/template.yaml`. CloudFormation generates its name, and the API
reads it from `LEADERBOARD_TABLE`, which is required and has no default.

| attribute    | type | notes |
|--------------|------|-------|
| `pk`         | S    | partition key, always `SCORES` |
| `sk`         | S    | sort key, `<ISO-8601 UTC timestamp>#<uuid>` |
| `player`     | S    | |
| `score`      | N    | |
| `created_at` | S    | |
| `expires_at` | N    | TTL attribute, created + 8 days |

The top 10 comes from one `Query` (`pk = SCORES AND sk >= now - 7d`), with the results ranked
by score in the API. TTL keeps the partition down to about a week of games, so that query stays
small. If traffic ever grows to many thousands of games a day, shard `pk` by day, or keep a
precomputed top-10 item.

## Deploying to AWS

Everything is one CloudFormation stack (`infra/template.yaml`):

| Piece | What it is |
|-------|------------|
| `LeaderboardTable` | DynamoDB, on-demand, TTL on `expires_at`, point-in-time recovery, CloudFormation-generated name, `DeletionPolicy: Retain` |
| `ApiFunction` | Lambda (Python 3.12, arm64) running the FastAPI app via Mangum. `LEADERBOARD_TABLE` is set to the table's generated name; its role can only `Query` and `PutItem` on that table |
| `HttpApi` | API Gateway HTTP API with just the two routes, throttled (50 req/s, burst 100 by default) |
| `SiteBucket` + `Distribution` | Private S3 bucket for the built frontend, served by CloudFront through Origin Access Control. CloudFront forwards `/api/*` to the HTTP API, so the site and API share one origin and need no CORS |

Deploy (needs the AWS CLI v2, Python 3.12 with pip, Node, and an existing S3 bucket for the Lambda zip):

```bash
ARTIFACT_BUCKET=my-cfn-artifacts ./pong/infra/deploy.sh            # stack name defaults to "pong"
ARTIFACT_BUCKET=my-cfn-artifacts ./pong/infra/deploy.sh pong-staging
```

The script builds the Lambda package for arm64, builds the frontend, runs
`aws cloudformation package` + `deploy`, uploads the site with cache headers (hashed assets
cached for a year, `index.html` always revalidated), invalidates CloudFront, and prints the URL.
`BUILD_ONLY=1` does just the builds, without touching AWS.

Stack outputs include `SiteUrl`, `ApiEndpoint`, and the exported `LeaderboardTableName` /
`LeaderboardTableArn`.

**Tearing down:** the table is retained when the stack is deleted, so scores survive. Empty the
site bucket before deleting the stack, or the delete fails.

## Running locally

```bash
# Backend
cd pong/backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest          # moto, no AWS needed; also lints infra/template.yaml

# Table in DynamoDB Local (e.g. docker run -p 8001:8000 amazon/dynamodb-local).
# The script refuses to run without DYNAMODB_ENDPOINT_URL; AWS tables come from CloudFormation.
export DYNAMODB_ENDPOINT_URL=http://localhost:8001
.venv/bin/python -m scripts.local_table                     # creates PongLeaderboard-local
LEADERBOARD_TABLE=PongLeaderboard-local .venv/bin/uvicorn leaderboard.app:app --reload --port 8000

# Frontend (dev server proxies /api to :8000)
cd pong/frontend
npm install
npm test        # engine unit tests
npm run dev     # http://localhost:5173
```

## Known limitations

- **Scores are reported by the client,** so a determined player could post a fake one. The API
  bounds-checks the value and API Gateway throttles requests, but the brief didn't call for
  anti-cheat measures such as server-side game verification or signed sessions.
- **The API Gateway endpoint is also reachable directly,** not only through CloudFront. That
  doesn't widen what a client can do, but CloudFront-only access would need a shared-secret
  header or a WAF.
- **No custom domain.** The site uses the default `*.cloudfront.net` domain.
- **The leaderboard only refreshes** on page load and after you save a score.
- **The React components have no automated tests.** The game engine and the backend do.
