/**
 * 引用来源卡片组件
 */

'use client';

import React, { useState } from 'react';
import { SourceInfo } from '@/lib/api';

interface SourceCardProps {
  source: SourceInfo;
}

export function SourceCard({ source }: SourceCardProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      className="bg-gray-50 border border-gray-200 rounded-lg p-3 text-sm hover:shadow-md transition cursor-pointer max-w-xs"
      onClick={() => setExpanded(!expanded)}
    >
      {/* 来源头部 */}
      <div className="flex items-center gap-2 mb-1">
        <span className="text-primary-500">📄</span>
        <span className="font-medium text-gray-700 truncate">{source.source}</span>
        {source.page && (
          <span className="text-gray-400 text-xs whitespace-nowrap">
            第 {source.page} 页
          </span>
        )}
      </div>

      {/* 相似度 */}
      <div className="flex items-center gap-1 text-xs text-gray-400">
        <span>相似度</span>
        <div className="w-16 h-1.5 bg-gray-200 rounded-full overflow-hidden">
          <div
            className="h-full bg-primary-500 rounded-full"
            style={{ width: `${Math.min(source.similarity * 100, 100)}%` }}
          />
        </div>
        <span>{(source.similarity * 100).toFixed(1)}%</span>
      </div>

      {/* 展开内容 */}
      {expanded && source.content && (
        <div className="mt-2 pt-2 border-t border-gray-200 text-xs text-gray-600 max-h-32 overflow-y-auto">
          {source.content.slice(0, 200)}
          {source.content.length > 200 && '...'}
        </div>
      )}
    </div>
  );
}