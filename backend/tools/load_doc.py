"""
文档加载工具
加载整个文档到上下文，支持深度问答
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import logging

from storage.vector_store import VectorStore

logger = logging.getLogger(__name__)


# ==================== 输入输出模型 ====================

class LoadDocInput(BaseModel):
    """文档加载工具输入"""
    document_id: str = Field(description="文档ID")


class LoadDocOutput(BaseModel):
    """文档加载工具输出"""
    success: bool = Field(description="是否成功加载")
    filename: Optional[str] = Field(default=None, description="文档名")
    content: Optional[str] = Field(default=None, description="文档完整内容")
    chunk_count: int = Field(default=0, description="片段数量")
    error: Optional[str] = Field(default=None, description="错误信息")


# ==================== 工具定义 ====================

TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "load_document",
        "description": (
            "加载指定文档的完整内容到上下文中。"
            "当用户需要深入了解某个文档的具体内容、全文分析、或基于完整文档回答问题时使用。"
            "参数 document_id 可以从之前的检索结果中获取。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "document_id": {
                    "type": "string",
                    "description": "要加载的文档ID，可从检索结果的 document_id 字段获取"
                }
            },
            "required": ["document_id"]
        }
    }
}


class LoadDocumentTool:
    """文档加载工具类"""
    
    def __init__(self, vector_store: Optional[VectorStore] = None):
        """
        初始化文档加载工具
        
        Args:
            vector_store: 向量存储实例
        """
        self.vector_store = vector_store or VectorStore()
    
    def load(self, document_id: str) -> LoadDocOutput:
        """
        加载文档完整内容
        
        Args:
            document_id: 文档ID
        
        Returns:
            加载结果
        """
        logger.info(f"加载文档: {document_id}")
        
        try:
            # 1. 获取文档信息
            docs = self.vector_store.list_documents()
            doc = next((d for d in docs if d["id"] == document_id), None)
            
            if not doc:
                logger.warning(f"文档不存在: {document_id}")
                return LoadDocOutput(
                    success=False,
                    error=f"文档不存在: {document_id}"
                )
            
            filename = doc["filename"]
            
            # 2. 获取所有片段
            chunks = self.vector_store.get_document_chunks(document_id)
            
            if not chunks:
                logger.warning(f"文档无内容: {document_id}")
                return LoadDocOutput(
                    success=False,
                    filename=filename,
                    error="文档无内容片段"
                )
            
            # 3. 组装完整内容
            # 按页码分组，便于阅读
            content_parts = []
            current_page = None
            
            for chunk in chunks:
                page = chunk.get("page_number")
                text = chunk.get("content", "")
                
                if page and page != current_page:
                    content_parts.append(f"\n--- 第 {page} 页 ---\n")
                    current_page = page
                
                content_parts.append(text)
            
            full_content = "".join(content_parts)
            
            logger.info(f"文档加载完成: {filename}, {len(chunks)} 个片段, {len(full_content)} 字符")
            
            return LoadDocOutput(
                success=True,
                filename=filename,
                content=full_content,
                chunk_count=len(chunks)
            )
            
        except Exception as e:
            logger.error(f"加载文档失败: {e}")
            return LoadDocOutput(
                success=False,
                error=f"加载失败: {str(e)}"
            )


# ==================== 便捷函数 ====================

_tool_instance: Optional[LoadDocumentTool] = None


def get_load_tool() -> LoadDocumentTool:
    """获取工具实例"""
    global _tool_instance
    if _tool_instance is None:
        _tool_instance = LoadDocumentTool()
    return _tool_instance


def load_document(document_id: str) -> Dict[str, Any]:
    """
    文档加载便捷函数
    
    Args:
        document_id: 文档ID
    
    Returns:
        加载结果字典
    """
    tool = get_load_tool()
    result = tool.load(document_id)
    return result.model_dump()