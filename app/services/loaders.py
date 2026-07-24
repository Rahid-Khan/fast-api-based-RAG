"""
Turns raw inputs into LangChain Document objects.
Supports: PDF, TXT, MD, CSV, DOCX, PPTX, and code files.
"""

from pathlib import Path
from typing import List

from langchain_core.documents import Document

# Code extensions treated as plain text
CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h",
    ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".scala",
    ".sh", ".bash", ".zsh", ".bat", ".ps1", ".sql", ".r", ".lua",
    ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".json", ".xml",
    ".html", ".css", ".scss", ".less",
}


def load_pdf(file_path: str) -> List[Document]:
    from langchain_community.document_loaders import PyPDFLoader
    loader = PyPDFLoader(file_path)
    docs = loader.load()
    source_name = Path(file_path).name
    for doc in docs:
        doc.metadata["source"] = source_name
    return docs


def load_txt(file_path: str) -> List[Document]:
    path = Path(file_path)
    text = path.read_text(encoding="utf-8", errors="ignore")
    return [Document(page_content=text, metadata={"source": path.name})]


def load_md(file_path: str) -> List[Document]:
    path = Path(file_path)
    text = path.read_text(encoding="utf-8", errors="ignore")
    return [Document(page_content=text, metadata={"source": path.name})]


def load_csv(file_path: str) -> List[Document]:
    from langchain_community.document_loaders import CSVLoader
    loader = CSVLoader(file_path)
    docs = loader.load()
    source_name = Path(file_path).name
    for doc in docs:
        doc.metadata["source"] = source_name
    return docs


def load_docx(file_path: str) -> List[Document]:
    from docx import Document as DocxDocument
    doc = DocxDocument(file_path)
    text = "\n".join(para.text for para in doc.paragraphs if para.text.strip())
    source_name = Path(file_path).name
    return [Document(page_content=text, metadata={"source": source_name})]


def load_pptx(file_path: str) -> List[Document]:
    from pptx import Presentation
    prs = Presentation(file_path)
    text_parts = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    if para.text.strip():
                        text_parts.append(para.text)
    source_name = Path(file_path).name
    return [Document(page_content="\n".join(text_parts), metadata={"source": source_name})]


def load_code(file_path: str) -> List[Document]:
    path = Path(file_path)
    text = path.read_text(encoding="utf-8", errors="ignore")
    return [Document(page_content=text, metadata={"source": path.name})]


def load_url(url: str) -> List[Document]:
    import trafilatura
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        raise ValueError(f"Could not fetch content from URL: {url}")
    text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
    if not text or not text.strip():
        raise ValueError(f"No extractable text content found at URL: {url}")
    return [Document(page_content=text, metadata={"source": url})]


def load_by_extension(file_path: str) -> List[Document]:
    suffix = Path(file_path).suffix.lower()
    loaders = {
        ".pdf": load_pdf,
        ".txt": load_txt,
        ".md": load_md,
        ".csv": load_csv,
        ".docx": load_docx,
        ".pptx": load_pptx,
    }
    if suffix in loaders:
        return loaders[suffix](file_path)
    if suffix in CODE_EXTENSIONS:
        return load_code(file_path)
    raise ValueError(
        f"Unsupported file type: {suffix}. "
        f"Supported: {sorted(loaders.keys())} + code files"
    )
