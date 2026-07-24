from typing import List, Optional

from pydantic import BaseModel, Field, HttpUrl


class URLIngestRequest(BaseModel):
    url: HttpUrl = Field(..., description="Web page URL to fetch, clean, and ingest")


class IngestResponse(BaseModel):
    source: str
    chunks_added: int
    message: str


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Question to ask over the ingested documents")


class SourceChunk(BaseModel):
    source: str
    snippet: str


class QueryResponse(BaseModel):
    answer: str
    sources: List[SourceChunk]


class HealthResponse(BaseModel):
    status: str
    documents_indexed: Optional[int] = None
