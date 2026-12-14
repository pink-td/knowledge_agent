/**
 * 聊天消息组件
 */

'use client';

import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { ThinkingProcess } from './ThinkingProcess';
import { SourceInfo, getDocumentFileUrl } from '@/lib/api';

interface ChatMessageProps {
  message: {
    role: 'user' | 'assistant';
    content: string;
    sources?: SourceInfo[];
    thinkingSteps?: {
      type: string;
      content: string;
      tool_name?: string;
      tool_args?: Record<string, unknown>;
      tool_result?: Record<string, unknown>;
    }[];
  };
  onPreviewDocument?: (documentId: string, filename: string) => void;
}

export function ChatMessage({ message, onPreviewDocument }: ChatMessageProps) {
  const isUser = message.role === 'user';

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div className={`max-w-[85%] ${isUser ? 'order-2' : 'order-1'}`}>
        {/* 用户消息 */}
        {isUser ? (
          <div className="bg-gray-100 rounded-2xl px-4 py-3 text-gray-900">
            {message.content}
          </div>
        ) : (
          <div className="bg-white">
            {/* 思考过程 */}
            {message.thinkingSteps && message.thinkingSteps.length > 0 && (
              <ThinkingProcess steps={message.thinkingSteps} />
            )}

            {/* 消息内容 */}
            <div className="markdown-content text-gray-900">
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>

            {/* 引用来源 */}
            {message.sources && message.sources.length > 0 && (
              <div className="mt-3 pt-3 border-t border-gray-100">
                <div className="text-xs text-gray-500 mb-2 flex items-center gap-1">
                  <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
                  </svg>
                  参考来源
                </div>
                <div className="flex flex-wrap gap-2">
                  {message.sources.map((src, i) => (
                    <SourceCard 
                      key={i} 
                      source={src} 
                      onPreview={onPreviewDocument}
                    />
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function SourceCard({ 
  source, 
  onPreview 
}: { 
  source: SourceInfo;
  onPreview?: (documentId: string, filename: string) => void;
}) {
  const [showDetail, setShowDetail] = useState(false);

  const handlePreview = () => {
    if (source.document_id && onPreview) {
      onPreview(source.document_id, source.source);
    } else {
      setShowDetail(true);
    }
  };

  return (
    <>
      <button
        onClick={handlePreview}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gray-50 hover:bg-gray-100 rounded-full text-xs text-gray-600 transition border border-gray-200"
      >
        <svg className="w-3.5 h-3.5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        <span className="font-medium">{source.source}</span>
        {source.page && (
          <span className="text-gray-400">P.{source.page}</span>
        )}
      </button>

      {/* 详情弹窗（当没有 document_id 时使用） */}
      {showDetail && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={() => setShowDetail(false)}>
          <div className="bg-white rounded-xl p-6 max-w-2xl max-h-[80vh] overflow-auto mx-4" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-semibold text-lg text-gray-900">{source.source}</h3>
              <button onClick={() => setShowDetail(false)} className="text-gray-400 hover:text-gray-600">
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            
            <div className="space-y-3 text-sm">
              <div className="flex gap-4 text-gray-500">
                {source.page && <span>页码: {source.page}</span>}
                <span>相似度: {(source.similarity * 100).toFixed(1)}%</span>
              </div>
              
              <div className="bg-gray-50 rounded-lg p-4">
                <div className="text-gray-400 text-xs mb-2">内容片段</div>
                <p className="text-gray-700 leading-relaxed whitespace-pre-wrap">{source.content}</p>
              </div>

              {source.document_id && (
                <div className="pt-1">
                  <a
                    href={getDocumentFileUrl(source.document_id)}
                    download
                    className="inline-flex items-center gap-1.5 text-blue-600 hover:text-blue-700 text-sm"
                  >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                    </svg>
                    下载原文件
                  </a>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}