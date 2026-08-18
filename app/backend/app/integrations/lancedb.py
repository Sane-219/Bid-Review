"""LanceDB 适配器：本地向量库（tender_chunks / historical_chunks，research R-04）。"""
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger("lancedb")

_db = None

TABLES = ("tender_chunks", "historical_chunks")


def get_db():
    global _db
    if _db is None:
        import lancedb

        path = Path(get_settings().lancedb_dir)
        path.mkdir(parents=True, exist_ok=True)
        _db = lancedb.connect(str(path))
    return _db


def set_db(db: Any | None) -> None:
    """测试注入伪 DB。"""
    global _db
    _db = db


def add_chunks(table: str, rows: list[dict]) -> None:
    """rows: [{chunk_id, document_id, project_id, kind, parent_id, text, vector}]"""
    db = get_db()
    if table in db.table_names():
        db.open_table(table).add(rows)
    else:
        db.create_table(table, data=rows)
    log.info("lancedb +%d rows -> %s", len(rows), table)


def table_exists(table: str) -> bool:
    """表是否已创建（向量库从未写入时表不存在）。"""
    return table in get_db().table_names()


def delete_by_project(project_id: str) -> None:
    """删除两表中指定项目的全部 chunk 行；表不存在则跳过。"""
    db = get_db()
    for table in TABLES:
        if table in db.table_names():
            db.open_table(table).delete(f"project_id = '{project_id}'")
            log.info("lancedb delete project=%s table=%s", project_id, table)


def search_chunks(
    table: str, vector: list[float], limit: int = 5, where: str | None = None
) -> list[dict]:
    db = get_db()
    if table not in db.table_names():
        # 向量库为空时表尚未创建，视为无命中而非报错
        return []
    tbl = db.open_table(table)
    query = tbl.search(vector).limit(limit)
    if where:
        query = query.where(where)
    results = query.to_list()
    return [
        {
            "chunk_id": r.get("chunk_id"),
            "document_id": r.get("document_id"),
            "parent_id": r.get("parent_id"),
            "text": r.get("text"),
            "score": 1.0 - float(r.get("_distance", 0.0)),
        }
        for r in results
    ]
