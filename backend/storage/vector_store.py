"""
向量存储操作模块
"""

import json
from typing import List, Dict, Optional
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

from config.settings import settings
from .models import Base, Document, DocumentChunk, create_tables


class VectorStore:
    """pgvector 向量存储操作"""
    
    def __init__(self):
        self.engine = create_engine(settings.DATABASE_URL)
        self.SessionLocal = sessionmaker(bind=self.engine)
        self._initialized = False
    
    def _ensure_tables(self):
        """确保表已创建"""
        if not self._initialized:
            create_tables(self.engine)
            self._initialized = True
    
    def get_session(self) -> Session:
        """获取数据库会话"""
        self._ensure_tables()
        return self.SessionLocal()
    
    # ==================== 文档操作 ====================
    
    def create_document(
        self,
        filename: str,
        file_type: str,
        file_size: int,
        metadata: Optional[dict] = None
    ) -> str:
        """创建文档记录"""
        session = self.get_session()
        try:
            doc = Document(
                id=str(uuid4()),
                filename=filename,
                file_type=file_type,
                file_size=file_size,
                doc_metadata=metadata,
                status="processing"
            )
            session.add(doc)
            session.commit()
            return doc.id
        finally:
            session.close()
    
    def update_document_status(self, doc_id: str, status: str):
        """更新文档状态"""
        session = self.get_session()
        try:
            doc = session.query(Document).filter(Document.id == doc_id).first()
            if doc:
                doc.status = status
                session.commit()
        finally:
            session.close()
    
    def list_documents(self) -> List[Dict]:
        """获取文档列表"""
        from pathlib import Path
        session = self.get_session()
        try:
            docs = session.query(Document).order_by(Document.created_at.desc()).all()
            result = []
            for doc in docs:
                meta = doc.doc_metadata or {}
                stored = meta.get("stored_path")
                has_file = bool(stored) and Path(stored).exists()
                result.append({
                    "id": doc.id,
                    "filename": doc.filename,
                    "file_type": doc.file_type,
                    "file_size": doc.file_size,
                    "status": doc.status,
                    "created_at": doc.created_at.isoformat() if doc.created_at else None,
                    "chunk_count": len(doc.chunks) if doc.chunks else 0,
                    "has_file": has_file,
                })
            return result
        finally:
            session.close()

    def update_document_metadata(self, doc_id: str, metadata: Dict) -> bool:
        """更新文档元数据"""
        session = self.get_session()
        try:
            doc = session.query(Document).filter(Document.id == doc_id).first()
            if doc:
                doc.doc_metadata = metadata
                session.commit()
                return True
            return False
        finally:
            session.close()

    def get_document_file(self, doc_id: str) -> Optional[tuple]:
        """获取文档原始文件路径 (path, filename)"""
        from pathlib import Path
        session = self.get_session()
        try:
            doc = session.query(Document).filter(Document.id == doc_id).first()
            if not doc:
                return None
            meta = doc.doc_metadata or {}
            stored = meta.get("stored_path")
            if not stored or not Path(stored).exists():
                return None
            return (stored, doc.filename)
        finally:
            session.close()
    
    def get_document_info(self, doc_id: str) -> Optional[Dict]:
        """获取文档信息（包括 metadata）"""
        session = self.get_session()
        try:
            doc = session.query(Document).filter(Document.id == doc_id).first()
            if not doc:
                return None
            return {
                "id": doc.id,
                "filename": doc.filename,
                "status": doc.status,
                "metadata": doc.doc_metadata or {},
            }
        finally:
            session.close()
    
    def delete_document(self, doc_id: str) -> bool:
        """删除文档及其片段"""
        session = self.get_session()
        try:
            doc = session.query(Document).filter(Document.id == doc_id).first()
            if doc:
                session.delete(doc)
                session.commit()
                return True
            return False
        finally:
            session.close()
    
    # ==================== 片段操作 ====================
    
    def add_chunk(
        self,
        document_id: str,
        chunk_index: int,
        content: str,
        embedding: List[float],
        page_number: Optional[int] = None,
        section_title: Optional[str] = None,
        start_char: Optional[int] = None,
        end_char: Optional[int] = None
    ) -> str:
        """添加文档片段"""
        session = self.get_session()
        try:
            chunk = DocumentChunk(
                id=str(uuid4()),
                document_id=document_id,
                chunk_index=chunk_index,
                content=content,
                embedding=embedding,
                page_number=page_number,
                section_title=section_title,
                start_char=start_char,
                end_char=end_char
            )
            session.add(chunk)
            session.commit()
            return chunk.id
        finally:
            session.close()
    
    def add_chunks_batch(self, chunks: List[Dict]) -> int:
        """批量添加片段"""
        session = self.get_session()
        try:
            # 清理内容中的特殊字符
            import re
            def clean_content(content):
                if not content:
                    return ""
                content = content.replace('\x00', '')
                content = re.sub(r'[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]', '', content)
                return content
            
            chunk_objects = [
                DocumentChunk(
                    id=str(uuid4()),
                    document_id=c["document_id"],
                    chunk_index=c["chunk_index"],
                    content=clean_content(c["content"]),
                    embedding=c["embedding"],
                    page_number=c.get("page_number"),
                    section_title=c.get("section_title"),
                    start_char=c.get("start_char"),
                    end_char=c.get("end_char")
                )
                for c in chunks
            ]
            session.bulk_save_objects(chunk_objects)
            session.commit()
            return len(chunk_objects)
        finally:
            session.close()
    
    # ==================== 向量检索 ====================
    
    def search(
        self,
        query_embedding: List[float],
        limit: int = 5,
        min_similarity: float = 0.0
    ) -> List[Dict]:
        """
        向量检索
        
        Args:
            query_embedding: 查询向量
            limit: 返回结果数量
            min_similarity: 最小相似度阈值
        
        Returns:
            检索结果列表
        """
        session = self.get_session()
        try:
            # 将向量转换为字符串格式
            embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
            
            # 执行向量搜索（余弦距离）
            # 使用字符串格式化构建完整的 SQL
            sql = text(f"""
                SELECT 
                    dc.id,
                    dc.content,
                    dc.page_number,
                    dc.section_title,
                    d.filename,
                    d.id as document_id,
                    1 - (dc.embedding <=> '{embedding_str}'::vector) AS similarity
                FROM document_chunks dc
                JOIN documents d ON dc.document_id = d.id
                WHERE d.status = 'ready'
                ORDER BY dc.embedding <=> '{embedding_str}'::vector
                LIMIT {limit}
            """)
            
            result = session.execute(sql)
            
            results = []
            for row in result:
                similarity = float(row.similarity) if row.similarity else 0.0
                if similarity >= min_similarity:
                    results.append({
                        "id": row.id,
                        "content": row.content,
                        "page_number": row.page_number,
                        "section_title": row.section_title,
                        "filename": row.filename,
                        "document_id": row.document_id,
                        "similarity": round(similarity, 4)
                    })
            
            return results
        finally:
            session.close()
    
    def get_chunk_count(self, document_id: Optional[str] = None) -> int:
        """获取片段数量"""
        session = self.get_session()
        try:
            if document_id:
                return session.query(DocumentChunk).filter(
                    DocumentChunk.document_id == document_id
                ).count()
            return session.query(DocumentChunk).count()
        finally:
            session.close()
    
    def get_document_chunks(self, document_id: str) -> List[Dict]:
        """获取文档的所有片段"""
        session = self.get_session()
        try:
            chunks = session.query(DocumentChunk).filter(
                DocumentChunk.document_id == document_id
            ).order_by(DocumentChunk.chunk_index).all()
            return [
                {
                    "id": c.id,
                    "chunk_index": c.chunk_index,
                    "content": c.content,
                    "page_number": c.page_number,
                    "section_title": c.section_title
                }
                for c in chunks
            ]
        finally:
            session.close()


def get_connection():
    """获取原始 psycopg2 连接（用于会话记忆等）"""
    import psycopg2
    # 从 SQLAlchemy URL 解析参数
    url = settings.DATABASE_URL
    # 格式: postgresql+psycopg2://user:pass@host:port/db
    import re
    match = re.match(r'postgresql\+psycopg2://(.+):(.+)@(.+):(\d+)/(.+)', url)
    if match:
        user, password, host, port, database = match.groups()
        return psycopg2.connect(
            host=host,
            port=int(port),
            database=database,
            user=user,
            password=password
        )
    # 回退：直接解析
    return psycopg2.connect(url.replace('+psycopg2', ''))