/**
 * 文档预览组件 - 支持下载原文
 */

'use client';

import React, { useState, useEffect } from 'react';
import { previewDocument, getDocumentFileUrl, DocumentPreviewResponse } from '@/lib/api';

interface DocumentPreviewProps {
  documentId: string | null;
  filename?: string;
  onClose: () => void;
}

export function DocumentPreview({ documentId, filename, onClose }: DocumentPreviewProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [doc, setDoc] = useState<DocumentPreviewResponse | null>(null);
  const [showRaw, setShowRaw] = useState(false);

  useEffect(() => {
    if (!documentId) return;

    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const result = await previewDocument(documentId);
        setDoc(result);
      } catch (e) {
        setError(e instanceof Error ? e.message : '加载失败');
      } finally {
        setLoading(false);
      }
    };

    load();
  }, [documentId]);

  if (!documentId) return null;

  const fileUrl = getDocumentFileUrl(documentId);
  const isPdf = doc?.file_type === 'pdf';

  return (
    <div className="w-[480px] border-l bg-white flex flex-col h-full flex-shrink-0">
      {/* 头部 */}
      <div className="flex items-center justify-between px-4 py-3 border-b">
        <div className="flex items-center gap-2 min-w-0">
          <svg className="w-4 h-4 text-gray-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          <span className="font-medium text-gray-900 text-sm truncate">
            {doc?.filename || filename || '文档预览'}
          </span>
        </div>
        <button
          onClick={onClose}
          className="p-1 hover:bg-gray-100 rounded text-gray-400 hover:text-gray-600 flex-shrink-0"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* 工具栏 */}
      <div className="flex items-center gap-2 px-4 py-2 border-b bg-gray-50">
        <button
          onClick={() => setShowRaw(false)}
          className={`px-2.5 py-1 text-xs rounded-md transition ${
            !showRaw ? 'bg-white text-gray-900 shadow-sm border border-gray-200' : 'text-gray-500 hover:text-gray-700'
          }`}
        >
          提取文本
        </button>
        {doc?.has_file && (
          <button
            onClick={() => setShowRaw(true)}
            className={`px-2.5 py-1 text-xs rounded-md transition ${
              showRaw ? 'bg-white text-gray-900 shadow-sm border border-gray-200' : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            原始文件
          </button>
        )}
        <div className="flex-1" />
        {doc?.has_file && (
          <a
            href={fileUrl}
            download
            className="inline-flex items-center gap-1 px-2.5 py-1 text-xs text-blue-600 hover:text-blue-700 hover:bg-white rounded-md transition"
          >
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
            </svg>
            下载原文
          </a>
        )}
      </div>

      {/* 内容区 */}
      <div className="flex-1 overflow-auto">
        {loading && (
          <div className="flex items-center justify-center h-32">
            <div className="animate-spin h-6 w-6 border-2 border-gray-300 border-t-gray-600 rounded-full" />
          </div>
        )}

        {error && <div className="text-center text-red-500 text-sm py-8">{error}</div>}

        {doc && !loading && (
          <>
            {showRaw && doc.has_file ? (
              isPdf ? (
                <iframe src={fileUrl} className="w-full h-full border-0" title={doc.filename} />
              ) : (
                <div className="p-6 text-center text-sm text-gray-500">
                  <p className="mb-3">该格式不支持内嵌预览</p>
                  <a
                    href={fileUrl}
                    download
                    className="inline-flex items-center gap-1 px-4 py-2 bg-gray-900 text-white rounded-lg text-sm hover:bg-gray-800"
                  >
                    下载原文件打开
                  </a>
                </div>
              )
            ) : (
              <div className="p-4">
                <div className="text-xs text-gray-500 flex gap-3 mb-3">
                  <span>{doc.file_type.toUpperCase()}</span>
                  <span>{doc.pages.length} 个片段</span>
                  {doc.has_file && <span className="text-green-600">原文已保存</span>}
                </div>
                <pre className="whitespace-pre-wrap text-xs text-gray-700 bg-gray-50 p-3 rounded-lg leading-relaxed">
                  {doc.content}
                </pre>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}