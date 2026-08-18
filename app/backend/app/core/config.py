"""核心配置：环境变量驱动，默认值与宪法基线一致。"""
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "bid-review"

    # 存储（宪法: MySQL 8.0 utf8mb4；测试可覆盖为 sqlite+aiosqlite）。
    # 生产部署 MUST 经 BID_DATABASE_URL 注入凭据，禁止使用默认账号。
    database_url: str = "mysql+aiomysql://bidreview@127.0.0.1:3306/bidreview?charset=utf8mb4"
    # 任务队列（宪法: BullMQ + Memurai，Redis 协议）
    redis_url: str = "redis://127.0.0.1:6379"
    # 队列后端：bull=生产（BullMQ+Memurai）；memory=开发单进程（workers 随 API 进程内运行）
    queue_backend: str = "bull"
    # LLM 唯一对外出口（宪法: 企业脱敏网关）
    llm_gateway_url: str = "https://llm-gateway.intranet/v1"
    llm_gateway_token: str = ""

    # 本地文件/向量存储（宪法: 全本地）
    storage_dir: str = "storage"
    lancedb_dir: str = "lancedb_data"

    # 业务阈值（spec Assumptions，可配置）
    ocr_confidence_threshold: float = 0.6
    qualification_expiry_days: int = 30
    flow_alert_days: int = 3
    max_task_attempts: int = 3

    # 分块/嵌入（宪法: 父1500/子400，multilingual-MiniLM）
    embedding_model: str = "paraphrase-multilingual-MiniLM-L12-v2"
    chunk_parent_tokens: int = 1500
    chunk_child_tokens: int = 400

    model_config = {"env_prefix": "BID_", "env_file": ".env", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
