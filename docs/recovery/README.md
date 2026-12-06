# Practical Works 7–8 · BaseData backup and recovery

This lab creates synthetic articles through the API, makes a SQLite snapshot, simulates loss of the working store and recovers from the snapshot. It uses CloudTech Pro, which can store all seven test articles.

## Reproduce the experiment

From the repository root, with Python 3.12 and a running Linux Docker Engine with Docker Compose, run:

```bash
docker info --format '{{.OSType}}'
python scripts/recovery_lab.py experiment --output recovery-runs/run-01
```

The first command must print `linux`. When prompted, use the seeded password for `cloudtech_devops` from the [main README](../../README.md#laboratory-accounts). For unattended runs, supply the synthetic password through the `BASEDATA_LAB_PASSWORD` environment variable. Use a new output directory for each run. Port 18087 is the default. Pass `--port 18088` if it is in use.

The script builds the backend image from source, starts an isolated Compose project and uses the API through Nginx. It assigns unique names to the three Docker volumes:

1. **Original.** Create five distinct articles. Read each article through the API to capture its complete content. Stop the application and write a consistent snapshot. Start the application again, create two more articles, and check that all seven IDs are listed.
2. **Empty.** Record the failure start, stop the original deployment and switch to a new empty volume. Check that the article list is empty and that requests for all seven previous UUIDs return HTTP 404.
3. **Restored.** Restore into a third, unused volume before starting the application. Check the five original UUIDs and compare the complete article responses. Check that both later UUIDs return 404, then create and read a new article.

The experiment stops its containers when it ends. It keeps its named lab volumes so you can inspect them. The original working volume is preserved during the simulated failure. The empty deployment cannot see that volume.

## Backup and restore commands

BaseData keeps all persistent application data under `/data`. The snapshot includes `master.db` for organisations, plans and synthetic account configuration, plus both tenant article databases, `cloudtech.db` and `cybersec.db`. There is no separate store for article attachments. The archive is saved to a host directory outside the database volume.

The experiment builds the maintenance image `basedata-recovery:local`. With that image available, stop the deployment that uses the source volume. Replace the sample volume names with the appropriate isolated lab volume names from your run:

```bash
python scripts/recovery_lab.py backup basedata-recovery-example-original recovery-runs/manual-snapshot.zip
docker volume create basedata-recovery-example-new
python scripts/recovery_lab.py restore basedata-recovery-example-new recovery-runs/manual-snapshot.zip
```

Create the archive's parent directory first. Backup mounts the stopped source read-only and uses SQLite's backup API. The ZIP contains the snapshot timestamp in UTC and a SHA-256 checksum for each database. Restore verifies the manifest, checksums and SQLite integrity before installing the files. Both commands refuse a volume in active use. Restore also refuses any destination that already contains files.

## Evidence and objectives

| Output in the run directory | Contents |
| --- | --- |
| `api-evidence.json` | HTTP methods, URLs, request and response data, status checks, record IDs, actual timing and objective comparisons. The login password and JWT are redacted. |
| `summary.md` | Short report with checks, record IDs and timing. |
| `basedata-snapshot.zip` | Restorable backup stored separately from Docker. Keep it local because the master database contains credential hashes. |

The targets for this lab are **RTO ≤ 120 seconds** and **RPO ≤ 300 seconds**. Recovery time uses a monotonic timer from the start of the failure simulation until the API verifies both reading restored data and writing and rereading a new record. The potential loss window runs from the UTC timestamp of the restored snapshot to the start of the failure.

Exactly five original articles should be recovered because only those five were committed before the snapshot. The two later writes are absent even though the non-destructive failure simulation keeps the original test volume intact. With regular backups, shortening the interval reduces the maximum time between a failure and the last usable snapshot, provided the backup jobs succeed. It does not fix a limit on the number of records lost, which also depends on write volume.

For submission, include `summary.md` and `api-evidence.json` from a successful Docker run. The [current report](report.md) records the verified results available so far.
