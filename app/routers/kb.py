from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import KnowledgeBase, User
from app.security.auth import get_current_user
from app.services.vectorstore import delete_collection

router = APIRouter(prefix="/api/kb", tags=["knowledge-base"])


class KBCreateRequest(BaseModel):
    name: str
    description: str = ""


class KBResponse(BaseModel):
    id: int
    name: str
    description: str | None
    document_count: int
    created_at: str

    class Config:
        from_attributes = True


@router.post("")
def create_kb(
    payload: KBCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    import uuid
    collection_name = f"kb_{user.id}_{uuid.uuid4().hex[:8]}"
    kb = KnowledgeBase(
        owner_id=user.id,
        name=payload.name,
        description=payload.description,
        vector_collection_name=collection_name,
    )
    db.add(kb)
    db.commit()
    db.refresh(kb)
    return {"id": kb.id, "name": kb.name, "description": kb.description}


@router.get("")
def list_kbs(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kbs = db.query(KnowledgeBase).filter(KnowledgeBase.owner_id == user.id).all()
    result = []
    for kb in kbs:
        doc_count = len(kb.documents) if kb.documents else 0
        result.append({
            "id": kb.id,
            "name": kb.name,
            "description": kb.description,
            "document_count": doc_count,
            "created_at": kb.created_at.isoformat() if kb.created_at else "",
        })
    return result


@router.get("/{kb_id}")
def get_kb(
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

    docs = []
    for doc in kb.documents:
        docs.append({
            "id": doc.id,
            "filename": doc.filename,
            "doc_type": doc.doc_type,
            "file_size": doc.file_size,
            "chunk_count": doc.chunk_count,
            "status": doc.status,
            "created_at": doc.created_at.isoformat() if doc.created_at else "",
        })
    return {
        "id": kb.id,
        "name": kb.name,
        "description": kb.description,
        "documents": docs,
        "created_at": kb.created_at.isoformat() if kb.created_at else "",
    }


@router.delete("/{kb_id}")
def delete_kb(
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

    collection_name = kb.vector_collection_name
    db.delete(kb)
    db.commit()

    # Clean up the FAISS index directory
    delete_collection(collection_name)

    return {"message": "Knowledge base deleted"}
