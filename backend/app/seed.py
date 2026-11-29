from .config import DATA_DIR, TENANT_FILES
from .database import connection
from .passwords import hash_password

MASTER_SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
    name TEXT PRIMARY KEY,
    article_limit INTEGER CHECK (article_limit >= 0)
);
CREATE TABLE IF NOT EXISTS organisations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    db_filename TEXT NOT NULL UNIQUE,
    plan TEXT NOT NULL REFERENCES plans(name)
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    tenant_id TEXT NOT NULL REFERENCES organisations(id),
    role TEXT NOT NULL CHECK (role IN ('Employee', 'Admin')),
    department TEXT CHECK (department IN ('DevOps', 'Security')),
    CHECK ((role = 'Admin' AND department IS NULL) OR
           (role = 'Employee' AND department IS NOT NULL))
);
"""

ARTICLE_SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    department TEXT NOT NULL CHECK (department IN ('DevOps', 'Security')),
    author_id INTEGER NOT NULL,
    author TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS articles_tenant_department
    ON articles (tenant_id, department);
"""


def initialize():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connection("master.db") as db:
        db.executescript(MASTER_SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        db.executemany("INSERT OR IGNORE INTO plans VALUES (?, ?)", [("Free", 5), ("Pro", None)])
        for tenant, name, plan, password in (
            ("cybersec", "CyberSec Solutions", "Free", "CyberSec123!"),
            ("cloudtech", "CloudTech Solutions", "Pro", "CloudTech123!"),
        ):
            db.execute(
                "INSERT OR IGNORE INTO organisations VALUES (?, ?, ?, ?)",
                (tenant, name, TENANT_FILES[tenant], plan),
            )
            for suffix, role, dept in (
                ("devops", "Employee", "DevOps"),
                ("security", "Employee", "Security"),
                ("admin", "Admin", None),
            ):
                username = f"{tenant}_{suffix}"
                if db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
                    continue
                db.execute(
                    """INSERT INTO users (username, password_hash, tenant_id, role, department)
                       VALUES (?, ?, ?, ?, ?)""",
                    (username, hash_password(password), tenant, role, dept),
                )
    for filename in TENANT_FILES.values():
        with connection(filename) as db:
            db.executescript(ARTICLE_SCHEMA)
