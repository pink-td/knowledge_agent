/**
 * 聊天 Hook - 支持流式思考过程
 */

import { useCallback } from 'react';
import { useChatStore } from '@/stores/chatStore';
import { streamMessage } from '@/lib/api';

export function useChat() {
  const {
    getMessages,
    addMessage,
    addMessageToConversation,
    setError,
    clearCurrentConversation,
    createConversation,
    startStreaming,
    addStreamStep,
    setStreamSources,
    setStreamAnswer,
    endStreaming,
    loading,
    error,
    currentConversationId,
    streaming,
  } = useChatStore();

  const send = useCallback(async (content: string) => {
    if (!content.trim() || loading) return;

    let convId = currentConversationId;
    if (!convId) {
      convId = createConversation();
    }

    // 添加用户消息到指定会话
    addMessageToConversation(convId, { role: 'user', content: content.trim() });

    // 开始流式
    startStreaming();

    let finalAnswer = '';
    let finalSources: any[] = [];
    let finalSteps: any[] = [];
    let errored = false;

    try {
      // 传递 conversationId 给后端，启用服务端记忆
      await streamMessage(content.trim(), {
        onThinking: (step) => {
          finalSteps = [...finalSteps, step];
          addStreamStep(step);
        },
        onSources: (sources) => {
          finalSources = sources;
          setStreamSources(sources);
        },
        onAnswer: (answer) => {
          finalAnswer = answer;
          setStreamAnswer(answer);
        },
        onError: (message) => {
          errored = true;
          setError(message);
          finalAnswer = `抱歉，处理您的请求时出错了：${message}`;
        },
        onDone: () => {},
      }, convId);  // <-- 传递 convId

      // 提交最终消息到指定会话（使用请求开始时的 convId）
      addMessageToConversation(convId, {
        role: 'assistant',
        content: finalAnswer || '（未生成内容）',
        sources: finalSources,
        thinkingSteps: finalSteps,
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : '发送失败';
      setError(message);
      addMessageToConversation(convId, {
        role: 'assistant',
        content: `抱歉，处理您的请求时出错了：${message}`,
      });
    } finally {
      endStreaming();
    }
  }, [
    loading,
    currentConversationId,
    addMessage,
    addMessageToConversation,
    setError,
    createConversation,
    startStreaming,
    addStreamStep,
    setStreamSources,
    setStreamAnswer,
    endStreaming,
  ]);

  return {
    messages: getMessages(),
    loading,
    error,
    streaming,
    send,
    clearMessages: clearCurrentConversation,
    hasConversation: !!currentConversationId,
  };
}