"""嵌入适配器：multilingual-MiniLM（宪法基线，惰性加载单例）。"""

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger("embeddings")

_model = None


def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        name = get_settings().embedding_model
        log.info("loading embedding model %s", name)
        _model = SentenceTransformer(name)
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    model = get_model()
    vectors = model.encode(texts, normalize_embeddings=True)
    return [list(map(float, v)) for v in vectors]


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]


def set_model(model: object | None) -> None:
    """测试注入伪模型。"""
    global _model
    _model = model
