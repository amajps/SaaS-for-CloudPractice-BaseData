# Changes from Practical Work 5

The [original Practical Work 5 report](<CC_PZ5_Cheremnykh_N4254c (1).docx>) describes BaseData’s tenant and role boundaries, database layout, quota and acceptance scenarios. The copy in this directory matches the original file byte for byte.

| Design area | Practical Work 5 | Practical Work 6 implementation |
| --- | --- | --- |
| Tenants and routing | CyberSec Solutions and CloudTech Solutions share Nginx and FastAPI | One FastAPI service and one Nginx service in Docker Compose |
| Storage | One master DB with two tenant SQLite DBs | Same three files, initialized idempotently on a named volume. Every article row also stores its tenant ID. |
| Identity | Backend checks a token or session and loads trusted role and tenant data | HS256 access JWT with a 60-minute expiration. Independent salted scrypt hashes and a server-side account lookup on every protected request. |
| Departments | DevOps and Security employees have departmental access. Administrators manage their own tenant. | Employees have scoped CRUD operations. Administrators can also reassign article departments. |
| Missing access | Rejected with 403 or 404 | Known UUID in a forbidden department returns 403. UUID absent from the caller's tenant returns 404. |
| Article IDs | Article records include IDs | UUIDv4 IDs work across separate files. Author and tenant are supplied by the server. |
| Plans | CyberSec Free allows five articles, CloudTech Pro is unlimited, and quota denial returns 409 | Same rules. SQL NULL represents unlimited. `BEGIN IMMEDIATE` serializes the count and write, and the 409 response includes the current usage. |
| Acceptance | Normal use, access isolation and plan limit | Repeatable HTTPX and pytest scenarios split tenant and department isolation and add auth, client-field tampering, reassignment, Swagger routing and concurrent quota checks. |
