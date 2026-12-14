"""
配置管理模块
"""

from pathlib import Path
from pydantic_settings import BaseSettings

# 后端根目录
BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """应用配置"""

    # 数据库
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/knowledge_agent"

    # Embedding 模型（本地）
    EMBEDDING_MODEL: str = "Qwen/Qwen3-Embedding-0.6B"

    # LLM API（DeepSeek）
    LLM_API_KEY: str
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_MODEL: str = "deepseek-chat"

    # 分块配置
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50

    # 检索配置
    RETRIEVAL_TOP_K: int = 5

    # Agent 配置
    AGENT_MAX_ITERATIONS: int = 5

    # 文件存储（原始文件持久化目录）
    UPLOAD_DIR: str = str(BACKEND_ROOT / "data" / "uploads")

    # 上传限制
    MAX_UPLOAD_SIZE_MB: int = 200

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()

# 确保上传目录存在
UPLOAD_PATH = Path(settings.UPLOAD_DIR)
UPLOAD_PATH.mkdir(parents=True, exist_ok=True)