from __future__ import annotations

import pdfplumber

from app.ingestion.loaders.base import BaseLoader


class PDFLoader(BaseLoader):
    def load(self, file_path: str) -> str:
        pages = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)
        return "\n\n".join(pages)
