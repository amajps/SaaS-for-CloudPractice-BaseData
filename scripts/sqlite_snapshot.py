"""Backup and restore the three BaseData SQLite files with all writers stopped."""
import hashlib
import io
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

DB_NAMES = ("master.db", "cybersec.db", "cloudtech.db")
MANIFEST = "manifest.json"


def read_database(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def check_database(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def backup(data_dir, output):
    # All writers are stopped by the caller, so this is a common snapshot
    # point for the three database files even though they are copied in turn.
    timestamp = datetime.now(UTC).isoformat()
    digests = {}
    with tempfile.TemporaryDirectory() as tmp, ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name in DB_NAMES:
            local = Path(tmp) / name
            with closing(read_database(data_dir / name)) as source, closing(sqlite3.connect(local)) as copy:
                source.backup(copy)
                check_database(copy)
            data = local.read_bytes()
            digests[name] = checksum(data)
            archive.writestr(name, data)
        archive.writestr(MANIFEST, json.dumps({
            "format": 1, "snapshot_utc": timestamp, "sha256": digests,
        }, indent=2) + "\n")


def validate(archive):
    expected = {*DB_NAMES, MANIFEST}
    if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
        raise ValueError("Snapshot must contain exactly the expected database files and manifest")
    manifest = json.loads(archive.read(MANIFEST))
    timestamp = datetime.fromisoformat(manifest["snapshot_utc"])
    if manifest["format"] != 1 or timestamp.utcoffset() != UTC.utcoffset(timestamp):
        raise ValueError("Invalid snapshot format or timestamp")
    data = {name: archive.read(name) for name in DB_NAMES}
    if manifest["sha256"] != {name: checksum(blob) for name, blob in data.items()}:
        raise ValueError("Snapshot database checksums do not match")
    return manifest, data


def restore(data_dir, source):
    if any(data_dir.iterdir()):
        raise ValueError("Restore requires a completely empty data directory")
    with ZipFile(source) as archive:
        _, data = validate(archive)
    with tempfile.TemporaryDirectory(dir=data_dir) as tmp:
        staged = Path(tmp)
        for name, content in data.items():
            path = staged / name
            path.write_bytes(content)
            with closing(read_database(path)) as db:
                check_database(db)
        installed = []
        try:
            for name in DB_NAMES:
                destination = data_dir / name
                (staged / name).rename(destination)
                installed.append(destination)
        except OSError:
            for destination in installed:
                destination.unlink()
            raise


if __name__ == "__main__":
    data_dir = Path(os.environ.get("BASEDATA_DATA_DIR", "/data"))
    if sys.argv[1:] == ["backup"]:
        backup(data_dir, sys.stdout.buffer)
    elif sys.argv[1:] == ["restore"]:
        restore(data_dir, io.BytesIO(sys.stdin.buffer.read()))
    else:
        raise SystemExit("Usage: sqlite_snapshot.py {backup|restore}")
