"""端到端冒烟脚本：上传样例 PDF → OCR → 提取 → 匹配 → 清单。

用法（先启动 API，memory 队列模式无需 workers 终端）：
    python samples/e2e_smoke.py [API_BASE，默认 http://127.0.0.1:8010/api/v1]
"""
import asyncio
import sys
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010/api/v1"
PDF = Path(__file__).parent / "tender_sample.pdf"

TERMINAL = {"completed", "succeeded", "failed"}


async def wait_for(c: httpx.AsyncClient, pid: str, task_type: str) -> dict[str, str]:
    statuses: dict[str, str] = {}
    for _ in range(90):
        tasks = (await c.get(f"{BASE}/projects/{pid}/tasks")).json()
        statuses = {t["type"]: t["status"] for t in tasks}
        if statuses.get(task_type) in TERMINAL:
            break
        await asyncio.sleep(1)
    return statuses


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as c:
        pid = (await c.post(f"{BASE}/projects", json={"name": "e2e-smoke"})).json()["id"]
        print("project:", pid)

        with open(PDF, "rb") as f:
            r = await c.post(
                f"{BASE}/projects/{pid}/documents",
                params={"kind": "tender"},
                files={"file": (PDF.name, f, "application/pdf")},
            )
        print("upload:", r.status_code, r.json())

        print("after ocr:", await wait_for(c, pid, "ocr"))
        print("extract trigger:", (await c.post(f"{BASE}/projects/{pid}/extract")).status_code)
        print("after extract:", await wait_for(c, pid, "extract"))
        print("match trigger:", (await c.post(f"{BASE}/projects/{pid}/match")).status_code)
        statuses = await wait_for(c, pid, "match")
        print("after match:", statuses)

        cl = (await c.get(f"{BASE}/projects/{pid}/clauses")).json()
        cl = cl.get("items", cl) if isinstance(cl, dict) else cl
        cats: dict[str, int] = {}
        for x in cl:
            cats[x["category"]] = cats.get(x["category"], 0) + 1
        print("clauses by category:", cats)

        chk = (await c.get(f"{BASE}/projects/{pid}/checklist")).json() or {}
        body = chk.get("checklist", chk)
        cons = chk.get("conclusions", [])
        print("checklist version:", body.get("version"), "conclusions:", len(cons))
        for it in cons[:6]:
            print(" -", it.get("result"), "|", (it.get("requirement_excerpt") or "")[:40])

        assert statuses.get("ocr") == "succeeded", "ocr 应成功"
        assert statuses.get("extract") == "succeeded", "extract 应成功"
        assert statuses.get("match") == "succeeded", "match 应成功"
        assert cats.get("qualification", 0) >= 3, "应提取到资格条款"
        assert len(cons) == cats.get("qualification", 0), "结论数应等于资格条款数"
        print("E2E SMOKE PASSED")


asyncio.run(main())
