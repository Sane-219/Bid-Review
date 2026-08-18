"""契约测试：文档上传 / 页浏览 / 重试 / 重复 409（T018）。"""

PNG_HEADER = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


async def _create_project(client) -> str:
    resp = await client.post("/api/v1/projects", json={"name": "上传测试"})
    return resp.json()["id"]


async def test_upload_and_enqueue(client):
    pid = await _create_project(client)
    resp = await client.post(
        f"/api/v1/projects/{pid}/documents",
        params={"kind": "tender"},
        files={"file": ("tender.png", PNG_HEADER, "image/png")},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["document_id"] and body["task_id"]

    resp = await client.get(f"/api/v1/documents/{body['document_id']}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "queued"


async def test_duplicate_upload_conflict(client):
    pid = await _create_project(client)
    for _ in range(2):
        resp = await client.post(
            f"/api/v1/projects/{pid}/documents",
            params={"kind": "tender"},
            files={"file": ("tender.png", PNG_HEADER, "image/png")},
        )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT"


async def test_unsupported_format(client):
    pid = await _create_project(client)
    resp = await client.post(
        f"/api/v1/projects/{pid}/documents",
        params={"kind": "tender"},
        files={"file": ("a.exe", b"MZ...", "application/octet-stream")},
    )
    assert resp.status_code == 422


async def test_pages_empty_before_processing(client):
    pid = await _create_project(client)
    resp = await client.post(
        f"/api/v1/projects/{pid}/documents",
        params={"kind": "tender"},
        files={"file": ("t.png", PNG_HEADER, "image/png")},
    )
    doc_id = resp.json()["document_id"]
    resp = await client.get(f"/api/v1/documents/{doc_id}/pages")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_retry_requires_terminal_state(client):
    pid = await _create_project(client)
    resp = await client.post(
        f"/api/v1/projects/{pid}/documents",
        params={"kind": "tender"},
        files={"file": ("t.png", PNG_HEADER, "image/png")},
    )
    doc_id = resp.json()["document_id"]
    resp = await client.post(f"/api/v1/documents/{doc_id}/retry")
    assert resp.status_code == 422  # queued 状态不允许重试
