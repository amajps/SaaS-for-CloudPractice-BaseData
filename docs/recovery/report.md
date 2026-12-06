# Practical Works 7–8 · BaseData results

Supporting native test run: `basedata-recovery-262dd74945`.

The API-level recovery checks passed on 6 December 2026 using native Uvicorn processes and three separate SQLite directories. The Docker Desktop engine was running, but the assistant shell was denied access to its Windows named pipe. The required Docker recovery run remains pending.

| Check | Observed result |
| --- | --- |
| Before failure | Seven articles listed. |
| Clean working store | Zero articles. All seven saved UUIDs returned 404. |
| Restored store | Five original UUIDs and full article responses matched. The two later UUIDs returned 404. |
| Write and read after recovery | New article returned 201, then 200 with matching contents. |

- Snapshot (UTC): `2026-12-06T10:08:44.248680+00:00`
- Failure started (UTC): `2026-12-06T10:08:46.185804+00:00`
- Read and write verified (UTC): `2026-12-06T10:08:51.340033+00:00`
- Recovery time: **5.155 s**. RTO 120 s **met**.
- Potential data loss window: **1.937 s**. RPO 300 s **met**.
- Records actually lost: **2**.

| Created | Title | UUID |
| --- | --- | --- |
| Before snapshot | PW7–8 record 1 (before backup) | `b8715ffe-0c0d-4d20-8a30-0b791c31ae30` |
| Before snapshot | PW7–8 record 2 (before backup) | `771171fe-991e-4d57-bd42-ccf766246cb3` |
| Before snapshot | PW7–8 record 3 (before backup) | `87621dd4-0c48-48a0-b3c5-e3b0c770f8a5` |
| Before snapshot | PW7–8 record 4 (before backup) | `bd437411-0c74-4efa-a84f-ed04b12afd0e` |
| Before snapshot | PW7–8 record 5 (before backup) | `c7080ed8-a243-44ae-8541-9204b580c8b3` |
| After snapshot | PW7–8 record 6 (after backup) | `2ef1d52c-f631-4be2-a3fc-a15d76f981a5` |
| After snapshot | PW7–8 record 7 (after backup) | `d352e72e-2419-4446-9edb-f3e9ab62864b` |
| After recovery | PW7–8 record 8 (after recovery) | `784fe936-0efc-4951-bfc2-6687a5bb92a1` |

Both objectives were met in the native run. The Docker RTO and RPO conclusions require measurements from the Compose run. The snapshot contained five articles because the other two were created after it. Shorter successful backup intervals reduce how far recovery can roll back.

[HTTP evidence](native-api-evidence.json).
