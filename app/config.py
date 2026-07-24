import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Local embeddings
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Vector store (FAISS) — base directory; each KB gets its own subfolder
    faiss_index_dir: str = "./data/vector_store"

    # Chunking / retrieval
    chunk_size: int = 1000
    chunk_overlap: int = 150
    top_k: int = 4

    # LangSmith
    langchain_tracing_v2: bool = False
    langchain_endpoint: str = "https://api.smith.langchain.com"
    langchain_api_key: str = ""
    langchain_project: str = "rag-fastapi-project"

    # Uploads
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 25

    # Database
    database_url: str = "sqlite:///./data/rag.db"

    # Auth / Security
    jwt_secret: str = "CHANGE-ME-IN-PRODUCTION"
    jwt_expire_hours: int = 72
    encryption_master_key: str = ""  # Fernet key for encrypting provider API keys

    # OAuth — Google
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/auth/callback/google"

    # App
    app_name: str = "RAG Web UI"
    app_url: str = "http://localhost:8000"


settings = Settings()

Path(settings.faiss_index_dir).mkdir(parents=True, exist_ok=True)
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
Path("./data").mkdir(parents=True, exist_ok=True)

if settings.langchain_tracing_v2 and settings.langchain_api_key:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_ENDPOINT"] = settings.langchain_endpoint
    os.environ["LANGCHAIN_API_KEY"] = settings.langchain_api_key
    os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project
