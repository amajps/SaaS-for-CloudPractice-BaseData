import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

import httpx
import pytest

BASE_URL = os.environ.get("BASEDATA_TEST_URL", "http://127.0.0.1:8080")
STARTED = datetime.now(UTC).isoformat()
ROOT = Path(__file__).resolve().parents[1]
PASSWORDS = {"cybersec": "CyberSec123!", "cloudtech": "CloudTech123!"}
EVENTS = []
RESULTS = {}
SECRET_FIELDS = {"password", "access_token", "authorization"}
JWT_PATTERN = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")


def redact(value):
    if isinstance(value, dict):
        return {key: "<redacted>" if key.lower() in SECRET_FIELDS else redact(item)
                for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        for password in PASSWORDS.values():
            value = value.replace(password, "<redacted>")
        return JWT_PATTERN.sub("<redacted>", value)
    return value


class Lab:
    def __init__(self, client, scenario):
        self.client = client
        self.scenario = scenario
        self.created = {}
        self.lock = Lock()

    def request(self, method, path, expected, *, token=None, body=None, note="", params=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        request = self.client.build_request(method, path, headers=headers, json=body, params=params)
        event = {
            "scenario": self.scenario, "method": method, "url": str(request.url),
            "request_headers": redact(headers), "request_body": redact(body),
            "expected_status": expected, "expected_result": note or f"HTTP {expected}",
        }
        try:
            response = self.client.send(request)
        except httpx.HTTPError as exc:
            with self.lock:
                EVENTS.append({**event, "actual_result": redact(str(exc))})
            pytest.fail("Unable to reach the lab deployment. Check its URL and startup.", pytrace=False)
        try:
            payload = response.json()
        except ValueError:
            payload = response.text or None
        codes = expected if isinstance(expected, tuple) else (expected,)
        with self.lock:
            if method == "POST" and path == "/api/articles" and response.status_code == 201:
                self.created[payload["id"]] = payload["tenant_id"]
            EVENTS.append({
                **event, "response_status": response.status_code, "response_body": redact(payload),
                "actual_result": f"HTTP {response.status_code}",
                "status_matches": response.status_code in codes,
            })
        assert response.status_code in codes, f"{method} {path}: HTTP {response.status_code}, expected {codes}"
        return response.status_code, payload

    def login(self, tenant, role="devops"):
        _, data = self.request("POST", "/api/auth/login", 200,
                               body={"username": f"{tenant}_{role}", "password": PASSWORDS[tenant]},
                               note="Return a bearer JWT for the synthetic account")
        assert data["token_type"] == "bearer"
        assert len(data["access_token"].split(".")) == 3
        return data["access_token"]

    def create(self, token, title, body="Synthetic lab article body.", **fields):
        return self.request("POST", "/api/articles", 201, token=token,
                            body={"title": title, "body": body, **fields})[1]

    def usage(self, token, count, plan, limit):
        _, data = self.request("GET", "/api/usage", 200, token=token,
                               note=f"{plan} reports {count} articles with limit {limit}")
        assert (data["current"], data["plan"], data["article_limit"]) == (count, plan, limit)
        return data

    def list_ids(self, token, expected, search=None):
        _, rows = self.request("GET", "/api/articles", 200, token=token,
                               params=None if search is None else {"search": search},
                               note=f"Return exactly the accessible article IDs {sorted(expected)}")
        assert {row["id"] for row in rows} == set(expected)
        assert len(rows) == len(expected)

    def verify(self, note, actual, expected):
        EVENTS.append({"scenario": self.scenario, "check": note,
                       "expected_result": redact(expected), "actual_result": redact(actual),
                       "matches": actual == expected})
        assert actual == expected, note

    def clean(self):
        admins = {}
        for id_, tenant in self.created.items():
            if tenant not in admins:
                admins[tenant] = self.login(tenant, "admin")
            self.request("DELETE", f"/api/articles/{id_}", (204, 404), token=admins[tenant],
                         note="Remove only the article created by this test, or confirm it is already absent")


@pytest.fixture
def lab(request):
    with httpx.Client(base_url=BASE_URL, timeout=20, trust_env=False) as client:
        subject = Lab(client, request.node.name)
        try:
            yield subject
        finally:
            subject.clean()


@pytest.fixture
def empty(lab):
    """Check starting conditions without modifying articles that predate the run."""
    cyber = lab.login("cybersec")
    cloud = lab.login("cloudtech")
    lab.usage(cyber, 0, "Free", 5)
    lab.usage(cloud, 0, "Pro", None)
    yield cyber, cloud
    lab.clean()
    lab.created.clear()
    lab.usage(cyber, 0, "Free", 5)
    lab.usage(cloud, 0, "Pro", None)


def pytest_runtest_logreport(report):
    result = {"phase": report.when, "outcome": report.outcome}
    if report.failed:
        result["detail"] = redact(report.longreprtext)
    RESULTS.setdefault(report.nodeid, []).append(result)


def pytest_sessionfinish(session, exitstatus):
    target = Path(os.environ.get("BASEDATA_TEST_EVIDENCE", ROOT / "evidence" / "acceptance.json"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({
        "started_at_utc": STARTED, "base_url": BASE_URL,
        "deployment": os.environ.get("BASEDATA_TEST_DEPLOYMENT", "unspecified"),
        "pytest_exit_status": int(exitstatus), "results": RESULTS, "events": EVENTS,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
