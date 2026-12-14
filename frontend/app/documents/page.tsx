/**
 * 文档管理页面
 */

'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { Sidebar } from '@/components/Sidebar';
import { DocumentUploader } from '@/components/DocumentUploader';
import { listDocuments, deleteDocument } from '@/lib/api';
import { DocumentInfo } from '@/lib/api';

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [loading, setLoading] = useState(true);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    try {
      const result = await listDocuments();
      setDocuments(result.documents);
    } catch (err) {
      console.error('加载文档列表失败:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const handleDelete = async (id: string, filename: string) => {
    if (!confirm(`确定要删除 "${filename}" 吗？`)) return;

    try {
      const result = await deleteDocument(id);
      if (result.success) {
        loadDocuments();
      } else {
        alert(`删除失败: ${result.message}`);
      }
    } catch (err) {
      alert(`删除出错: ${err}`);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  const getFileIcon = (type: string) => {
    const icons: Record<string, string> = {
      pdf: '📕',
      docx: '📘',
      doc: '📘',
      txt: '📄',
      md: '📝',
    };
    return icons[type] || '📄';
  };

  return (
    <div className="flex h-screen bg-white">
      {/* 侧边栏 */}
      <Sidebar />

      {/* 主内容区 */}
      <div className="flex-1 flex flex-col">
        {/* 标题栏 */}
        <header className="border-b px-6 py-3 bg-white">
          <h1 className="text-lg font-semibold text-gray-900">文档管理</h1>
          <p className="text-xs text-gray-500">上传和管理知识库文档</p>
        </header>

        {/* 内容区 */}
        <div className="flex-1 overflow-auto p-6 bg-white">
          <div className="max-w-4xl mx-auto">
            {/* 上传区域 */}
            <div className="mb-8">
              <h2 className="text-sm font-medium text-gray-700 mb-4">上传文档</h2>
              <DocumentUploader onUploadSuccess={loadDocuments} />
            </div>

            {/* 文档列表 */}
            <div>
              <h2 className="text-sm font-medium text-gray-700 mb-4">
                已上传文档 ({documents.length})
              </h2>

              {loading ? (
                <div className="text-center text-gray-400 py-8">加载中...</div>
              ) : documents.length === 0 ? (
                <div className="text-center text-gray-400 py-12 bg-gray-50 rounded-xl">
                  <svg className="w-12 h-12 mx-auto text-gray-300 mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                  <p>暂无文档，请上传</p>
                </div>
              ) : (
                <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
                  <table className="w-full">
                    <thead className="bg-gray-50 border-b border-gray-200">
                      <tr>
                        <th className="text-left px-4 py-3 text-xs font-medium text-gray-500 uppercase">
                          文件名
                        </th>
                        <th className="text-left px-4 py-3 text-xs font-medium text-gray-500 uppercase">
                          大小
                        </th>
                        <th className="text-left px-4 py-3 text-xs font-medium text-gray-500 uppercase">
                          片段数
                        </th>
                        <th className="text-left px-4 py-3 text-xs font-medium text-gray-500 uppercase">
                          状态
                        </th>
                        <th className="text-right px-4 py-3 text-xs font-medium text-gray-500 uppercase">
                          操作
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {documents.map((doc) => (
                        <tr key={doc.id} className="hover:bg-gray-50 transition">
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2">
                              <span className="text-base">{getFileIcon(doc.file_type)}</span>
                              <span className="font-medium text-gray-900">{doc.filename}</span>
                            </div>
                          </td>
                          <td className="px-4 py-3 text-gray-500 text-sm">
                            {formatFileSize(doc.file_size)}
                          </td>
                          <td className="px-4 py-3 text-gray-500 text-sm">{doc.chunk_count}</td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-block px-2 py-1 rounded-full text-xs font-medium ${
                                doc.status === 'ready'
                                  ? 'bg-green-100 text-green-700'
                                  : doc.status === 'processing'
                                  ? 'bg-yellow-100 text-yellow-700'
                                  : 'bg-red-100 text-red-700'
                              }`}
                            >
                              {doc.status === 'ready' ? '就绪' : doc.status === 'processing' ? '处理中' : '失败'}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button
                              onClick={() => handleDelete(doc.id, doc.filename)}
                              className="text-red-500 hover:text-red-700 text-sm font-medium"
                            >
                              删除
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}