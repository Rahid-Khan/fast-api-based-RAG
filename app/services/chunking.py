from typing import List

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=settings.chunk_size,
    chunk_overlap=settings.chunk_overlap,
    separators=["\n\n", "\n", ". ", " ", ""],
)


def split_documents(documents: List[Document]) -> List[Document]:
    """Split loaded documents into retrieval-sized chunks, preserving metadata."""
    return _splitter.split_documents(documents)
