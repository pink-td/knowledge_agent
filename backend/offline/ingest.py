"""
文档入库脚本
离线处理：解析、分块、向量化、存入数据库
支持进度回调与耗时预估
"""

import argparse
import logging
import time
from pathlib import Path
from typing import Optional, List, Callable, Dict, Any

from config.settings import settings
from storage.vector_store import VectorStore
from .parser import DocumentParser
from .chunker import Chunker
from .embedder import Embedder

logger = logging.getLogger(__name__)

# 进度区间
P_CREATE = (0, 5)
P_PARSE = (5, 20)
P_CHUNK = (20, 30)
P_EMBED = (30, 92)
P_STORE = (92, 99)


def _fmt_duration(seconds: float) -> str:
    seconds = int(max(0, seconds))
    if seconds < 60:
        return f"{seconds}秒"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m}分{s}秒"
    h, m = divmod(m, 60)
    return f"{h}小时{m}分"


def ingest_document(
    file_path: Path,
    vector_store: Optional[VectorStore] = None,
    parser: Optional[DocumentParser] = None,
    chunker: Optional[Chunker] = None,
    embedder: Optional[Embedder] = None,
    progress_callback: Optional[Callable[[int, str], None]] = None,
    display_name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> dict:
    """
    入库单个文档

    Args:
        file_path: 文档路径（临时或持久化文件）
        display_name: 显示用的原始文件名
        metadata: 附加元数据（如原始文件存储路径）
    """
    def report(percent: float, message: str):
        if progress_callback:
            try:
                progress_callback(int(percent), message)
            except Exception:
                pass
        logger.info(f"[{percent:.1f}%] {message}")

    vector_store = vector_store or VectorStore()
    parser = parser or DocumentParser()
    chunker = chunker or Chunker(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
    )

    filename = display_name or file_path.name

    report(P_CREATE[0], "创建文档记录")

    doc_id = vector_store.create_document(
        filename=filename,
        file_type=file_path.suffix.lower().replace(".", ""),
        file_size=file_path.stat().st_size,
        metadata=metadata,
    )

    try:
        # 解析
        report(P_PARSE[0], "解析文档内容")
        parsed_doc = parser.parse(file_path)
        report(P_PARSE[1], f"解析完成，共 {parsed_doc['total_pages']} 段")

        # 分块
        report(P_CHUNK[0], "文档分块")
        chunks = chunker.chunk_document(
            parsed_doc=parsed_doc,
            filename=filename,
            document_id=doc_id,
        )
        total_chunks = len(chunks)

        if total_chunks == 0:
            raise ValueError("文档解析后没有有效内容（可能是扫描版 PDF 或空文档）")

        report(P_CHUNK[1], f"分块完成，共 {total_chunks} 个片段")

        # 向量化（带 ETA）
        embedder = embedder or Embedder()
        texts = [c["content"] for c in chunks]

        started = time.time()

        def on_embed_progress(done: int, total: int):
            ratio = done / total if total else 1
            percent = P_EMBED[0] + (P_EMBED[1] - P_EMBED[0]) * ratio

            elapsed = time.time() - started
            if done > 0 and done < total:
                eta = elapsed / done * (total - done)
                msg = f"向量化 {done}/{total}，剩余约 {_fmt_duration(eta)}"
            elif done >= total:
                msg = f"向量化完成 {total}/{total}"
            else:
                msg = f"向量化 {done}/{total}"

            report(percent, msg)

        embeddings = embedder.embed_batch(
            texts,
            batch_size=64,
            progress_callback=on_embed_progress,
        )

        # 存储
        report(P_STORE[0], "写入数据库")
        for chunk, embedding in zip(chunks, embeddings):
            chunk["embedding"] = embedding

        vector_store.add_chunks_batch(chunks)

        vector_store.update_document_status(doc_id, "ready")
        report(100, "处理完成")

        return {
            "success": True,
            "document_id": doc_id,
            "filename": filename,
            "chunks_count": total_chunks,
            "file_type": parsed_doc["file_type"],
        }

    except Exception as e:
        logger.error(f"处理失败: {e}")
        vector_store.update_document_status(doc_id, "failed")
        return {
            "success": False,
            "document_id": doc_id,
            "filename": filename,
            "error": str(e),
        }


def ingest_directory(dir_path: Path, extensions: Optional[List[str]] = None) -> List[dict]:
    extensions = extensions or [".pdf", ".docx", ".doc", ".txt", ".md"]
    results = []
    for ext in extensions:
        for file_path in dir_path.glob(f"*{ext}"):
            results.append(ingest_document(file_path))
    return results


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

    parser = argparse.ArgumentParser(description="知识库文档入库工具")
    parser.add_argument("--file", "-f", type=str, help="单个文件路径")
    parser.add_argument("--dir", "-d", type=str, help="目录路径")
    parser.add_argument("--ext", "-e", nargs="+", default=[".pdf", ".docx", ".txt", ".md"])

    args = parser.parse_args()

    if args.file:
        print(f"入库结果: {ingest_document(Path(args.file))}")
    elif args.dir:
        results = ingest_directory(Path(args.dir), args.ext)
        ok = sum(1 for r in results if r.get("success"))
        print(f"入库完成: {ok}/{len(results)} 成功")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()