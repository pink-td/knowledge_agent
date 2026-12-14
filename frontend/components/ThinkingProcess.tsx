/**
 * 思考过程展示组件
 * live=true 时自动展开并显示动态状态
 */

'use client';

import React, { useState, useEffect } from 'react';
import { ThinkingStep } from '@/lib/api';

interface ThinkingProcessProps {
  steps: ThinkingStep[];
  live?: boolean;
}

export function ThinkingProcess({ steps, live = false }: ThinkingProcessProps) {
  const [expanded, setExpanded] = useState(false);

  // 实时模式下自动展开
  useEffect(() => {
    if (live) setExpanded(true);
  }, [live]);

  if (!steps || steps.length === 0) {
    if (live) {
      return (
        <div className="mb-2 flex items-center gap-2 text-xs text-gray-400">
          <div className="animate-spin h-3 w-3 border-2 border-gray-300 border-t-gray-600 rounded-full" />
          正在理解问题...
        </div>
      );
    }
    return null;
  }

  const icon = (type: string) => {
    switch (type) {
      case 'tool_call':
        return (
          <svg className="w-3.5 h-3.5 text-blue-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
        );
      case 'tool_result':
        return (
          <svg className="w-3.5 h-3.5 text-green-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
      case 'reasoning':
        return (
          <svg className="w-3.5 h-3.5 text-purple-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
          </svg>
        );
      default:
        return (
          <svg className="w-3.5 h-3.5 text-gray-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
    }
  };

  const label = (step: ThinkingStep) => {
    if (step.type === 'tool_call' && step.tool_name) {
      if (step.tool_name === 'search_knowledge_base') {
        const q = (step.tool_args as Record<string, unknown> | undefined)?.query;
        return `检索知识库：${q || ''}`;
      }
      return `调用工具：${step.tool_name}`;
    }
    if (step.type === 'tool_result') {
      const count = (step.tool_result as Record<string, unknown> | undefined)?.result_count;
      if (typeof count === 'number') {
        return count > 0 ? `找到 ${count} 条相关内容` : '未找到相关内容';
      }
      return step.content;
    }
    return step.content;
  };

  return (
    <div className="mb-2">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-600 transition py-0.5"
      >
        <svg
          className={`w-3 h-3 transition-transform ${expanded ? 'rotate-90' : ''}`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
        </svg>
        <span>{live ? '思考中' : '思考过程'}</span>
        <span className="text-gray-300">({steps.length})</span>
      </button>

      {expanded && (
        <div className="mt-1.5 pl-3 border-l-2 border-gray-100 space-y-1.5">
          {steps.map((step, i) => (
            <div key={i} className="flex items-start gap-1.5 text-xs text-gray-500">
              {icon(step.type)}
              <span className="leading-5">{label(step)}</span>
            </div>
          ))}
          {live && (
            <div className="flex items-center gap-1.5 text-xs text-gray-400">
              <div className="animate-spin h-3 w-3 border-2 border-gray-300 border-t-gray-500 rounded-full" />
              <span>处理中...</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}