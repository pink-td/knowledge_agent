"""
Agent Loop 模块
ReAct 模式的 Agent 主循环
"""

import json
from typing import List, Dict, Optional, Callable, Any
import logging

from config.settings import settings
from .llm_client import LLMClient, LLMResponse
from .prompts import SYSTEM_PROMPT

logger = logging.getLogger(__name__)


class AgentLoop:
    """
    Agentic RAG Loop
    
    基于 ReAct (Reasoning + Acting) 模式的 Agent 主循环
    """
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        system_prompt: Optional[str] = None,
        max_iterations: int = 5
    ):
        """
        初始化 Agent Loop
        
        Args:
            llm_client: LLM 客户端
            system_prompt: 系统提示词
            max_iterations: 最大迭代次数
        """
        self.llm = llm_client or LLMClient()
        self.system_prompt = system_prompt or SYSTEM_PROMPT
        self.max_iterations = max_iterations
        
        # 注册的工具
        self.tools: Dict[str, Dict] = {}
        
        logger.info(f"Agent Loop 初始化完成, max_iterations={max_iterations}")
    
    def register_tool(
        self,
        name: str,
        function: Callable,
        schema: Dict
    ):
        """
        注册工具
        
        Args:
            name: 工具名称
            function: 工具函数
            schema: 工具 Schema
        """
        self.tools[name] = {
            "function": function,
            "schema": schema
        }
        logger.info(f"工具已注册: {name}")
    
    def get_tool_schemas(self) -> List[Dict]:
        """获取所有工具的 Schema"""
        return [t["schema"] for t in self.tools.values()]
    
    def run(
        self,
        user_query: str,
        context: Optional[List[Dict]] = None
    ) -> Dict:
        """
        执行 Agent Loop
        
        Args:
            user_query: 用户问题
            context: 额外上下文（历史消息等）
        
        Returns:
            执行结果，包含答案和引用
        """
        logger.info(f"开始处理用户问题: {user_query}")
        
        # 初始化消息
        messages = [{"role": "system", "content": self.system_prompt}]
        
        # 添加历史上下文
        if context:
            messages.extend(context)
        
        # 添加用户问题
        messages.append({"role": "user", "content": user_query})
        
        # 存储所有检索结果
        all_sources = []
        # 存储思考过程
        thinking_steps = []
        
        # 开始循环
        for iteration in range(self.max_iterations):
            logger.info(f"迭代 {iteration + 1}/{self.max_iterations}")
            
            # 1. 调用 LLM
            response = self.llm.chat(
                messages=messages,
                tools=self.get_tool_schemas() if self.tools else None,
                temperature=0.3
            )
            
            # 2. 检查是否需要调用工具
            if not response.has_tool_calls:
                # 没有工具调用，返回最终答案
                logger.info("生成最终答案")
                # 添加推理步骤
                if response.content:
                    thinking_steps.append({
                        "type": "reasoning",
                        "content": "生成最终回答"
                    })
                return {
                    "answer": response.content,
                    "sources": all_sources,
                    "iterations": iteration + 1,
                    "thinking_steps": thinking_steps
                }
            
            # 3. 处理工具调用
            messages.append({
                "role": "assistant",
                "content": response.content,
                "tool_calls": [tc.to_dict() for tc in response.tool_calls]
            })
            
            for tool_call in response.tool_calls:
                tool_name = tool_call.name
                tool_args = tool_call.arguments
                
                logger.info(f"调用工具: {tool_name}, 参数: {tool_args}")
                
                # 记录工具调用
                thinking_steps.append({
                    "type": "tool_call",
                    "content": f"调用工具: {tool_name}",
                    "tool_name": tool_name,
                    "tool_args": tool_args
                })
                
                # 执行工具
                try:
                    tool_func = self.tools[tool_name]["function"]
                    tool_result = tool_func(**tool_args)
                    
                    # 检查是否发生错误
                    is_error = tool_result.get("is_error", False)
                    error_msg = tool_result.get("error")
                    
                    # 记录工具结果
                    if is_error:
                        result_summary = {
                            "has_result": False,
                            "error": error_msg
                        }
                        thinking_steps.append({
                            "type": "tool_result",
                            "content": f"检索失败: {error_msg}",
                            "tool_name": tool_name,
                            "tool_result": result_summary
                        })
                        # 错误情况：告知 LLM 检索失败
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": f"检索失败: {error_msg}。请告知用户检索服务暂时不可用，建议稍后重试。"
                        })
                    else:
                        result_summary = {
                            "has_result": tool_result.get("has_result", False),
                            "result_count": len(tool_result.get("results", []))
                        }
                        thinking_steps.append({
                            "type": "tool_result",
                            "content": f"检索到 {result_summary['result_count']} 条结果",
                            "tool_name": tool_name,
                            "tool_result": result_summary
                        })
                    
                    # 提取来源信息
                    if tool_name == "search_knowledge_base" and tool_result.get("has_result"):
                        for src in tool_result.get("results", []):
                            source_info = {
                                "content": src.get("content", ""),
                                "source": src.get("filename", ""),
                                "page": src.get("page_number"),
                                "similarity": src.get("similarity", 0),
                                "document_id": src.get("document_id", "")
                            }
                            all_sources.append(source_info)
                    
                    # 添加工具结果到消息（友好格式）
                    if tool_name == "search_knowledge_base" and tool_result.get("has_result"):
                        # 把检索结果转成友好文本
                        friendly_content = "检索到以下相关内容：\n\n"
                        for i, r in enumerate(tool_result.get("results", [])[:10], 1):
                            page_info = f"第{r.get('page_number')}页" if r.get('page_number') else ""
                            friendly_content += f"【来源 {i}】{r.get('filename', '未知')} {page_info}\n"
                            friendly_content += f"{r.get('content', '')}\n\n"
                        friendly_content += "请基于以上内容回答用户问题。如果以上内容与问题无关，请直接回答。"
                        
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": friendly_content
                        })
                    elif tool_name == "load_document" and tool_result.get("success"):
                        # 文档加载成功，注入完整内容
                        filename = tool_result.get("filename", "未知文档")
                        chunk_count = tool_result.get("chunk_count", 0)
                        content = tool_result.get("content", "")
                        
                        # 记录
                        thinking_steps[-1]["content"] = f"已加载文档《{filename}》，共 {chunk_count} 个片段"
                        
                        # 友好格式（限制长度，避免上下文过长）
                        max_chars = 30000  # 约 15k tokens
                        if len(content) > max_chars:
                            content = content[:max_chars] + "\n\n... (内容过长，已截断)"
                        
                        friendly = f"已加载文档《{filename}》的完整内容（共 {chunk_count} 个片段）：\n\n{content}\n\n请基于以上文档内容回答用户问题。"
                        
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": friendly
                        })
                    else:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps(tool_result, ensure_ascii=False)
                        })
                    
                    logger.info(f"工具结果: has_result={tool_result.get('has_result', False)}")
                    
                except Exception as e:
                    logger.error(f"工具执行失败: {e}")
                    thinking_steps.append({
                        "type": "tool_result",
                        "content": f"工具执行失败: {str(e)}",
                        "tool_name": tool_name,
                        "tool_result": {"error": str(e)}
                    })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps({"error": str(e)}, ensure_ascii=False)
                    })
        
        # 超过最大迭代次数
        logger.warning("达到最大迭代次数")
        return {
            "answer": "抱歉，处理您的请求时遇到了问题，请稍后重试。",
            "sources": all_sources,
            "iterations": self.max_iterations,
            "thinking_steps": thinking_steps
        }
    
    def run_with_events(
        self,
        user_query: str,
        emit,
        context: Optional[List[Dict]] = None
    ) -> Dict:
        """
        执行 Agent Loop，并通过 emit 回调实时推送事件
        
        Args:
            user_query: 用户问题
            emit: 事件回调 emit(dict)
            context: 额外上下文
        """
        logger.info(f"开始处理用户问题: {user_query}")
        
        messages = [{"role": "system", "content": self.system_prompt}]
        if context:
            messages.extend(context)
        messages.append({"role": "user", "content": user_query})
        
        all_sources = []
        thinking_steps = []
        
        emit({"type": "thinking", "step": {"type": "start", "content": "理解问题中"}})
        
        for iteration in range(self.max_iterations):
            logger.info(f"迭代 {iteration + 1}/{self.max_iterations}")
            
            response = self.llm.chat(
                messages=messages,
                tools=self.get_tool_schemas() if self.tools else None,
                temperature=0.3
            )
            
            if not response.has_tool_calls:
                logger.info("生成最终答案")
                emit({"type": "answer", "content": response.content or ""})
                emit({"type": "sources", "sources": all_sources})
                emit({"type": "done"})
                return {
                    "answer": response.content,
                    "sources": all_sources,
                    "iterations": iteration + 1,
                    "thinking_steps": thinking_steps
                }
            
            messages.append({
                "role": "assistant",
                "content": response.content,
                "tool_calls": [tc.to_dict() for tc in response.tool_calls]
            })
            
            for tool_call in response.tool_calls:
                tool_name = tool_call.name
                tool_args = tool_call.arguments
                
                step = {
                    "type": "tool_call",
                    "content": f"调用工具: {tool_name}",
                    "tool_name": tool_name,
                    "tool_args": tool_args
                }
                thinking_steps.append(step)
                emit({"type": "thinking", "step": step})
                
                try:
                    tool_func = self.tools[tool_name]["function"]
                    tool_result = tool_func(**tool_args)
                    
                    # 检查是否发生错误
                    is_error = tool_result.get("is_error", False)
                    error_msg = tool_result.get("error")
                    
                    if is_error:
                        result_step = {
                            "type": "tool_result",
                            "content": f"检索失败: {error_msg}",
                            "tool_name": tool_name,
                            "tool_result": {"error": error_msg}
                        }
                        thinking_steps.append(result_step)
                        emit({"type": "thinking", "step": result_step})
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": f"检索失败: {error_msg}。请告知用户检索服务暂时不可用，建议稍后重试。"
                        })
                    else:
                        result_summary = {
                            "has_result": tool_result.get("has_result", False),
                            "result_count": len(tool_result.get("results", []))
                        }
                        result_step = {
                            "type": "tool_result",
                            "content": f"检索到 {result_summary['result_count']} 条结果",
                            "tool_name": tool_name,
                            "tool_result": result_summary
                        }
                        thinking_steps.append(result_step)
                        emit({"type": "thinking", "step": result_step})
                    
                    if tool_name == "search_knowledge_base" and tool_result.get("has_result"):
                        for src in tool_result.get("results", []):
                            all_sources.append({
                                "content": src.get("content", ""),
                                "source": src.get("filename", ""),
                                "page": src.get("page_number"),
                                "similarity": src.get("similarity", 0),
                                "document_id": src.get("document_id", "")
                            })
                        emit({"type": "sources", "sources": all_sources})
                        
                        # 友好格式
                        friendly = "检索到以下相关内容：\n\n"
                        for i, r in enumerate(tool_result.get("results", [])[:10], 1):
                            page_info = f"第{r.get('page_number')}页" if r.get('page_number') else ""
                            friendly += f"【来源 {i}】{r.get('filename', '未知')} {page_info}\n{r.get('content', '')}\n\n"
                        friendly += "请基于以上内容回答用户问题。如果以上内容与问题无关，请直接回答。"
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": friendly
                        })
                    elif tool_name == "load_document" and tool_result.get("success"):
                        # 文档加载成功
                        filename = tool_result.get("filename", "未知文档")
                        chunk_count = tool_result.get("chunk_count", 0)
                        content = tool_result.get("content", "")
                        
                        # 更新思考步骤
                        result_step["content"] = f"已加载文档《{filename}》，共 {chunk_count} 个片段"
                        
                        # 限制长度
                        max_chars = 30000
                        if len(content) > max_chars:
                            content = content[:max_chars] + "\n\n... (内容过长，已截断)"
                        
                        friendly = f"已加载文档《{filename}》的完整内容（共 {chunk_count} 个片段）：\n\n{content}\n\n请基于以上文档内容回答用户问题。"
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": friendly
                        })
                    else:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps(tool_result, ensure_ascii=False)
                        })
                    
                except Exception as e:
                    logger.error(f"工具执行失败: {e}")
                    err_step = {
                        "type": "tool_result",
                        "content": f"工具执行失败: {str(e)}",
                        "tool_name": tool_name,
                        "tool_result": {"error": str(e)}
                    }
                    thinking_steps.append(err_step)
                    emit({"type": "thinking", "step": err_step})
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps({"error": str(e)}, ensure_ascii=False)
                    })
            
            emit({"type": "thinking", "step": {
                "type": "reasoning",
                "content": "根据检索结果组织答案"
            }})
        
        logger.warning("达到最大迭代次数")
        emit({"type": "answer", "content": "抱歉，处理您的请求时遇到了问题，请稍后重试。"})
        emit({"type": "sources", "sources": all_sources})
        emit({"type": "done"})
        return {
            "answer": "抱歉，处理您的请求时遇到了问题，请稍后重试。",
            "sources": all_sources,
            "iterations": self.max_iterations,
            "thinking_steps": thinking_steps
        }

    def stream(
        self,
        user_query: str,
        context: Optional[List[Dict]] = None
    ):
        """
        流式执行（生成器）
        
        Yields:
            执行过程中的中间状态
        """
        messages = [{"role": "system", "content": self.system_prompt}]
        if context:
            messages.extend(context)
        messages.append({"role": "user", "content": user_query})
        
        all_sources = []
        
        for iteration in range(self.max_iterations):
            yield {"type": "iteration", "data": iteration + 1}
            
            response = self.llm.chat(
                messages=messages,
                tools=self.get_tool_schemas() if self.tools else None
            )
            
            if not response.has_tool_calls:
                yield {"type": "answer", "data": response.content}
                yield {"type": "sources", "data": all_sources}
                return
            
            messages.append({
                "role": "assistant",
                "content": response.content,
                "tool_calls": [tc.to_dict() for tc in response.tool_calls]
            })
            
            for tool_call in response.tool_calls:
                yield {"type": "tool_call", "data": {"name": tool_call.name, "args": tool_call.arguments}}
                
                tool_func = self.tools[tool_call.name]["function"]
                tool_result = tool_func(**tool_call.arguments)
                
                if tool_call.name == "search_knowledge_base" and tool_result.get("has_result"):
                    for src in tool_result.get("results", []):
                        all_sources.append({
                            "content": src.get("content", ""),
                            "source": src.get("filename", ""),
                            "page": src.get("page_number")
                        })
                
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(tool_result, ensure_ascii=False)
                })
                
                yield {"type": "tool_result", "data": tool_result}


def create_agent() -> AgentLoop:
    """
    创建配置好的 Agent 实例
    
    Returns:
        已注册所有工具的 Agent
    """
    from tools.search_kb import TOOL_SCHEMA as SEARCH_SCHEMA, search_knowledge_base
    from tools.load_doc import TOOL_SCHEMA as LOAD_SCHEMA, load_document
    
    agent = AgentLoop(max_iterations=settings.AGENT_MAX_ITERATIONS)
    
    # 注册检索工具
    agent.register_tool(
        name="search_knowledge_base",
        function=search_knowledge_base,
        schema=SEARCH_SCHEMA
    )
    
    # 注册文档加载工具
    agent.register_tool(
        name="load_document",
        function=load_document,
        schema=LOAD_SCHEMA
    )
    
    return agent