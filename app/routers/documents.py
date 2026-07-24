import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import KBDocument, KnowledgeBase, User
from app.security.auth import get_current_user
from app.services.chunking import split_documents
from app.services.loaders import load_by_extension, load_url
from app.services.vectorstore import add_documents

router = APIRouter(prefix="/api/kb", tags=["documents"])

ALLOWED_EXTENSIONS = {
    ".pdf", ".txt", ".md", ".csv", ".docx", ".pptx",
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h",
    ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".scala",
    ".sh", ".bash", ".sql", ".r", ".yaml", ".yml", ".toml", ".json",
    ".xml", ".html", ".css", ".scss",
}


class URLIngestRequest(BaseModel):
    url: str = Field(..., min_length=1)


@router.post("/{kb_id}/upload")
async def upload_document(
    kb_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f}MB). Max is {settings.max_upload_mb}MB.",
        )

    safe_name = f"{uuid.uuid4().hex}{suffix}"
    dest_path = Path(settings.upload_dir) / safe_name
    async with aiofiles.open(dest_path, "wb") as out_file:
        await out_file.write(contents)

    doc_record = KBDocument(
        kb_id=kb.id,
        filename=file.filename,
        doc_type=suffix.lstrip("."),
        file_size=len(contents),
        status="processing",
    )
    db.add(doc_record)
    db.commit()
    db.refresh(doc_record)

    try:
        docs = load_by_extension(str(dest_path))
        for doc in docs:
            doc.metadata["source"] = file.filename
            doc.metadata["kb_id"] = kb.id
            doc.metadata["document_id"] = doc_record.id

        chunks = split_documents(docs)
        added = add_documents(chunks, kb.vector_collection_name)

        doc_record.chunk_count = added
        doc_record.status = "indexed"
    except Exception as exc:
        doc_record.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Failed to process file: {exc}") from exc

    db.commit()
    return {
        "id": doc_record.id,
        "filename": file.filename,
        "chunks_added": added,
        "status": doc_record.status,
    }


@router.post("/{kb_id}/url")
def ingest_url(
    kb_id: int,
    payload: URLIngestRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    url = payload.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    doc_record = KBDocument(
        kb_id=kb.id,
        filename=url[:500],
        doc_type="url",
        file_size=0,
        status="processing",
    )
    db.add(doc_record)
    db.commit()
    db.refresh(doc_record)

    try:
        docs = load_url(url)
        for doc in docs:
            doc.metadata["source"] = url
            doc.metadata["kb_id"] = kb.id
            doc.metadata["document_id"] = doc_record.id

        chunks = split_documents(docs)
        added = add_documents(chunks, kb.vector_collection_name)

        doc_record.chunk_count = added
        doc_record.file_size = sum(len(c.page_content) for c in chunks)
        doc_record.status = "indexed"
    except Exception as exc:
        doc_record.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Failed to process URL: {exc}") from exc

    db.commit()
    return {
        "id": doc_record.id,
        "filename": url,
        "chunks_added": added,
        "status": doc_record.status,
    }


@router.get("/{kb_id}/documents/{doc_id}/preview")
def preview_document(
    kb_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    doc = db.query(KBDocument).filter(
        KBDocument.id == doc_id,
        KBDocument.kb_id == kb_id,
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Try to find and preview the uploaded file
    preview_text = ""
    if doc.doc_type != "url":
        # Search for the file in uploads by matching filename
        upload_dir = Path(settings.upload_dir)
        for f in upload_dir.iterdir():
            if f.suffix == f".{doc.doc_type}":
                try:
                    text = f.read_text(encoding="utf-8", errors="ignore")
                    preview_text = text[:2000]
                    break
                except Exception:
                    pass

    return {
        "id": doc.id,
        "filename": doc.filename,
        "doc_type": doc.doc_type,
        "file_size": doc.file_size,
        "chunk_count": doc.chunk_count,
        "status": doc.status,
        "preview": preview_text,
        "created_at": doc.created_at.isoformat() if doc.created_at else "",
    }


@router.post("/{kb_id}/documents/{doc_id}/reindex")
def reindex_document(
    kb_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    doc = db.query(KBDocument).filter(
        KBDocument.id == doc_id,
        KBDocument.kb_id == kb_id,
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    doc.status = "processing"
    db.commit()

    # For URL docs, re-fetch; for files, try to find and re-load
    try:
        if doc.doc_type == "url":
            docs = load_url(doc.filename)
        else:
            upload_dir = Path(settings.upload_dir)
            found = None
            for f in upload_dir.iterdir():
                if f.suffix == f".{doc.doc_type}":
                    found = f
                    break
            if not found:
                doc.status = "failed"
                db.commit()
                raise HTTPException(status_code=404, detail="Original file not found on disk")
            docs = load_by_extension(str(found))

        for d in docs:
            d.metadata["source"] = doc.filename
            d.metadata["kb_id"] = kb.id
            d.metadata["document_id"] = doc.id

        chunks = split_documents(docs)
        added = add_documents(chunks, kb.vector_collection_name)

        doc.chunk_count = added
        doc.status = "indexed"
    except HTTPException:
        raise
    except Exception as exc:
        doc.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Reindex failed: {exc}") from exc

    db.commit()
    return {"id": doc.id, "status": doc.status, "chunk_count": doc.chunk_count}


@router.delete("/{kb_id}/documents/{doc_id}")
def delete_document(
    kb_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = db.query(KnowledgeBase).filter(
        KnowledgeBase.id == kb_id,
        KnowledgeBase.owner_id == user.id,
    ).first()
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    doc = db.query(KBDocument).filter(
        KBDocument.id == doc_id,
        KBDocument.kb_id == kb_id,
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    db.delete(doc)
    db.commit()
    return {"message": "Document deleted"}
