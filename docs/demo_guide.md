# BaseData laboratory demonstration

Allow 5–10 minutes. Use an empty disposable deployment and run the automated suite before creating the manual demo articles. The suite cleans up its own articles. The commands below use Bash with curl and Python 3.12.

## 1. Show the deployment and browser workflow

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://localhost:8080/api/health
```

Open [BaseData](http://localhost:8080). Sign in as `cybersec_devops` with `CyberSec123!`. Create **Firewall runbook**, then open it and show the author, timestamp and Free usage of 1 / 5. Sign out and sign in as `cloudtech_devops` with `CloudTech123!`. Create and open **Registry runbook**. Browse the list and show the Pro usage. These two articles count toward the steps below.

## 2. Demonstrate isolation

```bash
BASE=http://localhost:8080
login() {
  curl -fsS "$BASE/api/auth/login" -H 'Content-Type: application/json' \
    -d "{\"username\":\"$1\",\"password\":\"$2\"}" \
    | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])'
}
create() {
  curl -sS -H "Authorization: Bearer $1" -H 'Content-Type: application/json' \
    -d "{\"title\":\"$2\",\"body\":\"Synthetic demonstration instructions.\"}" "$BASE/api/articles"
}
id_from_json() { python -c 'import json,sys; print(json.load(sys.stdin)["id"])'; }
CYBER=$(login cybersec_devops 'CyberSec123!')
CLOUD=$(login cloudtech_devops 'CloudTech123!')
SEC=$(login cybersec_security 'CyberSec123!')
ADMIN=$(login cybersec_admin 'CyberSec123!')
CLOUD_ID=$(create "$CLOUD" "Container backup" | id_from_json)
SEC_ID=$(create "$SEC" "Incident checklist" | id_from_json)
curl -i "$BASE/api/articles/$CLOUD_ID" -H "Authorization: Bearer $CYBER"
curl -i -X DELETE "$BASE/api/articles/$CLOUD_ID" -H "Authorization: Bearer $CYBER"
curl -i "$BASE/api/articles/$SEC_ID" -H "Authorization: Bearer $CYBER"
curl -i "$BASE/api/articles/$SEC_ID" -H "Authorization: Bearer $ADMIN"
curl -i "$BASE/api/articles/$CLOUD_ID" -H "Authorization: Bearer $ADMIN"
```

Point out the 404 on cross-tenant reads and deletion, the 403 for CyberSec DevOps accessing Security content and the 200 for the CyberSec administrator accessing the same article. Swagger is also available at [localhost:8080/docs](http://localhost:8080/docs). To repeat a call there, run the login operation, copy its token into **Authorize**, and then run the article operation with the relevant UUID.

## 3. Demonstrate the Free and Pro plans

After the steps above each tenant has two articles. In CyberSec, those two articles belong to different departments.

```bash
for n in 3 4 5; do create "$CYBER" "Free article $n"; echo; done
curl -i "$BASE/api/articles" -H "Authorization: Bearer $CYBER" \
  -H 'Content-Type: application/json' \
  -d '{"title":"Free article six","body":"Synthetic demonstration."}'
curl -fsS "$BASE/api/usage" -H "Authorization: Bearer $CYBER"
for n in 3 4 5; do create "$CLOUD" "Pro article $n"; echo; done
curl -i "$BASE/api/articles" -H "Authorization: Bearer $CLOUD" \
  -H 'Content-Type: application/json' \
  -d '{"title":"Pro article six","body":"Synthetic demonstration."}'
curl -fsS "$BASE/api/usage" -H "Authorization: Bearer $CLOUD"
```

Show CyberSec’s 409 `PLAN_LIMIT_REACHED` response and its count of five. On the CyberSec dashboard, attempt another creation to display the server’s error in the form. Show the 201 for CloudTech’s sixth article and the Pro total of six. If time permits, delete a CyberSec article in the browser and create a replacement.

## 4. Show acceptance evidence

Open [test results](test_results.md) and the JSON produced by `python scripts/run_acceptance_tests.py` on the empty Compose deployment. Point out the concurrent test, where only one request can take the final Free slot. Useful screenshots show `docker compose ps`, each dashboard, the tenant and department denial status, the quota error and the pytest summary. Keep passwords and authorization tokens outside captured areas.
