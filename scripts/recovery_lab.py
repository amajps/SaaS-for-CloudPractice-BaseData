"""Run the BaseData Docker backup/recovery lab or perform one volume operation."""
import argparse
import getpass
import io
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from sqlite_snapshot import validate

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = Path(__file__).with_name("sqlite_snapshot.py").read_text(encoding="utf-8")
IMAGE = "basedata-recovery:local"
RTO_SECONDS = 120
RPO_SECONDS = 300


def now():
    return datetime.now(UTC)


def docker(*args, env=None, data=None, capture=False, timeout=180):
    result = subprocess.run(
        ["docker", *args], cwd=ROOT, env=env, input=data, timeout=timeout,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if result.returncode:
        detail = result.stderr.decode(errors="replace").strip() if capture else "see Docker output"
        raise RuntimeError(f"Docker command failed ({result.returncode}): {detail}")
    return result.stdout


def snapshot_command(operation, volume, archive_path):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]+", volume):
        raise ValueError("Invalid Docker volume name")
    docker("volume", "inspect", volume, capture=True)
    if docker("ps", "--filter", f"volume={volume}", "--quiet", capture=True).strip():
        raise RuntimeError(f"Stop all containers using volume {volume} first")

    mount = f"type=volume,source={volume},target=/data"
    command = ("run", "--rm", "-i", "--network", "none", "--mount")
    if operation == "backup":
        if archive_path.exists():
            raise FileExistsError(archive_path)
        data = docker(*command, mount + ",readonly", IMAGE, "python", "-c", SNAPSHOT, "backup",
                      capture=True)
        with ZipFile(io.BytesIO(data)) as archive:
            manifest, _ = validate(archive)
        with archive_path.open("xb") as target:
            target.write(data)
    else:
        data = archive_path.read_bytes()
        with ZipFile(io.BytesIO(data)) as archive:
            manifest, _ = validate(archive)
        docker(*command, mount, IMAGE, "python", "-c", SNAPSHOT, "restore", data=data, capture=True)
    return manifest


