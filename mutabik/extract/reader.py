"""Belgeyi LLM'e verilecek içeriğe çevirir: PDF → sayfa numaralı metin, görüntü → base64."""

from __future__ import annotations

import base64
from pathlib import Path

from pypdf import PdfReader

GORUNTU_TURLERI = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def pdf_metni(yol: Path) -> str:
    sayfalar = []
    for i, sayfa in enumerate(PdfReader(yol).pages, start=1):
        sayfalar.append(f"--- Sayfa {i} ---\n{(sayfa.extract_text() or '').strip()}")
    return "\n\n".join(sayfalar)


def icerik_parcalari(yol: Path) -> list[dict]:
    """OpenAI mesaj içeriği parçaları (metin veya görüntü)."""
    uzanti = yol.suffix.lower()
    if uzanti == ".pdf":
        return [{"type": "text", "text": f"BELGE: {yol.name}\n\n{pdf_metni(yol)}"}]
    if uzanti in GORUNTU_TURLERI:
        b64 = base64.b64encode(yol.read_bytes()).decode("ascii")
        return [
            {"type": "text", "text": f"BELGE (taranmış görüntü): {yol.name}"},
            {"type": "image_url", "image_url": {"url": f"data:{GORUNTU_TURLERI[uzanti]};base64,{b64}"}},
        ]
    if uzanti in {".txt", ".md"}:
        return [{"type": "text", "text": f"BELGE: {yol.name}\n\n{yol.read_text(encoding='utf-8')}"}]
    raise ValueError(f"Desteklenmeyen belge türü: {yol.name}")
