"""Belge → doğrulanmış Pydantic kayıtları → Vaka."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ValidationError

from mutabik import config
from mutabik.extract.prompts import sistem_istemi
from mutabik.extract.reader import icerik_parcalari
from mutabik.llm.client import LLMHatasi, chat, json_ayikla
from mutabik.models import (
    DestekTalebi,
    FaturaSatiri,
    FiyatKurali,
    KabulKaydi,
    SlaKurali,
    SureAlani,
    Vaka,
    Yukumluluk,
)


class BelgeCiktisi(BaseModel):
    fiyat_kurallari: list[FiyatKurali] = []
    sla_kurallari: list[SlaKurali] = []
    sure_alanlari: list[SureAlani] = []
    yukumlulukler: list[Yukumluluk] = []
    fatura_satirlari: list[FaturaSatiri] = []
    kabul_kayitlari: list[KabulKaydi] = []
    destek_talepleri: list[DestekTalebi] = []

    def insan_onaylarini_temizle(self) -> "BelgeCiktisi":
        """Model hiçbir kaydı 'insan onaylı' işaretleyemez; bu yalnızca arayüzden gelir."""
        temiz = {
            ad: [
                type(k).model_validate({**k.model_dump(), "insan_onayi": False, "belirsiz": False})
                for k in liste
            ]
            for ad, liste in self.__dict__.items()
        }
        return BelgeCiktisi(**temiz)


class BelgeTanimi(BaseModel):
    dosya: str
    tur: str  # sozlesme | ek_protokol | fatura | kabul | destek | saha_fisi
    ad: str


class VakaManifesti(BaseModel):
    kod: str
    ad: str
    musteri: str
    tedarikci: str
    kalem: str
    birim: str
    donem_baslangic: date
    donem_bitis: date
    belgeler: list[BelgeTanimi]


def manifest_oku(klasor: Path) -> VakaManifesti:
    return VakaManifesti.model_validate_json((klasor / "vaka.json").read_text(encoding="utf-8"))


def belge_cikar(yol: Path, tur: str, kalem: str, birim: str) -> BelgeCiktisi:
    """Belgeyi okur; JSON + Pydantic doğrulaması başarısızsa hatayla bir kez yeniden dener."""
    mesajlar = [
        {"role": "system", "content": sistem_istemi(tur, kalem, birim)},
        {"role": "user", "content": icerik_parcalari(yol)},
    ]
    son_hata = None
    for deneme in range(2):
        yanit = chat(mesajlar, config.model_extract(), etiket=f"cikar:{yol.parent.name}/{yol.name}:{deneme}")
        try:
            return BelgeCiktisi.model_validate(json_ayikla(yanit.icerik)).insan_onaylarini_temizle()
        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            son_hata = e
            mesajlar = mesajlar + [
                {"role": "assistant", "content": yanit.icerik},
                {
                    "role": "user",
                    "content": f"Çıktın şemaya uymadı: {str(e)[:1500]}\nYalnızca düzeltilmiş JSON'u döndür.",
                },
            ]
    raise LLMHatasi(f"{yol.name} okunamadı: {son_hata}")


def _kaynak_adlandir(c: BelgeCiktisi, b: BelgeTanimi) -> BelgeCiktisi:
    """Model kaynağa dosya adını yazdıysa ('ek_protokol_2.pdf, Madde 1') belgenin görünen adını koy."""
    for liste in c.__dict__.values():
        for k in liste:
            kaynak = k.kaynak.strip()
            if kaynak.lower().startswith(b.dosya.lower()):
                kalan = kaynak[len(b.dosya):].lstrip(" ,:-–")
                k.kaynak = f"{b.ad}, {kalan}" if kalan else b.ad
            elif b.dosya.lower() not in kaynak.lower() and not kaynak.lower().startswith(b.ad.lower()[:6]):
                k.kaynak = f"{b.ad} — {kaynak}"
    return c


def _ayni_kabul(a: KabulKaydi, b: KabulKaydi) -> bool:
    return (a.kalem, a.miktar, a.baslangic, a.bitis) == (b.kalem, b.miktar, b.baslangic, b.bitis)


def vaka_yukle(klasor: Path, ilerleme=None) -> tuple[Vaka, dict[str, BelgeCiktisi]]:
    """Vaka klasöründeki tüm belgeleri okur ve tek bir Vaka'da birleştirir."""
    man = manifest_oku(klasor)
    vaka = Vaka(
        kod=man.kod,
        ad=man.ad,
        musteri=man.musteri,
        tedarikci=man.tedarikci,
        donem_baslangic=man.donem_baslangic,
        donem_bitis=man.donem_bitis,
        belgeler=[b.dosya for b in man.belgeler],
    )
    ciktilar: dict[str, BelgeCiktisi] = {}
    for i, b in enumerate(man.belgeler):
        if ilerleme:
            ilerleme(i, len(man.belgeler), b.ad)
        c = _kaynak_adlandir(belge_cikar(klasor / b.dosya, b.tur, man.kalem, man.birim), b)
        ciktilar[b.dosya] = c
        vaka.fiyat_kurallari += c.fiyat_kurallari
        vaka.sla_kurallari += c.sla_kurallari
        vaka.sure_alanlari += c.sure_alanlari
        vaka.yukumlulukler += c.yukumlulukler
        vaka.fatura_satirlari += c.fatura_satirlari
        vaka.destek_talepleri += c.destek_talepleri
        for k in c.kabul_kayitlari:
            # Saha fişindeki basılı satır hizmet kabulünde zaten varsa iki kez sayılmaz.
            if b.tur == "saha_fisi" and any(_ayni_kabul(k, m) for m in vaka.kabul_kayitlari):
                continue
            vaka.kabul_kayitlari.append(k)
    return vaka, ciktilar
