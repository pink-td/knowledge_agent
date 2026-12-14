"""
会话记忆模块
基于数据库的会话历史存储
"""

import json
import logging
from typing import List, Dict, Optional
from datetime import datetime
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)


@dataclass
class Message:
    """单条消息"""
    role: str  # user / assistant / tool
    content: str
    timestamp: str
    tool_calls: Optional[List[Dict]] = None
    tool_call_id: Optional[str] = None
    sources: Optional[List[Dict]] = None  # assistant 消息可携带来源

    def to_api_format(self) -> Dict:
        """转换为 API 调用格式（不含 sources）"""
        msg = {"role": self.role, "content": self.content}
        if self.tool_calls:
            msg["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            msg["tool_call_id"] = self.tool_call_id
        return msg


class SessionMemory:
    """
    会话记忆
    
    存储单个会话的消息历史，支持：
    - 添加消息
    - 获取上下文（用于 LLM 调用）
    - 持久化到数据库
    """
    
    def __init__(self, session_id: str, max_messages: int = 50):
        self.session_id = session_id
        self.max_messages = max_messages
        self.messages: List[Message] = []
    
    def add_user_message(self, content: str):
        """添加用户消息"""
        self.messages.append(Message(
            role="user",
            content=content,
            timestamp=datetime.now().isoformat()
        ))
        self._trim_if_needed()
    
    def add_assistant_message(
        self,
        content: str,
        tool_calls: Optional[List[Dict]] = None,
        sources: Optional[List[Dict]] = None
    ):
        """添加助手消息"""
        self.messages.append(Message(
            role="assistant",
            content=content,
            timestamp=datetime.now().isoformat(),
            tool_calls=tool_calls,
            sources=sources
        ))
        self._trim_if_needed()
    
    def add_tool_message(self, content: str, tool_call_id: str):
        """添加工具消息"""
        self.messages.append(Message(
            role="tool",
            content=content,
            timestamp=datetime.now().isoformat(),
            tool_call_id=tool_call_id
        ))
        self._trim_if_needed()
    
    def get_context(
        self, 
        max_tokens: int = 4000,
        threshold_ratio: float = 0.8,
        enable_compression: bool = True
    ) -> List[Dict]:
        """
        获取用于 LLM 调用的上下文
        
        支持自动压缩：当上下文超过阈值时，用 LLM 生成历史摘要
        
        Args:
            max_tokens: 最大 token 数
            threshold_ratio: 触发压缩的阈值比例（默认 80%）
            enable_compression: 是否启用压缩
        """
        if not self.messages:
            return []
        
        # 倒序收集最近消息
        context = []
        turns = 0
        max_turns = 20  # 最多 20 轮历史
        
        for msg in reversed(self.messages):
            context.insert(0, msg.to_api_format())
            if msg.role == "user":
                turns += 1
                if turns >= max_turns:
                    break
        
        # 自动压缩
        if enable_compression:
            from .compression import compress_context
            from agent.llm_client import LLMClient
            
            # 创建 LLM 客户端用于生成摘要
            try:
                llm = LLMClient()
            except Exception:
                llm = None
            
            context, result = compress_context(
                context,
                max_tokens=max_tokens,
                threshold_ratio=threshold_ratio,
                llm_client=llm,
            )
            
            if result.summary:
                logger.info(
                    f"上下文压缩: {result.original_tokens} → {result.compressed_tokens} tokens"
                )
        
        return context
    
    def get_last_sources(self) -> List[Dict]:
        """获取最近一次回答的来源"""
        for msg in reversed(self.messages):
            if msg.role == "assistant" and msg.sources:
                return msg.sources
        return []
    
    def _trim_if_needed(self):
        """修剪消息数量"""
        if len(self.messages) > self.max_messages:
            # 保留最近的 max_messages 条
            self.messages = self.messages[-self.max_messages:]
    
    def to_dict(self) -> Dict:
        """序列化"""
        return {
            "session_id": self.session_id,
            "messages": [asdict(m) for m in self.messages]
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> "SessionMemory":
        """反序列化"""
        memory = cls(session_id=data["session_id"])
        for m in data.get("messages", []):
            memory.messages.append(Message(**m))
        return memory


class MemoryManager:
    """
    会话记忆管理器
    
    管理所有会话的记忆实例，支持持久化
    """
    
    def __init__(self, persist_to_db: bool = True):
        self.persist_to_db = persist_to_db
        self._cache: Dict[str, SessionMemory] = {}
        
        if persist_to_db:
            self._init_db()
    
    def _init_db(self):
        """初始化数据库表"""
        from storage.vector_store import get_connection
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS session_memories (
                        session_id VARCHAR(64) PRIMARY KEY,
                        messages JSONB NOT NULL DEFAULT '[]',
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.commit()
        logger.info("会话记忆表已初始化")
    
    def get_session(self, session_id: str) -> SessionMemory:
        """获取或创建会话记忆"""
        if session_id not in self._cache:
            memory = SessionMemory(session_id)
            
            if self.persist_to_db:
                # 尝试从数据库加载
                from storage.vector_store import get_connection
                try:
                    with get_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute(
                                "SELECT messages FROM session_memories WHERE session_id = %s",
                                (session_id,)
                            )
                            row = cur.fetchone()
                            if row:
                                memory = SessionMemory.from_dict({
                                    "session_id": session_id,
                                    "messages": row[0]
                                })
                                logger.info(f"从数据库加载会话记忆: {session_id}")
                except Exception as e:
                    logger.warning(f"加载会话记忆失败（将创建新的）: {e}")
            
            self._cache[session_id] = memory
        
        return self._cache[session_id]
    
    def save_session(self, session_id: str):
        """保存会话到数据库"""
        if not self.persist_to_db:
            return
        
        memory = self._cache.get(session_id)
        if not memory:
            return
        
        from storage.vector_store import get_connection
        try:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO session_memories (session_id, messages, updated_at)
                        VALUES (%s, %s, NOW())
                        ON CONFLICT (session_id) DO UPDATE SET
                            messages = EXCLUDED.messages,
                            updated_at = NOW()
                    """, (session_id, json.dumps([asdict(m) for m in memory.messages])))
                    conn.commit()
            logger.debug(f"会话记忆已保存: {session_id}")
        except Exception as e:
            logger.error(f"保存会话记忆失败: {e}")
    
    def delete_session(self, session_id: str):
        """删除会话"""
        if session_id in self._cache:
            del self._cache[session_id]
        
        if self.persist_to_db:
            from storage.vector_store import get_connection
            try:
                with get_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute("DELETE FROM session_memories WHERE session_id = %s", (session_id,))
                        conn.commit()
            except Exception as e:
                logger.error(f"删除会话记忆失败: {e}")
    
    def list_sessions(self) -> List[str]:
        """列出所有会话 ID"""
        if self.persist_to_db:
            from storage.vector_store import get_connection
            try:
                with get_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT session_id FROM session_memories ORDER BY updated_at DESC")
                        return [row[0] for row in cur.fetchall()]
            except Exception as e:
                logger.error(f"列出会话失败: {e}")
        return list(self._cache.keys())


# 全局单例
_memory_manager: Optional[MemoryManager] = None


def get_memory_manager() -> MemoryManager:
    """获取全局记忆管理器"""
    global _memory_manager
    if _memory_manager is None:
        _memory_manager = MemoryManager(persist_to_db=True)
    return _memory_manager