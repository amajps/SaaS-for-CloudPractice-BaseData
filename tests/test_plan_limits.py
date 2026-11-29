from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

LIMIT_ERROR = {
    "error": "PLAN_LIMIT_REACHED",
    "message": "Your subscription plan allows a maximum of 5 stored articles.",
    "limit": 5,
    "current": 5,
}


def test_plan_limits(lab, empty):
    cyber, cloud = empty
    articles = [lab.create(cyber, f"Free article {n}") for n in range(1, 6)]
    _, error = lab.request("POST", "/api/articles", 409, token=cyber,
                           body={"title": "Free article six", "body": "Synthetic article."})
    lab.verify("Exact Free quota response", error, LIMIT_ERROR)
    lab.usage(cyber, 5, "Free", 5)
    for n in range(1, 7):
        lab.create(cloud, f"Pro article {n}")
    lab.usage(cloud, 6, "Pro", None)
    lab.request("DELETE", f"/api/articles/{articles[0]['id']}", 204, token=cyber)
    lab.usage(cyber, 4, "Free", 5)
    lab.create(cyber, "Free replacement article")
    lab.usage(cyber, 5, "Free", 5)


def test_shared_quota_and_concurrency(lab, empty):
    devops, _ = empty
    security = lab.login("cybersec", "security")
    for n in range(3):
        lab.create(devops, f"DevOps quota fixture {n}")
    lab.create(security, "Security quota fixture")
    lab.usage(devops, 4, "Free", 5)
    lab.usage(security, 4, "Free", 5)
    gate = Barrier(2)

    def submit(token, title):
        gate.wait(timeout=5)
        return lab.request("POST", "/api/articles", (201, 409), token=token,
                           body={"title": title, "body": "Concurrent lab request."},
                           note="Both requests start concurrently and exactly one succeeds")

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(submit, devops, "DevOps race"), pool.submit(submit, security, "Security race")]
        results = [job.result() for job in jobs]
    lab.verify("Exactly one of two simultaneous writes is accepted",
               sorted(status for status, _ in results), [201, 409])
    lab.verify("Concurrent rejection returns the shared quota", dict(results)[409], LIMIT_ERROR)
    lab.usage(devops, 5, "Free", 5)
    lab.usage(security, 5, "Free", 5)
