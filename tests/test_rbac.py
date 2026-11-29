def test_department_isolation(lab, empty):
    devops, cloud = empty
    security = lab.login("cybersec", "security")
    restricted = lab.create(security, "Security incident procedure", "Synthetic incident steps.")
    own = lab.create(devops, "DevOps incident procedure")
    external = lab.create(cloud, "CloudTech incident procedure")
    path = f"/api/articles/{restricted['id']}"
    for method in ("GET", "DELETE"):
        _, error = lab.request(method, path, 403, token=devops)
        lab.verify("Department denial exposes no article data", error, {
            "error": "FORBIDDEN", "message": "This department is outside your access permissions.",
        })
    lab.list_ids(devops, [own["id"]])
    lab.list_ids(devops, [own["id"]], search="incident")
    lab.list_ids(devops, [], search="incident steps")
    lab.list_ids(security, [restricted["id"]])
    lab.request("POST", "/api/articles", 403, token=devops,
                body={"title": "Wrong department", "body": "Synthetic", "department": "Security"})
    admin = lab.login("cybersec", "admin")
    lab.list_ids(admin, [own["id"], restricted["id"]], search="incident")
    lab.request("GET", path, 200, token=admin)
    lab.request("GET", f"/api/articles/{own['id']}", 200, token=admin)
    external_path = f"/api/articles/{external['id']}"
    lab.request("GET", external_path, 404, token=admin)
    lab.request("DELETE", external_path, 404, token=admin)
    lab.request("PATCH", external_path + "/department", 404, token=admin, body={"department": "Security"})


def test_department_reassignment(lab, empty):
    devops, _ = empty
    security = lab.login("cybersec", "security")
    admin = lab.login("cybersec", "admin")
    article = lab.create(admin, "Deployment checklist", department="DevOps")
    path = f"/api/articles/{article['id']}"
    lab.request("PATCH", path + "/department", 403, token=devops, body={"department": "Security"})
    _, moved = lab.request("PATCH", path + "/department", 200, token=admin, body={"department": "Security"})
    lab.verify("Only the department changes", moved, {**article, "department": "Security"})
    lab.request("GET", path, 403, token=devops)
    lab.request("GET", path, 200, token=security)
