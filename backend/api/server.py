"""
FastAPI 服务入口
非阻塞架构：耗时任务在后台线程执行
原始文件持久化到 backend/data/uploads/<document_id>/
"""

import os
import json
import uuid
import shutil
import asyncio
import tempfile
import threading
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse

from config.settings import settings, UPLOAD_PATH
from storage.vector_store import VectorStore
from agent.loop import create_agent
from offline.ingest import ingest_document
from memory.session import get_memory_manager
from .schemas import (
    QueryRequest, QueryResponse, SourceInfo,
    DocumentInfo, DocumentListResponse, UploadResponse, DeleteResponse,
    HealthResponse, DocumentPreviewResponse, TaskStatusResponse
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

vector_store = VectorStore()
agent = None
_agent_lock = threading.Lock()

ingest_executor = None
query_executor = None

# 任务进度表（内存）
tasks: Dict[str, Dict[str, Any]] = {}
tasks_lock = threading.Lock()


def _recover_orphaned_documents():
    """
    服务启动时修复孤儿文档：
    上次进程被杀/重启后，DB 里 status=processing 的记录永远卡住，
    这里统一标记为 failed，提示用户重新上传。
    """
    try:
        docs = vector_store.list_documents()
        fixed = 0
        for d in docs:
            if d["status"] == "processing":
                vector_store.update_document_status(d["id"], "failed")
                fixed += 1
        if fixed:
            logger.warning(f"已修复 {fixed} 个中断的文档任务（状态改为 failed）")
    except Exception as e:
        logger.error(f"孤儿任务恢复失败: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ingest_executor, query_executor

    from concurrent.futures import ThreadPoolExecutor
    ingest_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ingest")
    query_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="query")

    UPLOAD_PATH.mkdir(parents=True, exist_ok=True)
    logger.info(f"原始文件存储目录: {UPLOAD_PATH}")

    _recover_orphaned_documents()

    yield

    ingest_executor.shutdown(wait=False)
    query_executor.shutdown(wait=False)


app = FastAPI(
    title="知识库 Agent API",
    description="基于 Agentic RAG 的知识库问答系统",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_agent():
    global agent
    if agent is None:
        with _agent_lock:
            if agent is None:
                agent = create_agent()
    return agent


def update_task(doc_id: str, **kwargs):
    with tasks_lock:
        if doc_id in tasks:
            tasks[doc_id].update(kwargs)


# ==================== 基础 ====================

@app.get("/", response_model=HealthResponse)
async def root():
    return HealthResponse()


@app.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse()


# ==================== 问答 ====================

@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    logger.info(f"收到问答请求: {request.query}")
    
    # 获取会话记忆
    session_id = request.conversation_id or "default"
    memory_manager = get_memory_manager()
    session = memory_manager.get_session(session_id)
    
    # 获取历史上下文
    context = session.get_context()
    logger.info(f"会话 {session_id} 历史消息数: {len(context)}")
    
    try:
        ag = get_agent()
        
        # 添加用户消息到记忆
        session.add_user_message(request.query)
        
        # 执行 Agent Loop（传入上下文）
        result = await asyncio.to_thread(ag.run, request.query, context)
        
        # 添加助手消息到记忆
        session.add_assistant_message(
            content=result.get("answer", ""),
            sources=result.get("sources", [])
        )
        
        # 保存会话
        memory_manager.save_session(session_id)

        sources = [
            SourceInfo(
                content=s.get("content", ""),
                source=s.get("source", ""),
                page=s.get("page"),
                similarity=s.get("similarity", 0),
                document_id=s.get("document_id", ""),
            )
            for s in result.get("sources", [])
        ]

        return QueryResponse(
            answer=result.get("answer", ""),
            sources=sources,
            has_sources=len(sources) > 0,
            thinking_steps=result.get("thinking_steps", []),
        )
    except Exception as e:
        logger.error(f"问答处理失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query/stream")
async def query_stream(request: QueryRequest):
    """流式问答（SSE），实时推送思考过程"""
    logger.info(f"收到流式问答请求: {request.query}")
    
    # 获取会话记忆
    session_id = request.conversation_id or "default"
    memory_manager = get_memory_manager()
    session = memory_manager.get_session(session_id)
    context = session.get_context()
    logger.info(f"会话 {session_id} 历史消息数: {len(context)}")
    
    # 添加用户消息
    session.add_user_message(request.query)

    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    final_result = {"answer": "", "sources": []}

    def emit(event: Dict[str, Any]):
        loop.call_soon_threadsafe(queue.put_nowait, event)
        if event.get("type") == "answer":
            final_result["answer"] = event.get("content", "")
        if event.get("type") == "sources":
            final_result["sources"] = event.get("sources", [])

    def worker():
        try:
            ag = get_agent()
            ag.run_with_events(request.query, emit, context)
        except Exception as e:
            logger.error(f"流式问答失败: {e}")
            emit({"type": "error", "message": str(e)})
            emit({"type": "done"})

    query_executor.submit(worker)

    async def event_generator():
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=180)
            except asyncio.TimeoutError:
                yield f"data: {json.dumps({'type': 'error', 'message': '处理超时'}, ensure_ascii=False)}\n\n"
                break

            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

            if event.get("type") in ("done", "error"):
                # 保存会话
                session.add_assistant_message(
                    content=final_result["answer"],
                    sources=final_result["sources"]
                )
                memory_manager.save_session(session_id)
                break

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ==================== 会话管理 ====================

@app.get("/sessions")
async def list_sessions():
    """列出所有会话"""
    try:
        memory_manager = get_memory_manager()
        sessions = memory_manager.list_sessions()
        return {"sessions": sessions}
    except Exception as e:
        logger.error(f"列出会话失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """删除会话"""
    try:
        memory_manager = get_memory_manager()
        memory_manager.delete_session(session_id)
        return {"success": True, "message": "会话已删除"}
    except Exception as e:
        logger.error(f"删除会话失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 文档 ====================

@app.get("/documents/list", response_model=DocumentListResponse)
async def list_documents():
    try:
        docs = await asyncio.to_thread(vector_store.list_documents)
        documents = [
            DocumentInfo(
                id=d["id"],
                filename=d["filename"],
                file_type=d["file_type"],
                file_size=d["file_size"],
                status=d["status"],
                created_at=d.get("created_at"),
                chunk_count=d.get("chunk_count", 0),
                has_file=d.get("has_file", False),
            )
            for d in docs
        ]
        return DocumentListResponse(documents=documents, total=len(documents))
    except Exception as e:
        logger.error(f"获取文档列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/documents/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """
    上传文档（立即返回，后台处理）
    原始文件持久化保存，可随时下载
    """
    logger.info(f"收到上传请求: {file.filename}")

    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in [".pdf", ".docx", ".txt", ".md"]:
        if suffix == ".doc":
            raise HTTPException(
                status_code=400,
                detail="不支持旧版 Word 格式 (.doc)。请转换为 .docx 格式后上传。"
            )
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {suffix}")

    task_id = uuid.uuid4().hex
    display_name = Path(file.filename).name

    # 持久化目录: data/uploads/<task_id>/<原文件名>
    doc_dir = UPLOAD_PATH / task_id
    doc_dir.mkdir(parents=True, exist_ok=True)
    stored_path = doc_dir / display_name

    try:
        content = await file.read()

        size_mb = len(content) / 1024 / 1024
        if size_mb > settings.MAX_UPLOAD_SIZE_MB:
            shutil.rmtree(doc_dir, ignore_errors=True)
            raise HTTPException(
                status_code=413,
                detail=f"文件过大（{size_mb:.1f}MB），上限 {settings.MAX_UPLOAD_SIZE_MB}MB"
            )

        with open(stored_path, "wb") as f:
            f.write(content)
    except HTTPException:
        raise
    except Exception as e:
        shutil.rmtree(doc_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"保存文件失败: {e}")

    with tasks_lock:
        tasks[task_id] = {
            "task_id": task_id,
            "status": "queued",
            "progress": 0,
            "message": "排队中",
            "filename": display_name,
            "chunks_count": 0,
            "error": None,
            "document_id": None,
        }

    def progress_callback(percent: int, message: str):
        update_task(task_id, status="processing", progress=percent, message=message)

    def background_ingest():
        try:
            update_task(task_id, status="processing", progress=1, message="开始处理")

            result = ingest_document(
                file_path=stored_path,
                vector_store=vector_store,
                progress_callback=progress_callback,
                display_name=display_name,
                metadata={
                    "stored_path": str(stored_path),
                    "original_size": stored_path.stat().st_size,
                },
            )

            doc_id = result.get("document_id")

            if result.get("success") and doc_id:
                # 目录改为以 document_id 命名，便于关联
                final_dir = UPLOAD_PATH / doc_id
                try:
                    if final_dir.exists():
                        shutil.rmtree(final_dir, ignore_errors=True)
                    doc_dir.rename(final_dir)
                    final_path = final_dir / display_name
                    vector_store.update_document_metadata(
                        doc_id,
                        {
                            "stored_path": str(final_path),
                            "original_size": final_path.stat().st_size,
                        },
                    )
                except Exception as e:
                    logger.warning(f"文件目录重命名失败（不影响使用）: {e}")

                update_task(
                    task_id,
                    status="ready",
                    progress=100,
                    message="处理完成",
                    chunks_count=result.get("chunks_count", 0),
                    document_id=doc_id,
                )
            else:
                update_task(
                    task_id,
                    status="failed",
                    progress=100,
                    message="处理失败",
                    error=result.get("error", "未知错误"),
                    document_id=doc_id,
                )
        except Exception as e:
            logger.error(f"后台处理失败: {e}")
            update_task(task_id, status="failed", progress=100, message="处理失败", error=str(e))

    ingest_executor.submit(background_ingest)

    return UploadResponse(
        success=True,
        document_id=None,
        filename=display_name,
        chunks_count=0,
        task_id=task_id,
        status="processing",
    )


@app.get("/documents/task/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    with tasks_lock:
        task = tasks.get(task_id)

    if not task:
        raise HTTPException(
            status_code=404,
            detail="任务不存在（服务可能已重启，请重新上传）"
        )

    return TaskStatusResponse(
        task_id=task["task_id"],
        status=task["status"],
        progress=task.get("progress", 0),
        message=task.get("message", ""),
        filename=task.get("filename", ""),
        chunks_count=task.get("chunks_count", 0),
        document_id=task.get("document_id"),
        error=task.get("error"),
    )


@app.delete("/documents/{document_id}", response_model=DeleteResponse)
async def delete_document(document_id: str):
    logger.info(f"收到删除请求: {document_id}")
    try:
        # 先获取文档信息（包括 metadata）
        def _get_info():
            return vector_store.get_document_info(document_id)
        doc_info = await asyncio.to_thread(_get_info)
        
        files_deleted = []
        
        if doc_info:
            # 从 metadata 获取 stored_path 并删除
            metadata = doc_info.get("metadata", {})
            stored_path = metadata.get("stored_path")
            
            if stored_path:
                from pathlib import Path
                file_path = Path(stored_path)
                if file_path.exists():
                    # 删除文件所在目录
                    parent_dir = file_path.parent
                    shutil.rmtree(parent_dir, ignore_errors=True)
                    files_deleted.append(str(parent_dir))
                    logger.info(f"已删除文件目录: {parent_dir}")
        
        # 尝试删除 document_id 目录（兼容旧数据）
        doc_dir = UPLOAD_PATH / document_id
        if doc_dir.exists():
            shutil.rmtree(doc_dir, ignore_errors=True)
            files_deleted.append(str(doc_dir))
            logger.info(f"已删除 document_id 目录: {doc_dir}")
        
        # 删除数据库记录
        success = await asyncio.to_thread(vector_store.delete_document, document_id)
        
        if success:
            if files_deleted:
                return DeleteResponse(success=True, message=f"文档删除成功，已清理 {len(files_deleted)} 个文件目录")
            else:
                return DeleteResponse(success=True, message="文档删除成功")
        
        # 数据库中无记录，但可能清理了孤儿文件
        if files_deleted:
            return DeleteResponse(success=True, message=f"已清理孤儿文件，共 {len(files_deleted)} 个目录")
        
        return DeleteResponse(success=False, message="文档不存在")
    except Exception as e:
        logger.error(f"文档删除失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/documents/{document_id}/file")
async def download_document_file(document_id: str):
    """下载/打开原始文件"""
    def _find():
        return vector_store.get_document_file(document_id)

    info = await asyncio.to_thread(_find)

    if not info:
        raise HTTPException(status_code=404, detail="原始文件不存在")

    path_str, filename = info
    path = Path(path_str)

    if not path.exists():
        raise HTTPException(status_code=404, detail="原始文件已丢失")

    return FileResponse(
        path=str(path),
        filename=filename,
        media_type="application/octet-stream",
    )


@app.get("/documents/{document_id}/preview", response_model=DocumentPreviewResponse)
async def preview_document(document_id: str):
    logger.info(f"收到预览请求: {document_id}")

    def _load():
        docs = vector_store.list_documents()
        doc = next((d for d in docs if d["id"] == document_id), None)
        if not doc:
            return None
        chunks = vector_store.get_document_chunks(document_id)
        return doc, chunks

    try:
        data = await asyncio.to_thread(_load)
        if not data:
            raise HTTPException(status_code=404, detail="文档不存在")

        doc, chunks = data
        content = "\n\n".join([c["content"] for c in chunks])

        return DocumentPreviewResponse(
            id=document_id,
            filename=doc["filename"],
            file_type=doc["file_type"],
            content=content,
            pages=chunks,
            has_file=doc.get("has_file", False),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"文档预览失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.server:app", host="0.0.0.0", port=8000, reload=False)