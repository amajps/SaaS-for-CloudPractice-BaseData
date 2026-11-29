from uuid import UUID


def test_normal_use(lab, empty):
    cyber, cloud = empty
    a = lab.create(cyber, "CyberSec lab runbook", "Rotate the sample firewall policy.")
    b = lab.create(cloud, "CloudTech lab runbook", "Check the sample container registry.")
    assert UUID(a["id"]).version == UUID(b["id"]).version == 4
    assert a["id"] != b["id"]
    for token, own, other, word in (
        (cyber, a, b, "firewall"),
        (cloud, b, a, "registry"),
    ):
        lab.list_ids(token, [own["id"]])
        _, read = lab.request("GET", f"/api/articles/{own['id']}", 200, token=token)
        lab.verify("Read returns the article created in the same organisation", read, own)
        lab.list_ids(token, [own["id"]], search="LAB RUNBOOK")
        lab.list_ids(token, [own["id"]], search=word)
        lab.list_ids(token, [], search=other["title"])


def test_tenant_isolation(lab, empty):
    cyber, cloud = empty
    created = lab.create(cloud, "CloudTech backup guide", "Protected synthetic instructions.")
    path = f"/api/articles/{created['id']}"
    _, before = lab.request("GET", path, 200, token=cloud)
    for method in ("GET", "DELETE"):
        _, error = lab.request(method, path, 404, token=cyber)
        lab.verify("Cross-tenant response exposes only the generic error",
                   error, {"error": "NOT_FOUND", "message": "Article not found."})
    fresh_cloud = lab.login("cloudtech")
    _, after = lab.request("GET", path, 200, token=fresh_cloud)
    lab.verify("Original CloudTech article survives unchanged", after, before)
