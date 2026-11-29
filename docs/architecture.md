# BaseData architecture

Nginx serves the HTML, stylesheet and JavaScript, and forwards API, OpenAPI and Swagger asset requests to one FastAPI service. Nginx publishes port 8080 on loopback. FastAPI uses an internal Compose port, and only the FastAPI service mounts the SQLite volume.

## Request lifecycle

1. The sign-in endpoint reads the account in `master.db`, verifies its salted scrypt hash and issues a signed JWT with the user ID as the subject and a 60-minute expiry.
2. Each protected request verifies the JWT before loading the current account, organisation and plan from `master.db`.
3. The server resolves the tenant database by comparing the master mapping with the two allowlisted filenames. No request payload or JWT claim selects the file.
4. The article lookup includes the trusted tenant ID. An absent UUID returns 404. An article in that tenant whose department is forbidden for the caller returns 403. For list and search, the department check is part of the SQL query.
5. Usage counts all articles in the tenant across departments. Creation holds a SQLite write transaction from the count through insertion. Deletion and reassignment also check access and change state within a write transaction.

## Database model

| Database | Tables | Purpose |
| --- | --- | --- |
| `master.db` | `plans`, `organisations`, `users` | Subscription limits, tenant filename mapping, usernames, salted password hashes and account memberships |
| `cybersec.db` | `articles` | CyberSec article records |
| `cloudtech.db` | `articles` | CloudTech article records |

An article stores a UUID, tenant ID, title, body, department, author ID, author username at creation and UTC creation timestamp. Author IDs are assigned by the master database. SQLite foreign keys are enforced within `master.db`. The application assigns author and tenant associations across the database boundary.

| Operation | Employee | Organisation administrator |
| --- | --- | --- |
| List, search, read, create and delete | Own department and organisation | Both departments in own organisation |
| Reassign article department | Forbidden | Either department in own organisation |
| Read plan and total article count | Own organisation | Own organisation |
