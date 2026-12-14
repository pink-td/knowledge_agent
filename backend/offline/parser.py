"""
文档解析模块
支持 PDF、Word、TXT、Markdown 格式
"""

from pathlib import Path
from typing import Dict, List, Optional
import logging
import re

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """清理文本，移除不可见字符"""
    if not text:
        return ""
    # 移除 NUL 字符和其他控制字符（保留换行和制表符）
    text = text.replace('\x00', '')  # NUL
    text = re.sub(r'[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    # 移除多余的空白
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', text)  # 零宽字符
    return text.strip()


class DocumentParser:
    """文档解析器"""
    
    SUPPORTED_EXTENSIONS = [".pdf", ".docx", ".txt", ".md"]
    # 注意: .doc 是旧版 Word 二进制格式，python-docx 不支持
    # 请将 .doc 转换为 .docx 后上传
    
    def parse(self, file_path: Path) -> Dict:
        """
        解析文档
        
        Args:
            file_path: 文档路径
        
        Returns:
            解析结果，包含页面列表和元数据
        """
        suffix = file_path.suffix.lower()
        
        # 检查 .doc 格式（不支持）
        if suffix == ".doc":
            raise ValueError(
                f"不支持旧版 Word 格式 (.doc)。请将文档转换为 .docx 格式后上传。\n"
                f"转换方法：用 Microsoft Word 或 LibreOffice 打开后另存为 .docx"
            )
        
        if suffix not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(f"不支持的文件类型: {suffix}，支持的类型: {self.SUPPORTED_EXTENSIONS}")
        
        if suffix == ".pdf":
            return self._parse_pdf(file_path)
        elif suffix == ".docx":
            return self._parse_word(file_path)
        elif suffix in [".txt", ".md"]:
            return self._parse_text(file_path)
        else:
            raise ValueError(f"未实现的解析器: {suffix}")
    
    def _parse_pdf(self, file_path: Path) -> Dict:
        """解析 PDF 文件"""
        try:
            import pypdf
        except ImportError:
            raise ImportError("请安装 pypdf: pip install pypdf")
        
        pages = []
        total_pages = 0
        
        try:
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                total_pages = len(reader.pages)
                
                for i, page in enumerate(reader.pages):
                    try:
                        text = page.extract_text()
                        # 清理文本
                        text = clean_text(text)
                        if text:
                            pages.append({
                                "page_number": i + 1,
                                "content": text,
                                "section_title": None
                            })
                    except Exception as e:
                        logger.warning(f"PDF 第 {i+1} 页解析失败: {e}")
                        continue
        except Exception as e:
            logger.error(f"PDF 解析失败: {e}")
            raise
        
        logger.info(f"PDF 解析完成: {file_path.name}, 共 {len(pages)} 页有内容")
        
        return {
            "pages": pages,
            "total_pages": total_pages,
            "file_type": "pdf"
        }
    
    def _parse_word(self, file_path: Path) -> Dict:
        """解析 Word 文件"""
        try:
            from docx import Document
        except ImportError:
            raise ImportError("请安装 python-docx: pip install python-docx")
        
        doc = Document(str(file_path))
        
        pages = []
        current_section = None
        content_buffer = []
        page_number = 1
        
        # 解析段落
        for para in doc.paragraphs:
            text = clean_text(para.text)
            if not text:
                continue
            
            # 简单的章节识别（根据样式）
            if para.style.name.startswith("Heading"):
                if content_buffer:
                    pages.append({
                        "page_number": page_number,
                        "content": "\n".join(content_buffer),
                        "section_title": current_section
                    })
                    page_number += 1
                    content_buffer = []
                
                current_section = text
            else:
                content_buffer.append(text)
        
        # 解析表格
        for table in doc.tables:
            table_text = self._extract_table_text(table)
            if table_text:
                content_buffer.append(table_text)
        
        if content_buffer:
            pages.append({
                "page_number": page_number,
                "content": "\n".join(content_buffer),
                "section_title": current_section
            })
        
        # 如果完全没有内容，记录警告
        if not pages:
            logger.warning(f"Word 文档解析结果为空: {file_path.name}")
            # 返回空结果，而不是报错
            pages = [{
                "page_number": 1,
                "content": "",
                "section_title": None
            }]
        
        logger.info(f"Word 解析完成: {file_path.name}, 共 {len(pages)} 段")
        
        return {
            "pages": pages,
            "total_pages": len(pages),
            "file_type": "docx"
        }
    
    def _extract_table_text(self, table) -> str:
        """提取表格文本"""
        rows = []
        for row in table.rows:
            cells = []
            for cell in row.cells:
                cell_text = clean_text(cell.text).strip()
                if cell_text:
                    cells.append(cell_text)
            if cells:
                rows.append(" | ".join(cells))
        
        if rows:
            return "\n".join(rows)
        return ""
                        "content": "\n".join(content_buffer),
                        "section_title": current_section
                    })
                    page_number += 1
                    content_buffer = []
                
                current_section = text
            else:
                content_buffer.append(text)
        
        if content_buffer:
            pages.append({
                "page_number": page_number,
                "content": "\n".join(content_buffer),
                "section_title": current_section
            })
        
        logger.info(f"Word 解析完成: {file_path.name}, 共 {len(pages)} 段")
        
        return {
            "pages": pages,
            "total_pages": len(pages),
            "file_type": "docx"
        }
    
    def _parse_text(self, file_path: Path) -> Dict:
        """解析纯文本文件"""
        # 尝试多种编码
        encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'latin-1']
        content = None
        
        for encoding in encodings:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    content = f.read()
                break
            except UnicodeDecodeError:
                continue
        
        if content is None:
            # 使用二进制模式读取并清理
            with open(file_path, "rb") as f:
                raw = f.read()
            content = raw.decode('utf-8', errors='ignore')
        
        content = clean_text(content)
        
        # 按段落分割
        paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
        
        pages = []
        for i, para in enumerate(paragraphs):
            if para:
                pages.append({
                    "page_number": i + 1,
                    "content": para,
                    "section_title": None
                })
        
        if not pages:
            pages = [{
                "page_number": 1,
                "content": content,
                "section_title": None
            }]
        
        logger.info(f"文本解析完成: {file_path.name}, 共 {len(pages)} 段")
        
        return {
            "pages": pages,
            "total_pages": len(pages),
            "file_type": file_path.suffix.lower().replace(".", "")
        }