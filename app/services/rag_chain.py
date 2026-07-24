"""
The RAG pipeline. Requires a user-provided API key — no default/fallback mode.
"""

from typing import Generator, List, Optional, Tuple

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough

from app.services.llm_factory import build_llm
from app.services.vectorstore import get_retriever

SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions using ONLY the "
    "provided context, which comes from the user's own uploaded documents "
    "or web pages. If the answer is not contained in the context, say "
    "clearly that you don't know based on the provided material — do not "
    "make anything up. Be concise and cite which source(s) you used by "
    "name when relevant."
)

_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("human", "Context:\n{context}\n\nQuestion: {question}"),
    ]
)


def _format_docs(docs: List[Document]) -> str:
    parts = []
    for doc in docs:
        source = doc.metadata.get("source", "unknown")
        parts.append(f"[Source: {source}]\n{doc.page_content}")
    return "\n\n---\n\n".join(parts)


def _require_llm(
    provider: Optional[str],
    api_key: Optional[str],
    model: Optional[str],
) -> BaseChatModel:
    if not provider or not api_key:
        raise ValueError(
            "No API key configured. Go to Model Providers and add your API key before chatting."
        )
    return build_llm(provider=provider, api_key=api_key, model=model)


def answer_question(
    question: str,
    collection: str,
    k: int | None = None,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> Tuple[str, List[Document]]:
    retriever = get_retriever(collection, k=k)
    retrieved_docs = retriever.invoke(question)
    llm = _require_llm(provider, api_key, model)

    chain = (
        RunnableParallel(
            context=lambda _: _format_docs(retrieved_docs),
            question=RunnablePassthrough(),
        )
        | _prompt
        | llm
        | StrOutputParser()
    )

    answer = chain.invoke(question)
    return answer, retrieved_docs


def answer_question_stream(
    question: str,
    collection: str,
    k: int | None = None,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> Tuple[Generator[str, None, None], List[Document]]:
    retriever = get_retriever(collection, k=k)
    retrieved_docs = retriever.invoke(question)
    llm = _require_llm(provider, api_key, model)

    chain = (
        RunnableParallel(
            context=lambda _: _format_docs(retrieved_docs),
            question=RunnablePassthrough(),
        )
        | _prompt
        | llm
        | StrOutputParser()
    )

    token_stream = chain.stream(question)
    return token_stream, retrieved_docs
