import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: '知识库 Agent',
  description: '基于 Agentic RAG 的知识库问答系统',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-CN">
      <body className="bg-gray-50">{children}</body>
    </html>
  );
}