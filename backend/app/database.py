import sqlite3
from contextlib import contextmanager

from .config import DATA_DIR, TENANT_FILES


@contextmanager
def connection(filename):
    db = sqlite3.connect(DATA_DIR / filename, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def tenant_connection(user):
    filename = TENANT_FILES.get(user["tenant_id"])
    if filename is None or filename != user["db_filename"]:
        raise RuntimeError("Invalid tenant database configuration")
    return connection(filename)


USER_INFO = """
    SELECT u.id, u.username, u.role, u.department, u.tenant_id,
           o.name AS organisation, o.db_filename, p.name AS plan, p.article_limit
    FROM users AS u
    JOIN organisations AS o ON o.id = u.tenant_id
    JOIN plans AS p ON p.name = o.plan
"""


def find_user(field, value):
    query = {"id": " WHERE u.id = ?", "username": " WHERE u.username = ?"}[field]
    with connection("master.db") as db:
        return db.execute(USER_INFO + query, (value,)).fetchone()
