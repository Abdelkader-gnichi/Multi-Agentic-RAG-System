from __future__ import annotations

import os

from app.ingestion.loaders.base import BaseLoader
from app.ingestion.loaders.docx_loader import DocxLoader
from app.ingestion.loaders.pdf_loader import PDFLoader
from app.ingestion.loaders.txt_loader import TxtLoader


def get_loader(file_path: str) -> BaseLoader:
    ext = os.path.splitext(file_path)[1].lower()
    match ext:
        case ".pdf":
            return PDFLoader()
        case ".docx" | ".doc":
            return DocxLoader()
        case ".txt" | ".md":
            return TxtLoader()
        case _:
            raise ValueError(f"Unsupported file type: {ext}")
