"""Bulgu açıklaması (SPEC §4.3): LLM bulguyu kaynaklarıyla kısa Türkçe anlatır, yeni rakam üretmez.

Çıktıdaki her sayı girdide geçmiyorsa açıklama reddedilir ve motorun şablon metni kullanılır.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

from mutabik import config
from mutabik.llm.client import LLMHatasi, chat
from mutabik.models import Bulgu

SISTEM = """Sen bir fatura denetim asistanısın. Sana bir denetim bulgusunun JSON'u verilecek.
Muhasebe ve Satın Alma ekibi için 2–3 cümlelik, sade ve kaynak gösteren Türkçe bir açıklama yaz.

KURALLAR
- Yalnızca girdide geçen rakamları kullan. Yeni rakam, oran, tarih veya toplam üretme; hesap yapma.
- Rakamları girdideki biçimiyle yaz (örn. "15.000 TL", "%85", "02.12.2026").
- Kaynağı belirt (örn. "Ana sözleşme Madde 7.2'ye göre").
- Ne yapılması gerektiğini bir cümleyle söyle (örn. düzeltme faturası istenmeli, iş sahibine sorulmalı).
- Yalnızca açıklama metnini yaz; başlık, madde işareti veya markdown kullanma."""

_SAYI = re.compile(r"\d[\d.,]*\d|\d")


def _degerler(metin: str) -> set[Decimal]:
    """Metindeki sayıları hem Türkçe (1.250,50) hem İngilizce (1250.50) yorumla normalize eder."""
    out: set[Decimal] = set()
    for t in _SAYI.findall(metin):
        adaylar = {
            t.replace(".", "").replace(",", "."),  # TR
            t.replace(",", ""),  # EN
            t.replace(".", "").replace(",", ""),  # yalın rakam dizisi (tarih vb.)
        }
        for a in adaylar:
            try:
                out.add(Decimal(a).normalize())
            except InvalidOperation:
                pass
        for parca in re.split(r"[.,]", t):  # 02.12.2026 → 2, 12, 2026
            if parca:
                out.add(Decimal(parca).normalize())
    return out


def rakamlar_girdide_mi(cikti: str, girdi: str) -> bool:
    girdi_degerleri = _degerler(girdi)
    for t in _SAYI.findall(cikti):
        tr = t.replace(".", "").replace(",", ".")
        en = t.replace(",", "")
        try:
            adaylar = {Decimal(tr).normalize()}
        except InvalidOperation:
            adaylar = set()
        try:
            adaylar.add(Decimal(en).normalize())
        except InvalidOperation:
            pass
        if re.fullmatch(r"\d{1,2}\.\d{1,2}\.\d{4}", t):  # tarih
            adaylar = {Decimal(p).normalize() for p in t.split(".")}
            if not adaylar <= girdi_degerleri:
                return False
            continue
        if not adaylar & girdi_degerleri:
            return False
    return True


def bulgu_girdisi(b: Bulgu) -> str:
    return json.dumps(
        {
            "tur": b.tur,
            "baslik": b.baslik,
            "tutar_net": str(b.tutar_net) if b.tutar_net is not None else None,
            "motorun_aciklamasi": b.aciklama,
            "kaynaklar": b.kaynaklar,
            "detay": b.detay,
        },
        ensure_ascii=False,
    )


def aciklama_yaz(b: Bulgu) -> tuple[str, bool]:
    """(metin, llm_mi). LLM başarısızsa veya yeni rakam ürettiyse motorun metni döner."""
    girdi = bulgu_girdisi(b)
    try:
        y = chat(
            [{"role": "system", "content": SISTEM}, {"role": "user", "content": girdi}],
            config.model_text(),
            max_tokens=400,
            etiket=f"aciklama:{b.id}",
        )
    except LLMHatasi:
        return b.aciklama, False
    metin = y.icerik.strip()
    if not metin or not rakamlar_girdide_mi(metin, girdi):
        return b.aciklama, False
    return metin, True
