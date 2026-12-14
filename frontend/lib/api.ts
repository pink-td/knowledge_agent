/**
 * API 封装模块
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// ==================== 类型定义 ====================

export interface SourceInfo {
  content: string;
  source: string;
  page: number | null;
  similarity: number;
  document_id?: string;
}

export interface ThinkingStep {
  type: string;
  content: string;
  tool_name?: string;
  tool_args?: Record<string, unknown>;
  tool_result?: Record<string, unknown>;
}

export interface QueryResponse {
  answer: string;
  sources: SourceInfo[];
  has_sources: boolean;
  thinking_steps: ThinkingStep[];
}

export interface DocumentInfo {
  id: string;
  filename: string;
  file_type: string;
  file_size: number;
  status: string;
  created_at: string | null;
  chunk_count: number;
  has_file?: boolean;
}

export interface DocumentListResponse {
  documents: DocumentInfo[];
  total: number;
}

export interface UploadResponse {
  success: boolean;
  document_id?: string;
  filename: string;
  chunks_count: number;
  error?: string;
  task_id?: string;
  status?: string;
}

export interface TaskStatus {
  task_id: string;
  status: 'queued' | 'processing' | 'ready' | 'failed';
  progress: number;
  message: string;
  filename: string;
  chunks_count: number;
  document_id?: string;
  error?: string;
}

export interface DocumentPreviewResponse {
  id: string;
  filename: string;
  file_type: string;
  content: string;
  pages: Array<{
    id: string;
    chunk_index: number;
    content: string;
    page_number: number | null;
    section_title: string | null;
  }>;
  has_file?: boolean;
}

/** 原始文件下载地址 */
export function getDocumentFileUrl(id: string): string {
  return `${API_BASE}/documents/${id}/file`;
}

// ==================== 问答 ====================

export async function sendMessage(query: string, conversationId?: string): Promise<QueryResponse> {
  const res = await fetch(`${API_BASE}/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, conversation_id: conversationId }),
  });

  if (!res.ok) {
    throw new Error(`请求失败: ${res.status}`);
  }

  return res.json();
}

/**
 * 流式问答（SSE）
 * 实时回调思考步骤
 */
export async function streamMessage(
  query: string,
  handlers: {
    onThinking?: (step: ThinkingStep) => void;
    onSources?: (sources: SourceInfo[]) => void;
    onAnswer?: (answer: string) => void;
    onDone?: () => void;
    onError?: (message: string) => void;
  },
  conversationId?: string
): Promise<void> {
  const res = await fetch(`${API_BASE}/query/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, conversation_id: conversationId }),
  });

  if (!res.ok || !res.body) {
    throw new Error(`请求失败: ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    const parts = buffer.split('\n\n');
    buffer = parts.pop() || '';

    for (const part of parts) {
      const line = part.trim();
      if (!line.startsWith('data:')) continue;

      const jsonStr = line.slice(5).trim();
      if (!jsonStr) continue;

      try {
        const event = JSON.parse(jsonStr);
        switch (event.type) {
          case 'thinking':
            handlers.onThinking?.(event.step);
            break;
          case 'sources':
            handlers.onSources?.(event.sources || []);
            break;
          case 'answer':
            handlers.onAnswer?.(event.content || '');
            break;
          case 'error':
            handlers.onError?.(event.message || '处理失败');
            break;
          case 'done':
            handlers.onDone?.();
            break;
        }
      } catch {
        // 忽略解析失败的分片
      }
    }
  }
}

// ==================== 文档 ====================

/**
 * 上传文档（带进度回调）
 */
export function uploadDocumentWithProgress(
  file: File,
  onProgress?: (percent: number) => void
): Promise<UploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const formData = new FormData();
    formData.append('file', file);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText));
        } catch {
          reject(new Error('响应解析失败'));
        }
      } else {
        reject(new Error(`上传失败: ${xhr.status}`));
      }
    };

    xhr.onerror = () => reject(new Error('网络错误'));
    xhr.ontimeout = () => reject(new Error('上传超时'));

    xhr.open('POST', `${API_BASE}/documents/upload`);
    xhr.send(formData);
  });
}

/**
 * 查询上传任务状态
 */
export async function getTaskStatus(taskId: string): Promise<TaskStatus> {
  const res = await fetch(`${API_BASE}/documents/task/${taskId}`);
  if (!res.ok) {
    throw new Error(`查询失败: ${res.status}`);
  }
  return res.json();
}

export async function uploadDocument(file: File): Promise<UploadResponse> {
  return uploadDocumentWithProgress(file);
}

export async function listDocuments(): Promise<DocumentListResponse> {
  const res = await fetch(`${API_BASE}/documents/list`);
  if (!res.ok) {
    throw new Error(`获取列表失败: ${res.status}`);
  }
  return res.json();
}

export async function deleteDocument(id: string): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API_BASE}/documents/${id}`, {
    method: 'DELETE',
  });
  if (!res.ok) {
    throw new Error(`删除失败: ${res.status}`);
  }
  return res.json();
}

export async function previewDocument(id: string): Promise<DocumentPreviewResponse> {
  const res = await fetch(`${API_BASE}/documents/${id}/preview`);
  if (!res.ok) {
    throw new Error(`预览失败: ${res.status}`);
  }
  return res.json();
}