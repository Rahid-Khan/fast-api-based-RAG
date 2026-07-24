import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ChatMessage, KnowledgeBase, ProviderKey, User
from app.security.auth import get_current_user
from app.security.crypto import decrypt_key
from app.services.rag_chain import answer_question, answer_question_stream

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    k: int = Field(default=4, ge=1, le=20)
    provider: Optional[str] = None
    model: Optional[str] = None
    conversation_id: Optional[int] = None


class SourceChunk(BaseModel):
    source: str
    snippet: str
    metadata: dict = {}


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceChunk]
    chat_id: int
    conversation_id: int


class ChatHistoryItem(BaseModel):
    id: int
    role: str
    content: str
    citations: Optional[list] = None
    model_name: Optional[str] = None
    created_at: str


def _resolve_provider_key(user_id: int, provider: Optional[str], model: Optional[str], db: Session):
    api_key = None
    provider_name = None
    model_name = model

    if provider:
        pk = (
            db.query(ProviderKey)
            .filter(ProviderKey.user_id == user_id, ProviderKey.provider == provider)
            .first()
        )
        if pk:
            api_key = decrypt_key(pk.encrypted_key)
            provider_name = pk.provider
            if not model_name and pk.default_model:
                model_name = pk.default_model

    if not api_key:
        pk = db.query(ProviderKey).filter(ProviderKey.user_id == user_id).first()
        if pk:
            api_key = decrypt_key(pk.encrypted_key)
            provider_name = pk.provider
            if not model_name and pk.default_model:
                model_name = pk.default_model

    return api_key, provider_name, model_name


@router.post("/{kb_id}", response_model=ChatResponse)
def chat(
    kb_id: int,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    api_key, provider_name, model_name = _resolve_provider_key(
        user.id, payload.provider, payload.model, db
    )

    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="No API key configured. Go to Model Providers and add your API key before chatting.",
        )

    # Determine conversation_id
    conv_id = payload.conversation_id
    if not conv_id:
        last_msg = (
            db.query(ChatMessage)
            .filter(ChatMessage.kb_id == kb_id)
            .order_by(ChatMessage.id.desc())
            .first()
        )
        if last_msg and last_msg.conversation_id:
            conv_id = last_msg.conversation_id
        else:
            conv_id = db.query(ChatMessage).filter(ChatMessage.kb_id == kb_id).count() + 1

    try:
        answer, retrieved_docs = answer_question(
            question=payload.question,
            collection=kb.vector_collection_name,
            k=payload.k,
            provider=provider_name,
            api_key=api_key,
            model=model_name,
        )
    except Exception as exc:
        api_key = None
        raise HTTPException(status_code=500, detail=f"Failed to answer: {exc}") from exc
    finally:
        api_key = None

    sources, citations = _build_citations(retrieved_docs, kb.id)

    user_msg = ChatMessage(
        kb_id=kb.id, conversation_id=conv_id, role="user", content=payload.question
    )
    db.add(user_msg)

    assistant_msg = ChatMessage(
        kb_id=kb.id,
        conversation_id=conv_id,
        role="assistant",
        content=answer,
        citations_json=json.dumps(citations),
        model_name=model_name,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return ChatResponse(
        answer=answer,
        sources=sources,
        chat_id=assistant_msg.id,
        conversation_id=conv_id,
    )


@router.post("/{kb_id}/stream")
def chat_stream(
    kb_id: int,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    # Extract plain values BEFORE the session closes
    kb_id_val = kb.id
    kb_collection = kb.vector_collection_name

    api_key, provider_name, model_name = _resolve_provider_key(
        user.id, payload.provider, payload.model, db
    )

    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="No API key configured. Go to Model Providers and add your API key before chatting.",
        )

    conv_id = payload.conversation_id
    if not conv_id:
        last_msg = (
            db.query(ChatMessage)
            .filter(ChatMessage.kb_id == kb_id_val)
            .order_by(ChatMessage.id.desc())
            .first()
        )
        if last_msg and last_msg.conversation_id:
            conv_id = last_msg.conversation_id
        else:
            conv_id = db.query(ChatMessage).filter(ChatMessage.kb_id == kb_id_val).count() + 1

    # Copy values for closure — don't reference ORM objects after session closes
    _conv_id = conv_id
    _api_key = api_key
    _provider_name = provider_name
    _model_name = model_name

    try:
        token_stream, retrieved_docs = answer_question_stream(
            question=payload.question,
            collection=kb_collection,
            k=payload.k,
            provider=_provider_name,
            api_key=_api_key,
            model=_model_name,
        )
    except Exception as exc:
        _api_key = None
        raise HTTPException(status_code=500, detail=f"Failed to answer: {exc}") from exc

    _, citations = _build_citations(retrieved_docs, kb_id_val)

    # Save user message immediately
    user_msg = ChatMessage(
        kb_id=kb_id_val, conversation_id=_conv_id, role="user", content=payload.question
    )
    db.add(user_msg)
    db.commit()

    def event_generator():
        full_answer = ""
        try:
            yield f"data: {json.dumps({'type': 'sources', 'sources': [s.model_dump() for s in _build_source_chunks(retrieved_docs)], 'citations': citations, 'conversation_id': _conv_id})}\n\n"

            for token in token_stream:
                full_answer += token
                yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

            _save_assistant_message(kb_id_val, _conv_id, full_answer, citations, _model_name)

            yield f"data: {json.dumps({'type': 'done', 'content': full_answer})}\n\n"

        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'content': str(exc)})}\n\n"
        finally:
            _api_key_local = None

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _build_citations(retrieved_docs, kb_id):
    sources = []
    citations = []
    for i, doc in enumerate(retrieved_docs):
        source = doc.metadata.get("source", "unknown")
        snippet = doc.page_content[:500] + "..." if len(doc.page_content) > 500 else doc.page_content
        sources.append(SourceChunk(source=source, snippet=snippet, metadata=doc.metadata))
        citations.append({
            "index": i + 1,
            "source": source,
            "page": doc.metadata.get("page"),
            "document_id": doc.metadata.get("document_id"),
            "kb_id": kb_id,
            "chunk_id": doc.metadata.get("chunk_id", ""),
        })
    return sources, citations


