"""
知识库检索工具
封装 RAG 检索能力，供 Agent Loop 调用
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import logging

from config.settings import settings
from storage.vector_store import VectorStore

logger = logging.getLogger(__name__)


# ==================== 输入输出模型 ====================

class SearchKBInput(BaseModel):
    """知识库检索工具输入"""
    query: str = Field(description="检索查询语句，可以是问题或关键词")
    top_k: int = Field(default=5, description="返回结果数量，默认5")


class SourceResult(BaseModel):
    """单条检索结果"""
    content: str = Field(description="片段内容")
    filename: str = Field(description="文档名")
    page_number: Optional[int] = Field(default=None, description="页码")
    section_title: Optional[str] = Field(default=None, description="章节标题")
    similarity: float = Field(description="相似度分数")
    document_id: str = Field(description="文档ID")


class SearchKBOutput(BaseModel):
    """知识库检索工具输出"""
    results: List[SourceResult] = Field(default_factory=list, description="检索结果列表")
    has_result: bool = Field(description="是否有结果")
    query: str = Field(description="原始查询")
    error: Optional[str] = Field(default=None, description="错误信息，仅当检索失败时有值")
    is_error: bool = Field(default=False, description="是否发生错误")


# ==================== 工具定义 ====================

TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_knowledge_base",
        "description": "从知识库中检索相关文档片段。当用户问题涉及知识库中的内容时使用此工具。",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "检索查询语句，可以是问题或关键词"
                },
                "top_k": {
                    "type": "integer",
                    "description": "返回结果数量，默认5",
                    "default": 5
                }
            },
            "required": ["query"]
        }
    }
}


class SearchKBTool:
    """知识库检索工具类"""
    
    def __init__(
        self,
        vector_store: Optional[VectorStore] = None,
        embedder = None,
        top_k: int = 5
    ):
        """
        初始化检索工具
        
        Args:
            vector_store: 向量存储实例
            embedder: 向量化器实例
            top_k: 默认返回结果数
        """
        self.vector_store = vector_store or VectorStore()
        self._embedder = embedder
        self.top_k = top_k
    
    @property
    def embedder(self):
        """延迟初始化向量化器"""
        if self._embedder is None:
            from offline.embedder import Embedder
            self._embedder = Embedder()
        return self._embedder
    
    def search(self, query: str, top_k: Optional[int] = None) -> SearchKBOutput:
        """
        执行检索
        
        Args:
            query: 查询语句
            top_k: 返回结果数
        
        Returns:
            检索结果
        """
        top_k = top_k or self.top_k
        logger.info(f"检索查询: {query}, top_k={top_k}")
        
        try:
            # 1. 向量化查询
            query_embedding = self.embedder.embed_single(query)
            
            # 2. 向量检索
            raw_results = self.vector_store.search(
                query_embedding=query_embedding,
                limit=top_k
            )
            
            # 3. 格式化结果
            results = [
                SourceResult(
                    content=r["content"],
                    filename=r["filename"],
                    page_number=r.get("page_number"),
                    section_title=r.get("section_title"),
                    similarity=r.get("similarity", 0),
                    document_id=r.get("document_id", "")
                )
                for r in raw_results
            ]
            
            logger.info(f"检索完成: 找到 {len(results)} 条结果")
            
            return SearchKBOutput(
                results=results,
                has_result=len(results) > 0,
                query=query
            )
            
        except Exception as e:
            logger.error(f"检索失败: {e}")
            return SearchKBOutput(
                results=[],
                has_result=False,
                query=query,
                error=str(e),
                is_error=True
            )


# ==================== 便捷函数 ====================

# 全局工具实例（延迟初始化）
_tool_instance: Optional[SearchKBTool] = None


def get_search_tool() -> SearchKBTool:
    """获取检索工具实例"""
    global _tool_instance
    if _tool_instance is None:
        _tool_instance = SearchKBTool(top_k=settings.RETRIEVAL_TOP_K)
    return _tool_instance


def search_knowledge_base(query: str, top_k: int = 5) -> Dict[str, Any]:
    """
    知识库检索便捷函数
    
    Args:
        query: 查询语句
        top_k: 返回结果数
    
    Returns:
        检索结果字典
    """
    tool = get_search_tool()
    result = tool.search(query, top_k)
    return result.model_dump()