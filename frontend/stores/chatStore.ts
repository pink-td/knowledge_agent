/**
 * 聊天状态管理 - 支持多会话、持久化、流式思考
 */

import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { SourceInfo, ThinkingStep } from '@/lib/api';

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: SourceInfo[];
  thinkingSteps?: ThinkingStep[];
  timestamp: number;
}

export interface Conversation {
  id: string;
  title: string;
  messages: Message[];
  createdAt: number;
  updatedAt: number;
}

interface StreamingState {
  active: boolean;
  steps: ThinkingStep[];
  answer: string;
  sources: SourceInfo[];
}

interface ChatState {
  conversations: Conversation[];
  currentConversationId: string | null;
  loading: boolean;
  error: string | null;
  streaming: StreamingState;

  createConversation: () => string;
  deleteConversation: (id: string) => void;
  selectConversation: (id: string) => void;
  renameConversation: (id: string, title: string) => void;

  addMessage: (message: Omit<Message, 'id' | 'timestamp'>) => void;
  addMessageToConversation: (conversationId: string, message: Omit<Message, 'id' | 'timestamp'>) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  clearCurrentConversation: () => void;

  startStreaming: () => void;
  addStreamStep: (step: ThinkingStep) => void;
  setStreamSources: (sources: SourceInfo[]) => void;
  setStreamAnswer: (answer: string) => void;
  endStreaming: () => void;

  getCurrentConversation: () => Conversation | null;
  getMessages: () => Message[];
}

const generateId = () => `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;

const extractTitle = (content: string): string => {
  const maxLength = 20;
  const cleaned = content.replace(/\n/g, ' ').trim();
  if (cleaned.length <= maxLength) return cleaned;
  return cleaned.substring(0, maxLength) + '...';
};

const emptyStreaming: StreamingState = {
  active: false,
  steps: [],
  answer: '',
  sources: [],
};

export const useChatStore = create<ChatState>()(
  persist(
    (set, get) => ({
      conversations: [],
      currentConversationId: null,
      loading: false,
      error: null,
      streaming: { ...emptyStreaming },

      createConversation: () => {
        const id = generateId();
        const newConversation: Conversation = {
          id,
          title: '新对话',
          messages: [],
          createdAt: Date.now(),
          updatedAt: Date.now(),
        };
        set((state) => ({
          conversations: [newConversation, ...state.conversations],
          currentConversationId: id,
          streaming: { ...emptyStreaming },
        }));
        return id;
      },

      deleteConversation: (id) =>
        set((state) => {
          const conversations = state.conversations.filter((c) => c.id !== id);
          const currentConversationId =
            state.currentConversationId === id
              ? conversations.length > 0
                ? conversations[0].id
                : null
              : state.currentConversationId;
          return { conversations, currentConversationId };
        }),

      selectConversation: (id) => set({ currentConversationId: id, streaming: { ...emptyStreaming } }),

      renameConversation: (id, title) =>
        set((state) => ({
          conversations: state.conversations.map((c) =>
            c.id === id ? { ...c, title, updatedAt: Date.now() } : c
          ),
        })),

      addMessage: (message) =>
        set((state) => {
          const currentId = state.currentConversationId;
          if (!currentId) {
            const newId = generateId();
            const newConversation: Conversation = {
              id: newId,
              title: message.role === 'user' ? extractTitle(message.content) : '新对话',
              messages: [
                { ...message, id: generateId(), timestamp: Date.now() },
              ],
              createdAt: Date.now(),
              updatedAt: Date.now(),
            };
            return {
              conversations: [newConversation, ...state.conversations],
              currentConversationId: newId,
            };
          }

          return {
            conversations: state.conversations.map((c) => {
              if (c.id !== currentId) return c;

              const newMessages = [
                ...c.messages,
                { ...message, id: generateId(), timestamp: Date.now() },
              ];

              const newTitle =
                c.messages.length === 0 && message.role === 'user'
                  ? extractTitle(message.content)
                  : c.title;

              return {
                ...c,
                title: newTitle,
                messages: newMessages,
                updatedAt: Date.now(),
              };
            }),
          };
        }),

      // 添加消息到指定会话（解决并发切换会话的问题）
      addMessageToConversation: (conversationId, message) =>
        set((state) => {
          // 检查会话是否存在
          const conv = state.conversations.find((c) => c.id === conversationId);
          if (!conv) {
            // 会话已被删除，丢弃消息
            console.warn(`会话 ${conversationId} 不存在，消息被丢弃`);
            return state;
          }

          return {
            conversations: state.conversations.map((c) => {
              if (c.id !== conversationId) return c;

              const newMessages = [
                ...c.messages,
                { ...message, id: generateId(), timestamp: Date.now() },
              ];

              const newTitle =
                c.messages.length === 0 && message.role === 'user'
                  ? extractTitle(message.content)
                  : c.title;

              return {
                ...c,
                title: newTitle,
                messages: newMessages,
                updatedAt: Date.now(),
              };
            }),
          };
        }),

      setLoading: (loading) => set({ loading }),
      setError: (error) => set({ error }),

      clearCurrentConversation: () =>
        set((state) => {
          const currentId = state.currentConversationId;
          if (!currentId) return state;
          
          // 异步删除服务端会话记忆
          const apiBase = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
          fetch(`${apiBase}/sessions/${currentId}`, { method: 'DELETE' })
            .catch(err => console.warn('删除服务端会话失败:', err));
          
          return {
            streaming: { ...emptyStreaming },
            conversations: state.conversations.map((c) =>
              c.id === currentId
                ? { ...c, messages: [], title: '新对话', updatedAt: Date.now() }
                : c
            ),
          };
        }),

      // ===== 流式状态 =====
      startStreaming: () =>
        set({
          loading: true,
          error: null,
          streaming: { active: true, steps: [], answer: '', sources: [] },
        }),

      addStreamStep: (step) =>
        set((state) => ({
          streaming: {
            ...state.streaming,
            steps: [...state.streaming.steps, step],
          },
        })),

      setStreamSources: (sources) =>
        set((state) => ({
          streaming: { ...state.streaming, sources },
        })),

      setStreamAnswer: (answer) =>
        set((state) => ({
          streaming: { ...state.streaming, answer },
        })),

      endStreaming: () => set({ loading: false, streaming: { ...emptyStreaming } }),

      getCurrentConversation: () => {
        const state = get();
        return state.conversations.find((c) => c.id === state.currentConversationId) || null;
      },

      getMessages: () => {
        const state = get();
        const current = state.conversations.find((c) => c.id === state.currentConversationId);
        return current?.messages || [];
      },
    }),
    {
      name: 'knowledge-agent-storage',
      storage: createJSONStorage(() => localStorage),
      skipHydration: true,
      partialize: (state) => ({
        conversations: state.conversations,
        currentConversationId: state.currentConversationId,
      }),
    }
  )
);