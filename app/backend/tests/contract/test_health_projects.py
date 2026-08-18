"""契约测试：health / degradation / projects（T014）。"""


async def test_health_ok(client):
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in {"ok", "degraded"}


async def test_health_degradation_shape(client):
    resp = await client.get("/api/v1/health/degradation")
    assert resp.status_code == 200
    body = resp.json()
    assert "gateway_available" in body


async def test_project_lifecycle(client):
    resp = await client.post("/api/v1/projects", json={"name": "某某市政项目"})
    assert resp.status_code == 201
    project = resp.json()
    assert project["status"] == "draft"

    resp = await client.get("/api/v1/projects")
    assert resp.status_code == 200
    assert any(p["id"] == project["id"] for p in resp.json())

    resp = await client.get(f"/api/v1/projects/{project['id']}")
    assert resp.status_code == 200

    resp = await client.patch(f"/api/v1/projects/{project['id']}", json={"action": "archive"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"


async def test_project_not_found(client):
    resp = await client.get("/api/v1/projects/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


async def test_illegal_transition(client):
    resp = await client.post("/api/v1/projects", json={"name": "p2"})
    pid = resp.json()["id"]
    await client.patch(f"/api/v1/projects/{pid}", json={"action": "archive"})
    resp = await client.patch(f"/api/v1/projects/{pid}", json={"action": "archive"})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "BUSINESS_RULE"
