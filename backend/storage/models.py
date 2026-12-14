"""
数据库模型定义
"""

from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import declarative_base, relationship
from pgvector.sqlalchemy import Vector

Base = declarative_base()

# 向量维度（与 Qwen3-Embedding-0.6B 模型一致）
EMBEDDING_DIM = 1024


class Document(Base):
    """文档表"""
    __tablename__ = "documents"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    filename = Column(String(255), nullable=False)
    file_type = Column(String(50))  # pdf, docx, txt, md
    file_size = Column(Integer)  # bytes
    status = Column(String(20), default="processing")  # processing, ready, failed
    doc_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关联
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    """文档片段表"""
    __tablename__ = "document_chunks"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)  # 片段序号
    content = Column(Text, nullable=False)  # 片段内容
    embedding = Column(Vector(EMBEDDING_DIM))  # 向量
    
    # 引用定位信息
    page_number = Column(Integer, nullable=True)  # 页码
    section_title = Column(String(255), nullable=True)  # 章节标题
    start_char = Column(Integer, nullable=True)  # 原文起始位置
    end_char = Column(Integer, nullable=True)  # 原文结束位置
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关联
    document = relationship("Document", back_populates="chunks")


def create_tables(engine):
    """创建数据库表"""
    Base.metadata.create_all(engine)