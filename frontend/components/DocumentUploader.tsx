/**
 * 文档上传组件 - 带进度条、后台处理、不阻塞对话
 */

'use client';

import React, { useCallback, useRef, useState } from 'react';
import { uploadDocumentWithProgress, getTaskStatus, TaskStatus } from '@/lib/api';

interface DocumentUploaderProps {
  onUploadSuccess?: () => void;
}

interface UploadItem {
  id: string;
  filename: string;
  uploadProgress: number;
  status: TaskStatus['status'];
  processProgress: number;
  message: string;
  chunks: number;
  error?: string;
}

export function DocumentUploader({ onUploadSuccess }: DocumentUploaderProps) {
  const [items, setItems] = useState<UploadItem[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const updateItem = (id: string, patch: Partial<UploadItem>) => {
    setItems((prev) => prev.map((it) => (it.id === id ? { ...it, ...patch } : it)));
  };

  const pollTask = useCallback(
    async (id: string, taskId: string) => {
      const startedAt = Date.now();
      let notFoundCount = 0;

      while (Date.now() - startedAt < 60 * 60 * 1000) {
        try {
          const status = await getTaskStatus(taskId);
          notFoundCount = 0;

          updateItem(id, {
            status: status.status,
            processProgress: status.progress,
            message: status.message,
            chunks: status.chunks_count,
            error: status.error,
          });

          if (status.status === 'ready') {
            onUploadSuccess?.();
            return;
          }
          if (status.status === 'failed') return;
        } catch (e) {
          const msg = e instanceof Error ? e.message : '';

          // 任务不存在（服务重启导致内存任务丢失）
          if (msg.includes('404')) {
            notFoundCount += 1;
            if (notFoundCount >= 3) {
              updateItem(id, {
                status: 'failed',
                error: '服务已重启，任务已失效，请重新上传',
              });
              return;
            }
          } else {
            updateItem(id, { status: 'failed', error: msg || '查询状态失败' });
            return;
          }
        }
        await new Promise((r) => setTimeout(r, 1000));
      }

      updateItem(id, { status: 'failed', error: '处理超时（超过 1 小时）' });
    },
    [onUploadSuccess]
  );

  const handleFiles = useCallback(
    async (files: FileList) => {
      const allowed = ['.pdf', '.docx', '.doc', '.txt', '.md'];

      for (const file of Array.from(files)) {
        const ext = '.' + (file.name.split('.').pop() || '').toLowerCase();
        const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

        if (!allowed.includes(ext)) {
          setItems((prev) => [
            {
              id,
              filename: file.name,
              uploadProgress: 0,
              status: 'failed',
              processProgress: 0,
              message: '不支持的类型',
              chunks: 0,
              error: `不支持的文件类型: ${ext}`,
            },
            ...prev,
          ]);
          continue;
        }

        setItems((prev) => [
          {
            id,
            filename: file.name,
            uploadProgress: 0,
            status: 'queued',
            processProgress: 0,
            message: '上传中',
            chunks: 0,
          },
          ...prev,
        ]);

        try {
          const res = await uploadDocumentWithProgress(file, (percent) => {
            updateItem(id, { uploadProgress: percent });
          });

          if (res.success && res.task_id) {
            updateItem(id, {
              uploadProgress: 100,
              status: 'processing',
              processProgress: 1,
              message: '已上传，后台处理中',
            });
            pollTask(id, res.task_id);
          } else {
            updateItem(id, { status: 'failed', error: res.error || '上传失败' });
          }
        } catch (e) {
          updateItem(id, {
            status: 'failed',
            error: e instanceof Error ? e.message : '上传出错',
          });
        }
      }
    },
    [pollTask]
  );

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files);
  };

  const handleSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.length) handleFiles(e.target.files);
    e.target.value = '';
  };

  /** 当前阶段与百分比 */
  const stageOf = (it: UploadItem) => {
    if (it.status === 'failed') return { label: '失败', percent: 100 };
    if (it.status === 'ready') return { label: `完成 · ${it.chunks} 片段`, percent: 100 };
    if (it.status === 'queued' || it.uploadProgress < 100) {
      return { label: `上传中 ${it.uploadProgress}%`, percent: it.uploadProgress };
    }
    return { label: it.message || '处理中', percent: Math.max(1, it.processProgress) };
  };

  return (
    <div className="space-y-3">
      <div
        className={`border-2 border-dashed rounded-xl p-8 text-center transition cursor-pointer ${
          dragOver ? 'border-gray-900 bg-gray-50' : 'border-gray-200 hover:border-gray-300'
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
      >
        <div className="w-12 h-12 mx-auto mb-3 bg-gray-100 rounded-full flex items-center justify-center">
          <svg className="w-6 h-6 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
          </svg>
        </div>
        <div className="text-sm text-gray-700 font-medium mb-1">
          拖拽文件到此处，或点击选择
        </div>
        <div className="text-xs text-gray-400">
          支持 PDF、Word、TXT、Markdown，可多选 · 上传后可立即提问
        </div>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,.doc,.txt,.md"
          multiple
          onChange={handleSelect}
          className="hidden"
        />
      </div>

      {items.length > 0 && (
        <div className="space-y-2">
          {items.map((it) => {
            const stage = stageOf(it);
            return (
              <div key={it.id} className="bg-white border border-gray-200 rounded-lg p-3">
                <div className="flex items-center justify-between mb-2 gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <svg className="w-4 h-4 text-gray-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                    <span className="text-sm text-gray-800 truncate">{it.filename}</span>
                  </div>
                  <span
                    className={`text-xs flex-shrink-0 ${
                      it.status === 'failed'
                        ? 'text-red-500'
                        : it.status === 'ready'
                        ? 'text-green-600'
                        : 'text-gray-500'
                    }`}
                  >
                    {stage.label}
                  </span>
                </div>

                {it.status !== 'failed' && (
                  <div className="w-full h-1.5 bg-gray-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all duration-300 ${
                        it.status === 'ready' ? 'bg-green-500' : 'bg-gray-900'
                      }`}
                      style={{ width: `${stage.percent}%` }}
                    />
                  </div>
                )}

                {it.status === 'failed' && (
                  <div className="text-xs text-red-500 mt-1">{it.error}</div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}