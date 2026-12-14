"""
文档分块模块
按 token 数智能分块，保留位置信息
"""

from typing import List, Dict, Optional
import logging
import re

logger = logging.getLogger(__name__)


class Chunker:
    """文档分块器"""
    
    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        encoding_name: str = "cl100k_base"
    ):
        """
        初始化分块器
        
        Args:
            chunk_size: 每个块的最大 token 数
            chunk_overlap: 块之间的重叠 token 数
            encoding_name: tiktoken 编码名称
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.encoding_name = encoding_name
        self._encoding = None
    
    @property
    def encoding(self):
        """延迟加载 tiktoken 编码"""
        if self._encoding is None:
            try:
                import tiktoken
                self._encoding = tiktoken.get_encoding(self.encoding_name)
            except ImportError:
                logger.warning("tiktoken 未安装，将使用字符数估算")
                self._encoding = None
        return self._encoding
    
    def count_tokens(self, text: str) -> int:
        """计算文本的 token 数"""
        if self.encoding:
            return len(self.encoding.encode(text))
        # 回退到字符数估算（约 4 字符 = 1 token）
        return len(text) // 4
    
    def chunk_document(
        self,
        parsed_doc: Dict,
        filename: str,
        document_id: str
    ) -> List[Dict]:
        """
        对解析后的文档进行分块
        
        Args:
            parsed_doc: 解析后的文档（包含 pages 列表）
            filename: 文件名
            document_id: 文档 ID
        
        Returns:
            分块列表
        """
        chunks = []
        chunk_index = 0
        
        for page in parsed_doc["pages"]:
            page_chunks = self._split_page(
                content=page["content"],
                page_number=page.get("page_number"),
                section_title=page.get("section_title")
            )
            
            for chunk in page_chunks:
                chunk["chunk_index"] = chunk_index
                chunk["document_id"] = document_id
                chunk["filename"] = filename
                chunks.append(chunk)
                chunk_index += 1
        
        logger.info(f"文档分块完成: {filename}, 共 {len(chunks)} 个片段")
        return chunks
    
    def _split_page(
        self,
        content: str,
        page_number: Optional[int] = None,
        section_title: Optional[str] = None
    ) -> List[Dict]:
        """
        分割单个页面内容
        
        Args:
            content: 页面内容
            page_number: 页码
            section_title: 章节标题
        
        Returns:
            分块列表
        """
        chunks = []
        
        # 如果内容很短，直接作为一个块
        if self.count_tokens(content) <= self.chunk_size:
            chunks.append({
                "content": content,
                "page_number": page_number,
                "section_title": section_title,
                "start_char": 0,
                "end_char": len(content)
            })
            return chunks
        
        # 按段落分割
        paragraphs = re.split(r'\n\s*\n', content)
        
        current_chunk = []
        current_tokens = 0
        start_char = 0
        char_pos = 0
        
        for para in paragraphs:
            para_tokens = self.count_tokens(para)
            para_start = content.find(para, char_pos)
            para_end = para_start + len(para)
            char_pos = para_end
            
            # 如果单个段落超过 chunk_size，需要进一步分割
            if para_tokens > self.chunk_size:
                # 先保存当前块
                if current_chunk:
                    chunk_content = "\n\n".join(current_chunk)
                    chunks.append({
                        "content": chunk_content,
                        "page_number": page_number,
                        "section_title": section_title,
                        "start_char": start_char,
                        "end_char": start_char + len(chunk_content)
                    })
                    current_chunk = []
                    current_tokens = 0
                
                # 分割长段落
                sub_chunks = self._split_long_paragraph(para, page_number, section_title, para_start)
                chunks.extend(sub_chunks)
                start_char = para_end
                continue
            
            # 检查是否需要开始新块
            if current_tokens + para_tokens > self.chunk_size and current_chunk:
                chunk_content = "\n\n".join(current_chunk)
                chunks.append({
                    "content": chunk_content,
                    "page_number": page_number,
                    "section_title": section_title,
                    "start_char": start_char,
                    "end_char": start_char + len(chunk_content)
                })
                current_chunk = []
                current_tokens = 0
                start_char = para_start
            
            current_chunk.append(para)
            current_tokens += para_tokens
        
        # 保存最后一个块
        if current_chunk:
            chunk_content = "\n\n".join(current_chunk)
            chunks.append({
                "content": chunk_content,
                "page_number": page_number,
                "section_title": section_title,
                "start_char": start_char,
                "end_char": start_char + len(chunk_content)
            })
        
        return chunks
    
    def _split_long_paragraph(
        self,
        text: str,
        page_number: Optional[int],
        section_title: Optional[str],
        start_offset: int
    ) -> List[Dict]:
        """分割长段落"""
        chunks = []
        
        # 按句子分割
        sentences = re.split(r'(?<=[.!?。！？])\s+', text)
        
        current_chunk = []
        current_tokens = 0
        char_pos = 0
        
        for sent in sentences:
            sent_tokens = self.count_tokens(sent)
            sent_start = text.find(sent, char_pos)
            
            # 如果单个句子都超长，强制按字符分割
            if sent_tokens > self.chunk_size:
                if current_chunk:
                    chunk_content = " ".join(current_chunk)
                    chunks.append({
                        "content": chunk_content,
                        "page_number": page_number,
                        "section_title": section_title,
                        "start_char": start_offset + char_pos - len(chunk_content),
                        "end_char": start_offset + char_pos
                    })
                    current_chunk = []
                    current_tokens = 0
                
                # 强制分割
                for i in range(0, len(sent), self.chunk_size * 4):
                    sub_text = sent[i:i + self.chunk_size * 4]
                    chunks.append({
                        "content": sub_text,
                        "page_number": page_number,
                        "section_title": section_title,
                        "start_char": start_offset + sent_start + i,
                        "end_char": start_offset + sent_start + i + len(sub_text)
                    })
                
                char_pos = sent_start + len(sent)
                continue
            
            if current_tokens + sent_tokens > self.chunk_size and current_chunk:
                chunk_content = " ".join(current_chunk)
                chunks.append({
                    "content": chunk_content,
                    "page_number": page_number,
                    "section_title": section_title,
                    "start_char": start_offset,
                    "end_char": start_offset + len(chunk_content)
                })
                current_chunk = []
                current_tokens = 0
            
            current_chunk.append(sent)
            current_tokens += sent_tokens
            char_pos = sent_start + len(sent)
        
        if current_chunk:
            chunk_content = " ".join(current_chunk)
            chunks.append({
                "content": chunk_content,
                "page_number": page_number,
                "section_title": section_title,
                "start_char": start_offset,
                "end_char": start_offset + len(chunk_content)
            })
        
        return chunks