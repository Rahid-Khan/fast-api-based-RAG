import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.config import settings
from app.models.schemas import IngestResponse, URLIngestRequest
from app.services.chunking import split_documents
from app.services.loaders import load_by_extension, load_url
from app.services.vectorstore import add_documents

router = APIRouter(prefix="/ingest", tags=["ingest"])

ALLOWED_EXTENSIONS = {".pdf", ".txt"}


@router.post("/file", response_model=IngestResponse)
async def ingest_file(file: UploadFile = File(...)) -> IngestResponse:
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    # Enforce a basic size limit before writing to disk
    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f}MB). Max is {settings.max_upload_mb}MB.",
        )

    # Save with a unique name to avoid collisions, but keep the original
    # extension so the loader dispatch still works.
    safe_name = f"{uuid.uuid4().hex}{suffix}"
    dest_path = Path(settings.upload_dir) / safe_name

    async with aiofiles.open(dest_path, "wb") as out_file:
        await out_file.write(contents)

    try:
        docs = load_by_extension(str(dest_path))
        # Preserve the user's original filename in metadata instead of the
        # random on-disk name, so citations look meaningful.
        for doc in docs:
            doc.metadata["source"] = file.filename

        chunks = split_documents(docs)
        added = add_documents(chunks)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to process file: {exc}") from exc

    return IngestResponse(
        source=file.filename,
        chunks_added=added,
        message=f"Successfully ingested '{file.filename}' into the knowledge base.",
    )


@router.post("/url", response_model=IngestResponse)
async def ingest_url(payload: URLIngestRequest) -> IngestResponse:
    url_str = str(payload.url)
    try:
        docs = load_url(url_str)
        chunks = split_documents(docs)
        added = add_documents(chunks)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to process URL: {exc}") from exc

    return IngestResponse(
        source=url_str,
        chunks_added=added,
        message=f"Successfully ingested '{url_str}' into the knowledge base.",
    )
