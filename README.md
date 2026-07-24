<div align="center">

# 🔍 RAG Web UI

### Multi-User Retrieval-Augmented Generation Platform

**Upload documents, create knowledge bases, and chat with your data using your own AI provider keys.**

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangChain](https://img.shields.io/badge/LangChain-1.x-333?style=flat-square&logo=langchain&logoColor=white)](https://www.langchain.com/)
[![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

</div>

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🔐 **Multi-User Auth** | Email/password + Google OAuth, JWT cookies, role-based access (admin/user) |
| 📚 **Knowledge Bases** | Create multiple isolated KBs — each with its own vector store and documents |
| 🤖 **Bring Your Own Key** | Use your own API keys for OpenAI, Anthropic (Claude), Groq, or HuggingFace |
| 📄 **Multi-Format Ingestion** | PDF, DOCX, TXT, MD, CSV, PPTX, code files, and web URLs |
| 💬 **Streaming Chat** | Real-time token-by-token responses with source citations |
| 📊 **Analytics Dashboard** | Usage stats, per-KB breakdown, 30-day activity charts |
| 🔒 **Encrypted API Keys** | Fernet encryption at rest — keys are never stored in plaintext |
| ⚡ **Per-KB Isolation** | Each knowledge base has its own FAISS vector store — zero data leakage |
| 👥 **Admin Panel** | Manage users, roles, and access permissions |
| 🛡️ **Rate Limiting** | Brute-force protection on auth endpoints |

---

## 📸 Screenshots

### Login & Registration
<p align="center">
  <img src="picture/Screenshot%202026-07-24%20155253.png" width="45%" alt="Login" />
  &nbsp;&nbsp;
  <img src="picture/Screenshot%202026-07-24%20155317.png" width="45%" alt="Register" />
</p>

### Dashboard
<p align="center">
  <img src="picture/Screenshot%202026-07-24%20150511.png" width="90%" alt="Dashboard" />
</p>

### Knowledge Base Management
<p align="center">
  <img src="picture/Screenshot%202026-07-24%20150725.png" width="90%" alt="KB Detail" />
</p>

### Chat with Source Citations
<p align="center">
  <img src="picture/Screenshot%202026-07-24%20150810.png" width="90%" alt="Chat" />
</p>

### API Key Management
<p align="center">
  <img src="picture/Screenshot%202026-07-24%20150636.png" width="90%" alt="API Keys" />
</p>

<p align="center">
  <img src="picture/Screenshot%202026-07-24%20150651.png" width="50%" alt="Create API Key" />
</p>

### Analytics Dashboard
<p align="center">
  <img src="picture/Screenshot%202026-07-24%20150618.png" width="90%" alt="Analytics" />
</p>

### Account Settings
<p align="center">
  <img src="picture/Screenshot%202026-07-24%20150557.png" width="90%" alt="Account Settings" />
</p>

---

## 🏗️ Architecture

```
rag-fastapi-project/
├── app/
│   ├── config.py                 # Centralized settings (env-based)
│   ├── main.py                   # FastAPI app, routes, lifespan
│   ├── db/
│   │   ├── database.py           # SQLAlchemy engine + session
│   │   └── models.py             # User, KB, Document, Chat, ProviderKey
│   ├── security/
│   │   ├── auth.py               # JWT, bcrypt, RBAC dependencies
│   │   └── crypto.py             # Fernet encryption for API keys
│   ├── routers/
│   │   ├── auth.py               # Register, login, logout, Google OAuth
│   │   ├── kb.py                 # Knowledge base CRUD
│   │   ├── documents.py          # File upload, URL ingest, preview, reindex
│   │   ├── chat.py               # Chat + SSE streaming endpoints
│   │   ├── provider_keys.py      # LLM provider key management
│   │   ├── api_keys.py           # External API key management
│   │   ├── analytics.py          # Usage analytics endpoints
│   │   └── admin.py              # User management (admin only)
│   ├── services/
│   │   ├── llm_factory.py        # Multi-provider LLM builder
│   │   ├── rag_chain.py          # RAG pipeline (stream + non-stream)
│   │   ├── vectorstore.py        # Per-KB FAISS vector store
│   │   ├── loaders.py            # PDF, DOCX, TXT, MD, CSV, code, URL
│   │   ├── chunking.py           # Recursive text splitting
│   │   └── embeddings.py         # Sentence-transformers embeddings
│   └── templates/                # Jinja2 HTML templates (Tailwind CSS)
├── data/                         # SQLite DB, FAISS indexes, uploads
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- pip

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/rag-web-ui.git
cd rag-web-ui
```

### 2. Create a virtual environment

```bash
python -m venv myenv
# Windows
myenv\Scripts\activate
# macOS/Linux
source myenv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
copy .env.example .env
```

Edit `.env` and set:

```env
# Required: Generate with:
# python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
ENCRYPTION_MASTER_KEY=your-generated-key-here

# Required: Set a secure random string
JWT_SECRET=your-super-secret-jwt-key

# Optional: Google OAuth
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
```

### 5. Run the server

```bash
python -m uvicorn app.main:app --reload --port 8000
```

### 6. Open in browser

```
http://localhost:8000
```

**The first user to register becomes the admin.**

---

## 📖 How It Works

### 1. Create a Knowledge Base
Sign up and create a named knowledge base to organize your documents.

### 2. Upload Documents
Upload files (PDF, DOCX, TXT, MD, CSV, PPTX, code) or paste a URL. Documents are automatically chunked, embedded, and indexed into an isolated FAISS vector store.

### 3. Add Your API Key
Go to **Model Providers** and add your own API key for one of:
- **OpenAI** (GPT-4o, GPT-4o-mini)
- **Anthropic** (Claude Sonnet, Claude Opus)
- **Groq** (Llama 3.3 70B, Mixtral)
- **HuggingFace** (Llama, Mistral, etc.)

### 4. Chat
Ask questions in natural language. The system retrieves relevant document chunks and generates grounded answers with source citations — all streamed token-by-token.

---

## 🔒 Security

| Feature | Implementation |
|---------|---------------|
| Password storage | bcrypt via passlib |
| API key encryption | Fernet symmetric encryption, master key in `.env` only |
| Session management | JWT in httpOnly, SameSite=Lax cookies (Secure in production) |
| Data isolation | Each KB has its own FAISS index — structural isolation |
| Access control | Every route verifies `owner_id == current_user.id` |
| Rate limiting | slowapi: 5/min register, 10/min login |
| Role-based access | Admin can manage users; regular users manage their own KBs |

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | FastAPI, SQLAlchemy, SQLite |
| **Frontend** | Jinja2, Tailwind CSS, vanilla JS |
| **Vector Store** | FAISS (per-KB isolation) |
| **Embeddings** | sentence-transformers (local, free) |
| **LLM Providers** | OpenAI, Anthropic, Groq, HuggingFace |
| **Auth** | bcrypt + JWT + Google OAuth (authlib) |
| **Encryption** | Fernet (cryptography library) |
| **Document Loading** | pypdf, python-docx, trafilatura, CSVLoader |
| **Streaming** | Server-Sent Events (SSE) |
| **Charts** | Chart.js |

---

## 📡 API Endpoints

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Register new account |
| POST | `/auth/login` | Login |
| POST | `/auth/logout` | Logout |
| GET | `/auth/me` | Current user info |
| PUT | `/auth/profile` | Update email |
| PUT | `/auth/password` | Change password |

### Knowledge Bases
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/kb` | Create knowledge base |
| GET | `/api/kb` | List user's KBs |
| GET | `/api/kb/{id}` | KB detail + documents |
| DELETE | `/api/kb/{id}` | Delete KB + vector store |

### Documents
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/kb/{id}/upload` | Upload file |
| POST | `/api/kb/{id}/url` | Ingest URL |
| GET | `/api/kb/{id}/documents/{doc_id}/preview` | Preview document |
| POST | `/api/kb/{id}/documents/{doc_id}/reindex` | Re-embed document |
| DELETE | `/api/kb/{id}/documents/{doc_id}` | Delete document |

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat/{kb_id}` | Chat (non-streaming) |
| POST | `/api/chat/{kb_id}/stream` | Chat (SSE streaming) |
| GET | `/api/chat/{kb_id}/history` | Chat history |
| GET | `/api/chat/{kb_id}/conversations` | List conversations |

### Provider Keys
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/settings/providers` | List providers + status |
| POST | `/settings/providers` | Add/update provider key |
| DELETE | `/settings/providers/{provider}` | Remove provider key |

### Analytics
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/analytics/overview` | Total stats |
| GET | `/api/analytics/activity?days=30` | Daily activity |
| GET | `/api/analytics/kb` | Per-KB breakdown |

### Admin
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/admin/users` | List all users |
| PUT | `/admin/users/{id}/role` | Change user role |
| PUT | `/admin/users/{id}/status` | Activate/deactivate |
| DELETE | `/admin/users/{id}` | Delete user |

---

## 🌐 Supported Document Types

| Category | Formats |
|----------|---------|
| Documents | PDF, DOCX, PPTX |
| Text | TXT, MD, CSV |
| Code | `.py`, `.js`, `.ts`, `.java`, `.go`, `.rs`, `.rb`, `.php`, `.c`, `.cpp`, `.sql`, `.sh`, `.yaml`, `.json`, `.xml`, `.html`, `.css` |
| Web | Any URL (via trafilatura) |

---

## 📂 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ENCRYPTION_MASTER_KEY` | Yes | Fernet key for encrypting provider API keys |
| `JWT_SECRET` | Yes | Secret for signing JWT tokens |
| `DATABASE_URL` | No | SQLite database path (default: `sqlite:///./data/rag.db`) |
| `GOOGLE_CLIENT_ID` | No | Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | No | Google OAuth client secret |
| `LANGCHAIN_TRACING_V2` | No | Enable LangSmith tracing |
| `LANGCHAIN_API_KEY` | No | LangSmith API key |

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

<div align="center">

**Built with ❤️ using FastAPI, LangChain, and FAISS**

</div>
