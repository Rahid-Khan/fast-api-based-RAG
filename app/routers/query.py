from fastapi import APIRouter, HTTPException

from app.models.schemas import QueryRequest, QueryResponse, SourceChunk
from app.services.rag_chain import answer_question
from app.services.vectorstore import count_documents

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def query(payload: QueryRequest) -> QueryResponse:
    if count_documents() == 0:
        raise HTTPException(
            status_code=400,
            detail="No documents have been ingested yet. Upload a PDF/TXT or ingest a URL first.",
        )

    try:
        answer, retrieved_docs = answer_question(payload.question)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to answer question: {exc}") from exc

    sources = [
        SourceChunk(
            source=doc.metadata.get("source", "unknown"),
            snippet=(doc.page_content[:300] + "...") if len(doc.page_content) > 300 else doc.page_content,
        )
        for doc in retrieved_docs
    ]

    return QueryResponse(answer=answer, sources=sources)
