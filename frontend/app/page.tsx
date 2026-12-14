/**
 * 主页 - 对话页面（支持流式思考展示）
 */

'use client';

import React, { useRef, useEffect, useState } from 'react';
import { ChatMessage } from '@/components/ChatMessage';
import { ChatInput } from '@/components/ChatInput';
import { Sidebar } from '@/components/Sidebar';
import { DocumentPreview } from '@/components/DocumentPreview';
import { useChat } from '@/hooks/useChat';
import { useChatStore } from '@/stores/chatStore';
import { ThinkingProcess } from '@/components/ThinkingProcess';
import ReactMarkdown from 'react-markdown';

export default function HomePage() {
  const [mounted, setMounted] = useState(false);
  const [previewDocId, setPreviewDocId] = useState<string | null>(null);
  const [previewFilename, setPreviewFilename] = useState<string>('');
  const { messages, loading, streaming, send, clearMessages, hasConversation } = useChat();
  const currentConversation = useChatStore((state) => state.getCurrentConversation());
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    useChatStore.persist.rehydrate();
    setMounted(true);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streaming.steps, streaming.answer]);

  if (!mounted) {
    return (
      <div className="flex h-screen bg-white">
        <div className="w-64 bg-gray-50 border-r" />
        <div className="flex-1 flex items-center justify-center">
          <div className="text-gray-400">加载中...</div>
        </div>
      </div>
    );
  }

  const handlePreviewDocument = (documentId: string, filename: string) => {
    setPreviewDocId(documentId);
    setPreviewFilename(filename);
  };

  return (
    <div className="flex h-screen bg-white">
      <Sidebar />

      <div className="flex-1 flex flex-col min-w-0">
        <header className="border-b px-6 py-3 flex items-center justify-between bg-white">
          <div className="min-w-0">
            <h1 className="text-lg font-semibold text-gray-900 truncate">
              {currentConversation?.title || '新对话'}
            </h1>
            {messages.length > 0 && (
              <p className="text-xs text-gray-500">{messages.length} 条消息</p>
            )}
          </div>
          {hasConversation && messages.length > 0 && (
            <button
              onClick={clearMessages}
              className="text-sm text-gray-400 hover:text-red-500 transition flex-shrink-0"
            >
              清空对话
            </button>
          )}
        </header>

        <div className="flex-1 overflow-auto p-6 bg-white">
          {messages.length === 0 && !streaming.active ? (
            <div className="flex flex-col items-center justify-center h-full text-gray-400">
              <div className="w-16 h-16 bg-gray-100 rounded-full flex items-center justify-center mb-4">
                <svg className="w-8 h-8 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                </svg>
              </div>
              <div className="text-base font-medium mb-1 text-gray-600">开始提问</div>
              <div className="text-sm text-gray-400 text-center max-w-md mb-6">
                我会从知识库中为你查找答案
              </div>
              <div className="flex flex-wrap gap-2 justify-center">
                {['支持哪些文档格式？', '有哪些API接口？', '系统要求是什么？'].map((q) => (
                  <button
                    key={q}
                    onClick={() => send(q)}
                    className="px-4 py-2 bg-gray-50 hover:bg-gray-100 rounded-full text-sm text-gray-600 border border-gray-200 transition"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto">
              {messages.map((msg) => (
                <ChatMessage
                  key={msg.id}
                  message={msg}
                  onPreviewDocument={handlePreviewDocument}
                />
              ))}

              {/* 实时流式气泡 */}
              {streaming.active && (
                <div className="flex justify-start mb-4">
                  <div className="max-w-[85%]">
                    <ThinkingProcess steps={streaming.steps} live />

                    {streaming.answer ? (
                      <div className="markdown-content text-gray-900">
                        <ReactMarkdown>{streaming.answer}</ReactMarkdown>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 text-sm text-gray-400">
                        <div className="animate-spin h-3.5 w-3.5 border-2 border-gray-300 border-t-gray-600 rounded-full" />
                        正在处理...
                      </div>
                    )}

                    {streaming.sources.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-gray-100">
                        <div className="text-xs text-gray-500 mb-2">参考来源</div>
                        <div className="flex flex-wrap gap-2">
                          {streaming.sources.map((s, i) => (
                            <button
                              key={i}
                              onClick={() => s.document_id && handlePreviewDocument(s.document_id, s.source)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gray-50 rounded-full text-xs text-gray-600 border border-gray-200"
                            >
                              {s.source}
                              {s.page ? ` P.${s.page}` : ''}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        <ChatInput onSend={send} disabled={loading} />
      </div>

      {previewDocId && (
        <DocumentPreview
          documentId={previewDocId}
          filename={previewFilename}
          onClose={() => {
            setPreviewDocId(null);
            setPreviewFilename('');
          }}
        />
      )}
    </div>
  );
}