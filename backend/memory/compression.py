"""
上下文管理模块
自动压缩超过阈值的上下文
"""

import json
import logging
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# 估算系数：中文约 0.5 字/token，英文约 0.25 词/token
# 综合估算：字符数 / 2 ≈ token 数
CHARS_PER_TOKEN = 2


@dataclass
class CompressionResult:
    """压缩结果"""
    original_messages: int
    original_tokens: int
    compressed_messages: int
    compressed_tokens: int
    summary: Optional[str] = None
    ratio: float = 1.0


def estimate_tokens(messages: List[Dict]) -> int:
    """估算消息列表的 token 数"""
    total_chars = 0
    for msg in messages:
        content = msg.get("content", "")
        total_chars += len(content)
        # tool_calls 和 tool_call_id 也占 token
        if msg.get("tool_calls"):
            total_chars += len(json.dumps(msg.get("tool_calls", []), ensure_ascii=False))
    return max(1, total_chars // CHARS_PER_TOKEN)


def compress_context(
    messages: List[Dict],
    max_tokens: int = 4000,
    threshold_ratio: float = 0.8,
    llm_client=None
) -> Tuple[List[Dict], CompressionResult]:
    """
    压缩上下文
    
    Args:
        messages: 当前上下文消息列表
        max_tokens: 最大 token 数
        threshold_ratio: 触发压缩的阈值比例
        llm_client: LLM 客户端（用于生成摘要）
    
    Returns:
        (压缩后的消息列表, 压缩结果)
    """
    original_tokens = estimate_tokens(messages)
    threshold = int(max_tokens * threshold_ratio)
    
    result = CompressionResult(
        original_messages=len(messages),
        original_tokens=original_tokens,
        compressed_messages=len(messages),
        compressed_tokens=original_tokens,
    )
    
    # 不需要压缩
    if original_tokens < threshold:
        return messages, result
    
    logger.info(f"上下文超过阈值 ({original_tokens} > {threshold})，开始压缩")
    
    # 保留最近 2 轮（user + assistant 成对）
    keep_recent = 4  # 2 轮 = 4 条消息
    if len(messages) <= keep_recent:
        return messages, result
    
    # 分割：要压缩的历史 vs 要保留的最近消息
    to_compress = messages[:-keep_recent]
    recent = messages[-keep_recent:]
    
    # 生成历史摘要
    summary = _generate_summary(to_compress, llm_client)
    
    if summary:
        # 用一条系统消息替换历史
        compressed = [
            {"role": "system", "content": f"【历史对话摘要】\n{summary}"}
        ] + recent
        
        compressed_tokens = estimate_tokens(compressed)
        result.compressed_messages = len(compressed)
        result.compressed_tokens = compressed_tokens
        result.summary = summary
        result.ratio = compressed_tokens / original_tokens
        
        logger.info(
            f"压缩完成: {original_tokens} → {compressed_tokens} tokens "
            f"(保留 {result.ratio:.1%})"
        )
        
        return compressed, result
    
    # 压缩失败，保留最近消息
    result.compressed_messages = keep_recent
    result.compressed_tokens = estimate_tokens(recent)
    result.ratio = result.compressed_tokens / original_tokens
    
    return recent, result


def _generate_summary(messages: List[Dict], llm_client) -> Optional[str]:
    """
    让 LLM 生成历史对话摘要
    
    保留关键信息：
    - 用户的主要问题/意图
    - 讨论的关键话题
    - 重要的结论/结果
    """
    if not messages or not llm_client:
        return None
    
    # 构建摘要请求
    history_text = _messages_to_text(messages)
    
    prompt = f"""请将以下历史对话压缩成一段简洁的摘要（200字以内），保留：
1. 用户的主要问题和意图
2. 讨论的关键话题
3. 重要的结论或结果

历史对话：
{history_text}

摘要："""

    try:
        from agent.llm_client import LLMClient
        client = llm_client or LLMClient()
        
        response = client.chat(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        
        if response and response.content:
            return response.content.strip()
        
    except Exception as e:
        logger.error(f"生成摘要失败: {e}")
    
    return None


def _messages_to_text(messages: List[Dict]) -> str:
    """将消息列表转为文本"""
    lines = []
    for msg in messages:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        
        # 简化显示
        if role == "tool":
            lines.append(f"[工具返回] {content[:200]}...")
        elif role == "system":
            continue  # 跳过系统消息
        else:
            lines.append(f"[{role}] {content}")
    
    return "\n".join(lines)


def get_context_stats(messages: List[Dict]) -> Dict:
    """获取上下文统计信息"""
    tokens = estimate_tokens(messages)
    return {
        "message_count": len(messages),
        "estimated_tokens": tokens,
        "by_role": {
            role: sum(1 for m in messages if m.get("role") == role)
            for role in ["user", "assistant", "tool", "system"]
        }
    }