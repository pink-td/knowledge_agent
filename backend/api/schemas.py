"""
API 请求和响应模型
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


# ==================== 问答相关 ====================

class QueryRequest(BaseModel):
    """问答请求"""
    query: str = Field(description="用户问题")
    conversation_id: Optional[str] = Field(default=None, description="会话ID")


class SourceInfo(BaseModel):
    """引用来源"""
    content: str = Field(description="片段内容")
    source: str = Field(description="文档名")
    page: Optional[int] = Field(default=None, description="页码")
    similarity: float = Field(default=0, description="相似度分数")
    document_id: Optional[str] = Field(default=None, description="文档ID")


class ThinkingStep(BaseModel):
    """思考步骤"""
    type: str
    content: str
    tool_name: Optional[str] = None
    tool_args: Optional[Dict[str, Any]] = None
    tool_result: Optional[Dict[str, Any]] = None


class QueryResponse(BaseModel):
    """问答响应"""
    answer: str = Field(description="答案内容")
    sources: List[SourceInfo] = Field(default_factory=list)
    has_sources: bool = Field(default=False)
    thinking_steps: List[Dict[str, Any]] = Field(default_factory=list)


# ==================== 文档相关 ====================

class DocumentInfo(BaseModel):
    """文档信息"""
    id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    created_at: Optional[str] = None
    chunk_count: int = 0
    has_file: bool = False


class DocumentListResponse(BaseModel):
    """文档列表响应"""
    documents: List[DocumentInfo]
    total: int


class UploadResponse(BaseModel):
    """上传响应（立即返回）"""
    success: bool
    document_id: Optional[str] = None
    filename: str
    chunks_count: int = 0
    error: Optional[str] = None
    task_id: Optional[str] = None
    status: Optional[str] = None


class TaskStatusResponse(BaseModel):
    """任务状态响应"""
    task_id: str
    status: str  # queued / processing / ready / failed
    progress: int = 0
    message: str = ""
    filename: str = ""
    chunks_count: int = 0
    document_id: Optional[str] = None
    error: Optional[str] = None


class DeleteResponse(BaseModel):
    """删除响应"""
    success: bool
    message: str


class DocumentPreviewResponse(BaseModel):
    """文档预览响应"""
    id: str
    filename: str
    file_type: str
    content: str
    pages: List[Dict[str, Any]] = Field(default_factory=list)
    has_file: bool = False


# ==================== 通用响应 ====================

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = "ok"
    version: str = "0.3.0"
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())