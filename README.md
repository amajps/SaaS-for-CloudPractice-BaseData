# BaseData

BaseData is a multi-tenant internal knowledge base for IT companies, implemented for Practical Work 6 in a university Cloud Computing course. Staff can create, search, read and delete articles in their assigned department. Organisation administrators can manage both departments and change article assignments.

## Architecture

```mermaid
flowchart LR
    C["CyberSec users"] --> N["Nginx · static UI and reverse proxy"]
    T["CloudTech users"] --> N
    N --> F["Shared FastAPI application"]
    F --> M[("master.db · organisations, users, plans")]
    F --> A[("cybersec.db · CyberSec articles")]
    F --> B[("cloudtech.db · CloudTech articles")]
```

The stack uses Python 3.12, FastAPI, SQLite, Nginx, Docker Compose, HTML5, CSS and vanilla JavaScript. HTTPX and pytest drive the acceptance tests. Direct Python dependencies are version-pinned in [backend requirements](backend/requirements.txt) and [test requirements](requirements-test.txt).

On each authenticated request, FastAPI verifies the HS256 JWT signature and expiration, then loads the current user, organisation, role, department and plan from `master.db`. The server checks the organisation’s stored filename against its own allowlist and connects to just that tenant database. Article queries filter by tenant ID, and UUIDv4 identifiers are unique across tenant files in practice. Employee article access is restricted to their department. An administrator has both departments within their organisation. Article author and tenant fields are set server-side. Each account uses a unique salted scrypt password hash.

| Organisation | Database | Plan | Maximum stored articles |
| --- | --- | --- | --- |
| CyberSec Solutions | `cybersec.db` | Free | 5 across the organisation |
| CloudTech Solutions | `cloudtech.db` | Pro | Unlimited, represented by SQL `NULL` |

FastAPI acquires a SQLite write lock with `BEGIN IMMEDIATE` before counting and inserting. Exhausting the allowance produces HTTP 409 with `PLAN_LIMIT_REACHED`. A deletion frees a slot. See [architecture details](docs/architecture.md) and [changes from Practical Work 5](docs/implementation_changes.md).

## Start the application

Install Docker Engine or Docker Desktop with Docker Compose v2. Run these commands from the BaseData directory. Building the images the first time requires access to Docker Hub and PyPI.

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://localhost:8080/api/health
```

Open [BaseData](http://localhost:8080) and the [Swagger UI](http://localhost:8080/docs). Compose exposes Nginx on loopback port 8080. On a Linux VM, open the URL on the VM or tunnel it from the host with `ssh -L 8080:127.0.0.1:8080 user@vm`.

FastAPI creates the three databases, tables and synthetic accounts when it starts. Initialization preserves existing records. The named Docker volume keeps articles across restarts and ordinary `docker compose down` commands. The health check becomes available after initialization.

You can copy `.env.example` to `.env` to change the port or supply a private signing key of at least 32 bytes. The default generates a random key at process startup, so restarting the backend signs users out. Swagger UI 5.32.0 ships with the backend and serves locally. Its license and notices are in [the bundled assets](backend/app/swagger/).

## Laboratory accounts

These credentials are public and intended for the local lab.

| Username | Password | Access |
| --- | --- | --- |
| `cybersec_devops` | `CyberSec123!` | CyberSec DevOps |
| `cybersec_security` | `CyberSec123!` | CyberSec Security |
| `cybersec_admin` | `CyberSec123!` | CyberSec administrator |
| `cloudtech_devops` | `CloudTech123!` | CloudTech DevOps |
| `cloudtech_security` | `CloudTech123!` | CloudTech Security |
| `cloudtech_admin` | `CloudTech123!` | CloudTech administrator |

## REST API

Protected routes require `Authorization: Bearer <token>`. Error bodies contain `error` and `message`. The quota error also includes `limit` and `current`.

| Method and route | Result |
| --- | --- |
| `POST /api/auth/login` | 200. Exchange a JSON username and password for a JWT. |
| `GET /api/auth/me` | 200. Get the current account, organisation and plan. |
| `GET /api/articles` | 200. List accessible article summaries. Optional `search` matches a substring of the title or body, ignoring case. |
| `POST /api/articles` | 201. Create an article from `title` and `body`. Administrators must also supply `department`. |
| `GET /api/articles/{article_id}` | 200. Read an accessible article. |
| `DELETE /api/articles/{article_id}` | 204. Delete an accessible article. |
| `PATCH /api/articles/{article_id}/department` | 200. Reassign an article as an organisation administrator. |
| `GET /api/usage` | 200. Get organisation-wide article usage and plan limit. |
| `GET /api/health` | 200. Check startup readiness. |

Authentication failures return 401. Requests for a known article in another department of the same organisation return 403. A UUID absent from the caller’s tenant database returns 404, including when it exists in the other organisation. Invalid input returns 422. Titles have 1–160 characters and bodies have 1–20,000 characters after trimming. Article content is displayed as plain text.

### Example requests

Run the following in Bash with curl and Python 3.12.

```bash
BASE=http://localhost:8080
TOKEN=$(curl -fsS "$BASE/api/auth/login" -H 'Content-Type: application/json' \
  -d '{"username":"cybersec_devops","password":"CyberSec123!"}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
ARTICLE=$(curl -fsS "$BASE/api/articles" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"title":"Sample runbook","body":"Check the build status."}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -fsS "$BASE/api/articles?search=runbook" -H "Authorization: Bearer $TOKEN"
curl -fsS "$BASE/api/articles/$ARTICLE" -H "Authorization: Bearer $TOKEN"
curl -fsS "$BASE/api/usage" -H "Authorization: Bearer $TOKEN"
curl -i -X DELETE "$BASE/api/articles/$ARTICLE" -H "Authorization: Bearer $TOKEN"
```

## Run the acceptance suite

Start the Compose application and use a lab deployment with zero articles in both organisations. Run the suite before the manual demo, without other writers. The suite checks starting counts and removes only articles it creates. It saves actual request and response evidence with passwords and JWTs redacted.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
python scripts/run_acceptance_tests.py
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` or use `.\.venv\Scripts\python.exe` directly. If you customized the port, pass `--base-url http://127.0.0.1:YOUR_PORT`. The default report is `evidence/acceptance.json`. For the recorded results and remaining Docker verification, see [test results](docs/test_results.md). For the defence walkthrough, see [demo guide](docs/demo_guide.md).

### Reset the laboratory databases

**Destructive. This removes the lab database volume and deletes all articles in both organisations.** Use it only on a disposable BaseData deployment.

```bash
docker compose down --volumes
docker compose up --build -d
```

The next startup recreates both organisations and all six accounts with empty articles.

## Project layout

| Directory | Contents |
| --- | --- |
| `backend/` | FastAPI app, SQLite schemas and seed logic, dependencies and Dockerfile |
| `frontend/` | Sign-in page, dashboard and article dialogs |
| `nginx/` | Static serving and reverse proxy configuration |
| `tests/`, `scripts/` | Live HTTP scenarios and acceptance runner |
| `docs/` | Architecture, Practical Work 5 reference, implementation changes, results and demo guide |
| `evidence/` | Redacted HTTP run evidence |

## Laboratory limits

This deployment uses loopback HTTP, synthetic credentials, one backend process, and a single-host SQLite volume. Access tokens live for 60 minutes and are stored in the browser tab’s session storage. Signing out clears that storage. The API has no token revocation, account management, billing, backups or login rate limiting. SQLite serializes writes within each tenant file. The Pro plan remains subject to available host storage.
