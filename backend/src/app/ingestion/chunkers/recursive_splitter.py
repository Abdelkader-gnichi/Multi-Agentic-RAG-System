from __future__ import annotations

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config.settings import settings

_tokenizer = tiktoken.get_encoding("cl100k_base")


def _tiktoken_len(text: str) -> int:
    return len(_tokenizer.encode(text))


# Department-specific chunk sizes (characters)
_DEPT_CHUNK_SIZES: dict[str, int] = {
    "factory_safety": 500,
    "onboarding": 1000,
    "maintenance": 600,
}


def get_splitter(department: str | None = None) -> RecursiveCharacterTextSplitter:
    chunk_size = _DEPT_CHUNK_SIZES.get(department or "", settings.rag.chunk_size)
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=settings.rag.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        length_function=_tiktoken_len,
        add_start_index=True,
    )


def split_text(text: str, department: str | None = None) -> list[dict]:
    """Split text into chunks. Returns list of {content, start_index, token_count}."""
    splitter = get_splitter(department)
    docs = splitter.create_documents([text])
    return [
        {
            "content": doc.page_content,
            "start_index": doc.metadata.get("start_index", 0),
            "token_count": _tiktoken_len(doc.page_content),
            "char_count": len(doc.page_content),
        }
        for doc in docs
    ]
