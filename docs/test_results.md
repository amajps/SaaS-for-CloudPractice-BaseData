# BaseData test results

On 26 November 2026, all nine acceptance scenarios passed against Nginx 1.28.2 and FastAPI running as native processes on Windows with Python 3.12.2. Pytest reported **9 passed in 12.05 seconds**. The runner sent 172 real HTTP requests through Nginx at `http://127.0.0.1:18082` using an isolated SQLite directory. The JSON evidence records the method, URL, request body, response status and body, expected results, actual results and pytest outcomes. Passwords and JWTs are redacted.

| Test name | Starting conditions | Actions | Expected result | Actual result | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| Normal use | Both tenants empty | Sign in, create, list, read and search as both DevOps users | Both creations return 201. Results are tenant-scoped. | Each user read and found only their own article by title and body. The UUIDs differed. | PASS | [JSON](../evidence/native-nginx.json), `test_normal_use` |
| Tenant isolation | Both tenants empty | Create as CloudTech. Read and delete the same UUID as CyberSec. Read again as CloudTech. | CloudTech receives 200. CyberSec receives generic 404 responses. Article remains intact. | Both cross-tenant requests returned generic 404. The original record matched on reread. | PASS | [JSON](../evidence/native-nginx.json), `test_tenant_isolation` |
| Department isolation and administrator scope | Both tenants empty | Create Security, DevOps and external articles. Exercise employee and administrator permissions. | Employee receives 403 for forbidden department. List and search exclude it. Admin can access both departments and receives 404 for another tenant. | Employee read, delete and misplaced creation returned 403. The admin read both departments and received 404 for external read, delete and reassignment. | PASS | [JSON](../evidence/native-nginx.json), `test_department_isolation` |
| Free and Pro plan limits | Both tenants empty | Create six per tenant. Delete a Free article and create a replacement. | Free reaches five, returns exact 409 on the sixth and permits a replacement after deletion. Pro reaches at least six. | Free returned 409 with the required body and stayed at five. Deletion reduced usage to four. The replacement returned 201 and Pro reached six. | PASS | [JSON](../evidence/native-nginx.json), `test_plan_limits` |
| Authentication | Seeded CyberSec user | Send missing, invalid and modified JWTs. Attempt wrong login. Read profile with valid JWT. | Invalid authentication returns 401. Valid JWT resolves the seeded account. | Requests returned the expected 401 or 200, and the valid profile matched the account. | PASS | [JSON](../evidence/native-nginx.json), `test_authentication` |
| Client cannot override identity | Both tenants empty | Supply tenant ID, author ID, role, plan and filename in create inputs. Probe usage with a tenant query parameter. | Create rejects extra fields and uses trusted identity. Usage stays scoped to the caller. | Each extra field returned 422. The valid article and usage belonged to CyberSec. | PASS | [JSON](../evidence/native-nginx.json), `test_client_cannot_override_account` |
| Shared quota and concurrency | Both tenants empty, then four CyberSec records across both departments | Launch two simultaneous creates as different department users. | Exactly one returns 201. The other returns 409. Both users see count five. | Observed 201 and 409, with both department users reporting five. | PASS | [JSON](../evidence/native-nginx.json), `test_shared_quota_and_concurrency` |
| Administrator reassignment | Both tenants empty | Create a DevOps article as admin. Try employee reassignment, then move as admin. | Employee receives 403. Admin changes only department. The Security user gains access. | Employee returned 403. Admin returned 200. The moved article became inaccessible to DevOps and readable by Security. | PASS | [JSON](../evidence/native-nginx.json), `test_department_reassignment` |
| Nginx routes and Swagger | Nginx and FastAPI ready | Request frontend, health, docs, schema, local Swagger assets and a database path. | Public routes respond 200. Database path returns 404. | Frontend, health, docs, OpenAPI 3.1 and local assets returned 200. Database pathname returned 404. | PASS | [JSON](../evidence/native-nginx.json), `test_health_and_swagger` |

Browser checks also confirmed employee sign-in, article creation and reading, literal rendering of angle-bracket markup, search, organisation switching, unlimited Pro usage, the administrator department selector, the Free quota error and a successful Swagger health request. A browser-created article was read after a native process restart using the same SQLite directory.

## Docker acceptance run pending

The host has no Docker CLI or usable Docker runtime. The nine scenarios were therefore verified against native Nginx and FastAPI. The image build, Compose network and health gating, Docker volume persistence and mandatory HTTP suite against the running Compose stack are **pending**.

Run the following on a Docker-enabled computer with Python 3.12 and empty BaseData lab databases.

```bash
docker compose up --build -d
docker compose ps
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
python scripts/run_acceptance_tests.py
```

Retain the resulting `evidence/acceptance.json` and update this report with the actual Compose results before submitting. To check volume persistence, create an article after the suite, run `docker compose restart`, sign in again and reopen it.
