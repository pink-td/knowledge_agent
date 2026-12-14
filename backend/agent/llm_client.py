"""
LLM 客户端模块
支持 OpenAI 兼容协议
"""

import json
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
import logging

from openai import OpenAI

from config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    """工具调用"""
    id: str
    name: str
    arguments: Dict[str, Any]
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.name,
                "arguments": json.dumps(self.arguments)
            }
        }


@dataclass
class LLMResponse:
    """LLM 响应"""
    content: str
    tool_calls: List[ToolCall] = field(default_factory=list)
    finish_reason: str = "stop"
    
    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


class LLMClient:
    """OpenAI 兼容的 LLM 客户端"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None
    ):
        """
        初始化客户端
        
        Args:
            api_key: API Key
            base_url: API Base URL
            model: 模型名称
        """
        self.api_key = api_key or settings.LLM_API_KEY
        self.base_url = base_url or settings.LLM_BASE_URL
        self.model = model or settings.LLM_MODEL
        
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )
        
        logger.info(f"LLM 客户端初始化: model={self.model}, base_url={self.base_url}")
    
    def chat(
        self,
        messages: List[Dict],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.3,
        max_tokens: Optional[int] = None
    ) -> LLMResponse:
        """
        发送聊天请求
        
        Args:
            messages: 消息列表
            tools: 工具列表
            temperature: 温度参数
            max_tokens: 最大 token 数
        
        Returns:
            LLM 响应
        """
        try:
            kwargs = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
            }
            
            if max_tokens:
                kwargs["max_tokens"] = max_tokens
            
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"
            
            response = self.client.chat.completions.create(**kwargs)
            
            message = response.choices[0].message
            
            # 解析工具调用
            tool_calls = []
            if message.tool_calls:
                for tc in message.tool_calls:
                    tool_calls.append(ToolCall(
                        id=tc.id,
                        name=tc.function.name,
                        arguments=json.loads(tc.function.arguments)
                    ))
            
            return LLMResponse(
                content=message.content or "",
                tool_calls=tool_calls,
                finish_reason=response.choices[0].finish_reason
            )
            
        except Exception as e:
            logger.error(f"LLM 请求失败: {e}")
            raise
    
    def chat_with_tools(
        self,
        system_prompt: str,
        user_message: str,
        tools: List[Dict],
        temperature: float = 0.3
    ) -> LLMResponse:
        """
        带工具的聊天请求
        
        Args:
            system_prompt: 系统提示词
            user_message: 用户消息
            tools: 工具列表
            temperature: 温度参数
        
        Returns:
            LLM 响应
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
        
        return self.chat(messages=messages, tools=tools, temperature=temperature)