class Lab:
    def __init__(self, port, output):
        self.port = port
        self.output = output
        self.project = "basedata-recovery-" + uuid4().hex[:10]
        self.base_url = f"http://127.0.0.1:{port}"
        self.token = None
        self.password = None
        self.opener = build_opener(ProxyHandler({}))
        self.phase = "preflight"
        self.active_store = None
        self.report = {
            "status": "in_progress", "deployment": "docker-compose",
            "started_utc": now().isoformat(), "base_url": self.base_url,
            "project": self.project, "volumes": {},
            "objectives_seconds": {"rto": RTO_SECONDS, "rpo": RPO_SECONDS},
            "events": [],
        }

    def save(self):
        path = self.output / "api-evidence.json"
        path.write_text(json.dumps(self.report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def compose(self, store, *args, timeout=180):
        volume = self.project + "-" + store
        self.report["volumes"][store] = volume
        env = {**os.environ, "BASEDATA_PORT": str(self.port),
               "BASEDATA_RECOVERY_VOLUME": volume, "BASEDATA_JWT_SECRET": ""}
        docker("compose", "-p", self.project, "-f", "docker-compose.yml",
               "-f", "docker-compose.recovery.yml", *args, env=env, timeout=timeout)

    def start(self, store, *, build=False):
        self.active_store = store
        self.compose(store, "up", "-d", "--wait", "--wait-timeout", "90",
                     "--build" if build else "--no-build", timeout=600 if build else 110)
        deadline = perf_counter() + 15
        while True:
            try:
                with self.opener.open(self.base_url + "/api/health", timeout=2):
                    break
            except (URLError, TimeoutError):
                if perf_counter() >= deadline:
                    raise RuntimeError("The application's HTTP health endpoint did not become ready") from None
                sleep(0.25)
        self.call("GET", "/api/health", 200, note="Application is ready")
        self.token = self.call("POST", "/api/auth/login", 200, {
            "username": "cloudtech_devops", "password": self.password,
        }, note="Authenticate to the CloudTech Pro tenant")["access_token"]

    def call(self, method, path, expected, body=None, *, note):
        headers = {"Accept": "application/json"}
        login = path == "/api/auth/login"
        if self.token and not login:
            headers["Authorization"] = "Bearer " + self.token
        if body is not None:
            headers["Content-Type"] = "application/json"
        data = None if body is None else json.dumps(body).encode()
        request = Request(self.base_url + path, data=data, method=method, headers=headers)
        try:
            response = self.opener.open(request, timeout=15)
        except HTTPError as exc:
            response = exc
        with response:
            status = response.code
            raw = response.read()
        try:
            result = json.loads(raw)
        except ValueError:
            result = {"non_json_response": True}
        logged = ({**result, "access_token": "<redacted>"}
                  if login and isinstance(result, dict) and "access_token" in result else result)
        request_body = {**body, "password": "<redacted>"} if login else body
        self.report["events"].append({
            "phase": self.phase, "time_utc": now().isoformat(), "method": method,
            "url": self.base_url + path, "request_body": request_body,
            "expected_status": expected, "actual_status": status,
            "expected_result": note, "response_body": logged,
        })
        self.save()
        require(status == expected, f"{method} {path}: expected HTTP {expected}, got {status}")
        return result

    def check(self, note, actual, expected):
        self.report["events"].append({"phase": self.phase, "check": note,
                                      "expected": expected, "actual": actual})
        self.save()
        require(actual == expected, note)

    def create(self, number, phase):
        return self.call("POST", "/api/articles", 201, {
            "title": f"PW7–8 record {number} ({phase})",
            "body": f"Synthetic recovery lab content for record {number}. Phase: {phase}.",
        }, note="Store a distinct CloudTech article")

    def read(self, record, status=200):
        return self.call("GET", "/api/articles/" + record["id"], status,
                         note=f"Article {record['title']} {'is readable' if status == 200 else 'is absent'}")

    def list_matches(self, records):
        listed = self.call("GET", "/api/articles", 200,
                           note=f"List exactly the expected {len(records)} CloudTech records")
        self.check("List matches expected IDs", sorted(item["id"] for item in listed),
                   sorted(item["id"] for item in records))

    def experiment(self):
        require(docker("info", "--format", "{{.OSType}}", capture=True).strip() == b"linux",
                "A running Linux Docker Engine is required")
        self.password = os.getenv("BASEDATA_LAB_PASSWORD") or getpass.getpass(
            "Password for the seeded cloudtech_devops account: "
        )
        require(bool(self.password), "A lab account password is required")
        self.phase = "before_backup"
        self.start("original", build=True)
        self.list_matches([])
        before = [self.create(number, "before backup") for number in range(1, 6)]
        self.list_matches(before)
        original = [self.read(record) for record in before]
        self.report["before_backup"] = original

        self.compose("original", "down")
        try:
            manifest = snapshot_command("backup", self.report["volumes"]["original"],
                                        self.output / "basedata-snapshot.zip")
        finally:
            self.start("original")
        self.report["snapshot_utc"] = manifest["snapshot_utc"]
        self.report["snapshot_checksums"] = manifest["sha256"]

        self.phase = "after_backup"
        after = [self.create(number, "after backup") for number in (6, 7)]
        self.report["after_backup"] = after
        self.list_matches(before + after)

        self.phase = "simulated_failure"
        start_tick = perf_counter()
        failure = now()
        self.report["failure_started_utc"] = failure.isoformat()
        self.save()
        self.compose("original", "down")
        self.token = None
        self.start("empty")
        self.list_matches([])
        for record in before + after:
            self.read(record, status=404)
        self.compose("empty", "down")

        self.phase = "recovered"
        destination = self.project + "-restored"
        self.report["volumes"]["restored"] = destination
        docker("volume", "create", "--label", f"com.docker.compose.project={self.project}",
               "--label", "com.docker.compose.volume=database", destination, capture=True)
        snapshot_command("restore", destination, self.output / "basedata-snapshot.zip")
        self.token = None
        self.start("restored")
        self.list_matches(before)
        for saved in original:
            self.check("Recovered article exactly matches pre-backup API response", self.read(saved), saved)
        for record in after:
            self.read(record, status=404)
        probe = self.create(8, "after recovery")
        self.check("Restored service reads its newly created article", self.read(probe), probe)
        finish_tick = perf_counter()
        verified = now()
        self.report["verification_completed_utc"] = verified.isoformat()
        self.report["post_recovery_new_record"] = probe

        recovery_time = finish_tick - start_tick
        loss_window = (failure - datetime.fromisoformat(manifest["snapshot_utc"])).total_seconds()
        require(loss_window >= 0, "Docker and host clocks disagree about the snapshot time")
        self.report.update({
            "status": "passed", "recovery_time_seconds": round(recovery_time, 3),
            "potential_loss_window_seconds": round(loss_window, 3),
            "lost_records": len(after), "rto_met": recovery_time <= RTO_SECONDS,
            "rpo_met": loss_window <= RPO_SECONDS,
        })

    def run(self):
        self.output.mkdir(parents=True, exist_ok=False)
        self.save()
        try:
            self.experiment()
        except (BadZipFile, OSError, RuntimeError, subprocess.SubprocessError, ValueError) as exc:
            self.report.update({"status": "failed", "failed_phase": self.phase, "error": str(exc)})
        finally:
            if self.active_store:
                try:
                    self.compose(self.active_store, "down")
                except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                    self.report["cleanup_error"] = str(exc)
            self.save()
            self.write_summary()
        if self.report["status"] != "passed":
            raise RuntimeError(self.report["error"])

    def write_summary(self):
        report = self.report
        lines = ["# BaseData recovery experiment", "", f"Docker Compose project: `{self.project}`.", ""]
        if report["status"] == "passed":
            lines += [
                "The HTTP checks passed against the Docker Compose deployment.",
                "",
                "| Check | Observed result |",
                "| --- | --- |",
                "| Before failure | Seven articles listed. |",
                "| Clean working store | Zero articles. All seven saved UUIDs returned 404. |",
                "| Restored store | Five original UUIDs and full article responses matched. The two later UUIDs returned 404. |",
                "| Write and read after recovery | New article returned 201, then 200 with matching contents. |",
                "",
                f"- Snapshot (UTC): `{report['snapshot_utc']}`",
                f"- Failure started (UTC): `{report['failure_started_utc']}`",
                f"- Read and write verified (UTC): `{report['verification_completed_utc']}`",
                f"- Recovery time: **{report['recovery_time_seconds']:.3f} s**. RTO {RTO_SECONDS} s "
                f"**{'met' if report['rto_met'] else 'missed'}**.",
                f"- Potential data loss window: **{report['potential_loss_window_seconds']:.3f} s**. "
                f"RPO {RPO_SECONDS} s **{'met' if report['rpo_met'] else 'missed'}**.",
                f"- Records actually lost: **{report['lost_records']}**.",
                "",
                "| Created | Title | UUID |",
                "| --- | --- | --- |",
            ]
            for name, records in (("Before snapshot", report["before_backup"]),
                                  ("After snapshot", report["after_backup"]),
                                  ("After recovery", [report["post_recovery_new_record"]])):
                lines.extend(f"| {name} | {record['title']} | `{record['id']}` |" for record in records)
        else:
            lines += [f"The experiment ended at phase `{report['failed_phase']}`.",
                      "", "See the evidence for the completed steps and the error. No successful recovery metrics were recorded."]
        lines += ["", "[HTTP evidence](api-evidence.json).", ""]
        (self.output / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    lab = modes.add_parser("experiment")
    lab.add_argument("--port", type=int, default=18087)
    lab.add_argument("--output", type=Path, required=True, help="New directory for backup and evidence")
    for mode in ("backup", "restore"):
        command = modes.add_parser(mode)
        command.add_argument("volume")
        command.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "experiment":
            if not 1024 <= args.port <= 65535:
                parser.error("--port must be between 1024 and 65535")
            Lab(args.port, args.output.resolve()).run()
        else:
            result = snapshot_command(args.mode, args.volume, args.archive.resolve())
            print(json.dumps(result, indent=2))
    except (BadZipFile, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Recovery lab: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
