"""
向量化模块
使用本地 sentence-transformers 模型

设备策略（自动降级）：
- 有 CUDA GPU：device=cuda + float16（最快）
- 无 GPU：device=cpu + float32（bfloat16 在 CPU 上会慢 5 倍）
"""

from typing import List, Optional
import os
import logging

import torch
from sentence_transformers import SentenceTransformer

from config.settings import settings

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "Qwen/Qwen3-Embedding-0.6B"
EMBEDDING_DIMENSIONS = 1024

_model_instance: Optional[SentenceTransformer] = None
_device_info = {"device": "cpu", "dtype": "float32"}


def _pick_device():
    """选择推理设备"""
    if torch.cuda.is_available():
        return "cuda", torch.float16
    return "cpu", torch.float32


def get_embedding_model() -> SentenceTransformer:
    """获取全局模型实例"""
    global _model_instance

    if _model_instance is None:
        device, dtype = _pick_device()

        if device == "cpu":
            cpu_count = os.cpu_count() or 4
            torch.set_num_threads(cpu_count)

        model_name = settings.EMBEDDING_MODEL or DEFAULT_EMBEDDING_MODEL
        logger.info(
            f"加载 Embedding 模型: {model_name} | device={device} | dtype={dtype}"
        )

        _model_instance = SentenceTransformer(
            model_name,
            device=device,
            model_kwargs={"dtype": dtype},
        )

        # 预热
        _model_instance.encode(["预热"], normalize_embeddings=True, show_progress_bar=False)

        _device_info["device"] = device
        _device_info["dtype"] = str(dtype).replace("torch.", "")
        logger.info(
            f"模型就绪 | 维度={_model_instance.get_embedding_dimension()} | 设备={device}"
        )

    return _model_instance


def get_device_info() -> dict:
    """获取当前推理设备信息"""
    if _model_instance is None:
        get_embedding_model()
    return dict(_device_info)


class Embedder:
    """文档向量化器"""

    def __init__(self, model_name: Optional[str] = None):
        self.model = get_embedding_model()
        self.embedding_dim = self.model.get_embedding_dimension()

    def embed_texts(self, texts: List[str], batch_size: int = 64) -> List[List[float]]:
        """批量向量化文本"""
        if not texts:
            return []

        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [emb.tolist() for emb in embeddings]

    def embed_single(self, text: str) -> List[float]:
        """向量化单条文本"""
        embeddings = self.embed_texts([text], batch_size=1)
        return embeddings[0] if embeddings else []

    def embed_batch(
        self,
        texts: List[str],
        batch_size: int = 64,
        progress_callback=None,
    ) -> List[List[float]]:
        """
        分批向量化大量文本，支持进度回调

        Args:
            progress_callback: 回调 (已完成数, 总数)
        """
        all_embeddings: List[List[float]] = []
        total = len(texts)

        for i in range(0, total, batch_size):
            batch = texts[i:i + batch_size]
            all_embeddings.extend(self.embed_texts(batch, batch_size=batch_size))

            done = min(i + batch_size, total)
            if progress_callback:
                try:
                    progress_callback(done, total)
                except Exception:
                    pass

        return all_embeddings

    def get_embedding_dimension(self) -> int:
        return self.embedding_dim