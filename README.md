# Knowledge Agent

一个基于 Agentic RAG 的知识库问答系统，支持文档上传、智能检索、多轮对话。

## 特性

- 📄 **多格式文档支持**: PDF、Word、TXT、Markdown
- 🔍 **语义检索**: 基于向量相似度的智能检索
- 💬 **多轮对话**: 支持上下文记忆和连续追问
- 📚 **文档加载**: 可加载完整文档到上下文，支持深度问答
- 🚀 **GPU 加速**: 自动检测并使用 GPU 进行向量化
- 📡 **流式输出**: 实时展示思考过程

## 技术栈

- **后端**: FastAPI + PostgreSQL + pgvector
- **前端**: Next.js 14
- **LLM**: DeepSeek / OpenAI 兼容 API
- **Embedding**: Qwen3-Embedding-0.6B (本地运行)

## 快速开始

### 1. 环境准备

```bash
# 克隆仓库
git clone https://github.com/pink-td/knowledge_agent.git
cd knowledge_agent

# 后端环境
cd backend
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt

# 前端环境
cd ../frontend
npm install
```

### 2. 数据库配置

```bash
# 创建 PostgreSQL 数据库
createdb -U postgres knowledge_agent

# 启用 pgvector 扩展
psql -d knowledge_agent -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### 3. 配置环境变量

```bash
cd backend
cp .env.example .env
# 编辑 .env 填入你的配置
```

### 4. 启动服务

```bash
# 启动后端
cd backend
python -m uvicorn api.server:app --port 8000

# 启动前端
cd frontend
npm run dev
```

访问 http://localhost:3000 开始使用。

## API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/query` | POST | 问答接口 |
| `/query/stream` | POST | 流式问答（SSE） |
| `/documents/upload` | POST | 上传文档 |
| `/documents/list` | GET | 文档列表 |
| `/documents/{id}/file` | GET | 下载原文 |
| `/documents/{id}` | DELETE | 删除文档 |

## 项目结构

```
knowledge_agent/
├── backend/
│   ├── api/           # FastAPI 路由
│   ├── agent/         # Agent Loop 核心
│   ├── tools/         # 工具（检索、文档加载）
│   ├── memory/        # 会话记忆
│   ├── storage/       # 数据库操作
│   ├── offline/       # 文档处理流水线
│   └── config/        # 配置管理
├── frontend/
│   ├── app/           # Next.js 页面
│   ├── components/    # React 组件
│   └── lib/           # API 封装
└── README.md
```

## License

MIT