from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ChatMessage, KBDocument, KnowledgeBase, User
from app.security.auth import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
def overview(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb_ids = [kb.id for kb in db.query(KnowledgeBase.id).filter(KnowledgeBase.owner_id == user.id).all()]

    total_kbs = len(kb_ids)
    total_docs = db.query(func.count(KBDocument.id)).filter(KBDocument.kb_id.in_(kb_ids)).scalar() if kb_ids else 0
    total_chunks = db.query(func.coalesce(func.sum(KBDocument.chunk_count), 0)).filter(KBDocument.kb_id.in_(kb_ids)).scalar() if kb_ids else 0
    total_queries = db.query(func.count(ChatMessage.id)).filter(
        ChatMessage.kb_id.in_(kb_ids), ChatMessage.role == "user"
    ).scalar() if kb_ids else 0

    # Queries today
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time())
    queries_today = db.query(func.count(ChatMessage.id)).filter(
        ChatMessage.kb_id.in_(kb_ids),
        ChatMessage.role == "user",
        ChatMessage.created_at >= today_start,
    ).scalar() if kb_ids else 0

    # Total storage
    total_bytes = db.query(func.coalesce(func.sum(KBDocument.file_size), 0)).filter(
        KBDocument.kb_id.in_(kb_ids)
    ).scalar() if kb_ids else 0

    return {
        "total_kbs": total_kbs,
        "total_documents": total_docs,
        "total_chunks": total_chunks,
        "total_queries": total_queries,
        "queries_today": queries_today,
        "total_storage_bytes": total_bytes,
    }


@router.get("/activity")
def activity(
    days: int = 30,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb_ids = [kb.id for kb in db.query(KnowledgeBase.id).filter(KnowledgeBase.owner_id == user.id).all()]
    if not kb_ids:
        return {"labels": [], "queries": [], "documents": []}

    since = datetime.utcnow() - timedelta(days=days)

    # Daily query counts
    query_rows = (
        db.query(
            func.date(ChatMessage.created_at).label("day"),
            func.count(ChatMessage.id),
        )
        .filter(
            ChatMessage.kb_id.in_(kb_ids),
            ChatMessage.role == "user",
            ChatMessage.created_at >= since,
        )
        .group_by(func.date(ChatMessage.created_at))
        .all()
    )
    query_map = {str(row[0]): row[1] for row in query_rows}

    # Daily document upload counts
    doc_rows = (
        db.query(
            func.date(KBDocument.created_at).label("day"),
            func.count(KBDocument.id),
        )
        .filter(
            KBDocument.kb_id.in_(kb_ids),
            KBDocument.created_at >= since,
        )
        .group_by(func.date(KBDocument.created_at))
        .all()
    )
    doc_map = {str(row[0]): row[1] for row in doc_rows}

    # Fill in missing days
    labels = []
    queries = []
    documents = []
    for i in range(days):
        d = (datetime.utcnow() - timedelta(days=days - 1 - i)).date()
        ds = str(d)
        labels.append(d.strftime("%b %d"))
        queries.append(query_map.get(ds, 0))
        documents.append(doc_map.get(ds, 0))

    return {"labels": labels, "queries": queries, "documents": documents}


@router.get("/kb")
def per_kb_stats(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kbs = db.query(KnowledgeBase).filter(KnowledgeBase.owner_id == user.id).all()
    result = []
    for kb in kbs:
        doc_count = len(kb.documents) if kb.documents else 0
        total_chunks = sum(d.chunk_count for d in kb.documents) if kb.documents else 0
        total_size = sum(d.file_size for d in kb.documents) if kb.documents else 0
        query_count = db.query(func.count(ChatMessage.id)).filter(
            ChatMessage.kb_id == kb.id, ChatMessage.role == "user"
        ).scalar()
        last_query = db.query(func.max(ChatMessage.created_at)).filter(
            ChatMessage.kb_id == kb.id, ChatMessage.role == "user"
        ).scalar()

        result.append({
            "id": kb.id,
            "name": kb.name,
            "document_count": doc_count,
            "total_chunks": total_chunks,
            "total_size_bytes": total_size,
            "query_count": query_count,
            "last_query_at": last_query.isoformat() if last_query else None,
            "created_at": kb.created_at.isoformat() if kb.created_at else "",
        })
    return result