def _build_source_chunks(retrieved_docs):
    chunks = []
    for doc in retrieved_docs:
        source = doc.metadata.get("source", "unknown")
        snippet = doc.page_content[:500] + "..." if len(doc.page_content) > 500 else doc.page_content
        chunks.append(SourceChunk(source=source, snippet=snippet, metadata=doc.metadata))
    return chunks


def _save_assistant_message(kb_id, conv_id, content, citations, model_name):
    from app.db.database import SessionLocal
    db = SessionLocal()
    try:
        msg = ChatMessage(
            kb_id=kb_id,
            conversation_id=conv_id,
            role="assistant",
            content=content,
            citations_json=json.dumps(citations),
            model_name=model_name,
        )
        db.add(msg)
        db.commit()
    finally:
        db.close()


@router.get("/{kb_id}/history")
def chat_history(
    kb_id: int,
    conversation_id: Optional[int] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    query = db.query(ChatMessage).filter(ChatMessage.kb_id == kb_id)
    if conversation_id is not None:
        query = query.filter(ChatMessage.conversation_id == conversation_id)
    messages = query.order_by(ChatMessage.created_at).all()

    return [
        ChatHistoryItem(
            id=m.id,
            role=m.role,
            content=m.content,
            citations=json.loads(m.citations_json) if m.citations_json else None,
            model_name=m.model_name,
            created_at=m.created_at.isoformat() if m.created_at else "",
        )
        for m in messages
    ]


@router.get("/{kb_id}/conversations")
def list_conversations(
    kb_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    from sqlalchemy import func, distinct
    conv_ids = (
        db.query(ChatMessage.conversation_id, func.min(ChatMessage.created_at).label("started"))
        .filter(ChatMessage.kb_id == kb_id, ChatMessage.conversation_id.isnot(None))
        .group_by(ChatMessage.conversation_id)
        .order_by(func.min(ChatMessage.created_at).desc())
        .all()
    )

    result = []
    for conv_id, started in conv_ids:
        first_msg = (
            db.query(ChatMessage)
            .filter(ChatMessage.kb_id == kb_id, ChatMessage.conversation_id == conv_id, ChatMessage.role == "user")
            .order_by(ChatMessage.created_at)
            .first()
        )
        msg_count = (
            db.query(func.count(ChatMessage.id))
            .filter(ChatMessage.kb_id == kb_id, ChatMessage.conversation_id == conv_id)
            .scalar()
        )
        result.append({
            "conversation_id": conv_id,
            "preview": (first_msg.content[:80] + "...") if first_msg and len(first_msg.content) > 80 else (first_msg.content if first_msg else ""),
            "message_count": msg_count,
            "started_at": started.isoformat() if started else "",
        })
    return result
