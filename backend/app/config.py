import os
import secrets
from pathlib import Path

DATA_DIR = Path(os.environ.get("BASEDATA_DATA_DIR", "data"))
# Both the master record and the application must agree on the assigned file.
TENANT_FILES = {"cybersec": "cybersec.db", "cloudtech": "cloudtech.db"}
JWT_SECRET = os.environ.get("BASEDATA_JWT_SECRET") or secrets.token_urlsafe(48)
if len(JWT_SECRET.encode()) < 32:
    raise RuntimeError("BASEDATA_JWT_SECRET must contain at least 32 bytes")
TOKEN_MINUTES = 60
