def test_health_and_swagger(lab):
    _, health = lab.request("GET", "/api/health", 200, note="Application is ready")
    assert health == {"status": "ok"}
    _, home = lab.request("GET", "/", 200, note="Nginx serves the BaseData frontend")
    assert '<title>BaseData</title>' in home
    _, docs = lab.request("GET", "/docs", 200, note="Local Swagger UI shell is served through Nginx")
    assert "/swagger-assets/swagger-ui-bundle.js" in docs
    _, definition = lab.request("GET", "/openapi.json", 200)
    assert definition["openapi"].startswith("3.1.")
    assert "HTTPBearer" in definition["components"]["securitySchemes"]
    assert "/api/articles/{article_id}/department" in definition["paths"]
    # Verify local assets by requesting headers only so evidence stays small.
    lab.request("HEAD", "/swagger-assets/swagger-ui-bundle.js", 200)
    lab.request("HEAD", "/swagger-assets/swagger-ui.css", 200)
    lab.request("GET", "/master.db", 404)


def test_authentication(lab):
    for token in (None, "invalid-test-token"):
        lab.request("GET", "/api/articles", 401, token=token)
        lab.request("GET", "/api/usage", 401, token=token)
    lab.request("POST", "/api/auth/login", 401,
                body={"username": "cybersec_devops", "password": "deliberately-wrong"})
    token = lab.login("cybersec")
    header, claims, signature = token.split(".")
    changed = ("A" if signature[0] != "A" else "B") + signature[1:]
    lab.request("GET", "/api/auth/me", 401, token=".".join((header, claims, changed)),
                note="Reject a JWT whose signature does not match")
    _, me = lab.request("GET", "/api/auth/me", 200, token=token)
    lab.verify("Profile comes from the master account",
               [me["tenant_id"], me["department"], me["role"]], ["cybersec", "DevOps", "Employee"])


def test_client_cannot_override_account(lab, empty):
    cyber, _ = empty
    for override in (
        {"tenant_id": "cloudtech"}, {"author_id": 99999}, {"role": "Admin"},
        {"plan": "Pro"}, {"db_filename": "cloudtech.db"},
    ):
        lab.request("POST", "/api/articles", 422, token=cyber,
                    body={"title": "Override request", "body": "Synthetic", **override})
    created = lab.create(cyber, "Trusted author fields")
    _, me = lab.request("GET", "/api/auth/me", 200, token=cyber)
    lab.verify("Server sets trusted article fields",
               [created["tenant_id"], created["author_id"], created["author"]],
               ["cybersec", me["id"], me["username"]])
    _, usage = lab.request("GET", "/api/usage", 200, token=cyber, params={"tenant_id": "cloudtech"})
    assert usage["tenant_id"] == "cybersec" and usage["current"] == 1
