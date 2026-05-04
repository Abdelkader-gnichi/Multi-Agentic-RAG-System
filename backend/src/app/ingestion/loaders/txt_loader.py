from __future__ import annotations

import chardet

from app.ingestion.loaders.base import BaseLoader


class TxtLoader(BaseLoader):
    def load(self, file_path: str) -> str:
        with open(file_path, "rb") as f:
            raw = f.read()
        detected = chardet.detect(raw)
        encoding = detected.get("encoding") or "utf-8"
        return raw.decode(encoding, errors="replace")
