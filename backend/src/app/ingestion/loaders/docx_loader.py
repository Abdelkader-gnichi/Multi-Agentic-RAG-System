from __future__ import annotations

import docx

from app.ingestion.loaders.base import BaseLoader


class DocxLoader(BaseLoader):
    def load(self, file_path: str) -> str:
        doc = docx.Document(file_path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs)
