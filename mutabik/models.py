"""Veri modelleri (SPEC §3).

Belgeden çıkarılan her kayıt `KaynakliKayit`tan türer: bir kaynağı (belge + madde/sayfa/satır)
ve bir güven puanı vardır. Güven 0.8'in altındaysa kayıt `belirsiz` olur ve insan onayı
gelene kadar hesaba girmez.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

GUVEN_ESIGI = 0.8


class KaynakliKayit(BaseModel):
    kaynak: str = Field(description="Belge + madde/sayfa/satır, örn. 'Ek Protokol 2, Madde 1'")
    guven: float = Field(ge=0, le=1)
    belirsiz: bool = False
    insan_onayi: bool = False
    onaylayan: str | None = None
    belge: str | None = Field(default=None, description="Kaydın okunduğu dosya (vaka klasörüne göre); kod doldurur")

    @model_validator(mode="after")
    def _guven_esigi(self):
        if self.insan_onayi:
            self.belirsiz = False
        elif self.guven < GUVEN_ESIGI:
            self.belirsiz = True
        return self

    def onayla(self, onaylayan: str):
        """İnsan onayıyla kaydı kesinleştirir (yeni nesne döner)."""
        return self.model_copy(
            update={"insan_onayi": True, "belirsiz": False, "onaylayan": onaylayan}
        )


# --- Kurallar (sözleşme ve ek protokollerden) ---


class FiyatKurali(KaynakliKayit):
    kalem: str
    birim: str  # saat / vardiya
    birim_fiyat: Decimal
    gecerlilik_baslangic: date | None = None
    gecerlilik_bitis: date | None = None
    degistirdigi_madde: str | None = None


class CezaKademesi(BaseModel):
    esik_oran: Decimal = Field(description="Oran bu değerin altındaysa kademe uygulanır")
    indirim_orani: Decimal


class SlaKurali(KaynakliKayit):
    ilk_yanit_dk: int
    cozum_dk: int
    hedef_oran: Decimal
    hesaplama_yontemi: Literal["birlesik", "hedef_bazli", "belirsiz"]
    donem: Literal["aylik"] = "aylik"
    ceza_kademeleri: list[CezaKademesi] = []


SureAlanAdi = Literal["baslangic", "bitis", "otomatik_yenileme_ay", "fesih_ihbar_gun"]


class SureAlani(KaynakliKayit):
    """Süre kuralının tek bir alanı. Belgeler arası çakışma bu düzeyde aranır."""

    alan: SureAlanAdi
    deger: date | int
    degistirdigi_madde: str | None = None


class SureKurali(BaseModel):
    """Çakışmalar çözüldükten sonra geçerli süre kuralı."""

    baslangic: date | None = None
    bitis: date
    otomatik_yenileme_ay: int | None = None
    fesih_ihbar_gun: int
    kaynaklar: dict[str, str] = {}


class Yukumluluk(KaynakliKayit):
    kim: str
    ne: str
    son_tarih: date | None = None


# --- Kanıtlar ---


class FaturaSatiri(KaynakliKayit):
    kalem: str
    miktar: Decimal
    birim: str
    birim_fiyat: Decimal
    donem_baslangic: date
    donem_bitis: date


class KabulKaydi(KaynakliKayit):
    kalem: str
    miktar: Decimal
    baslangic: date
    bitis: date
    durum: Literal["onayli", "belirsiz"] = "onayli"

    @model_validator(mode="after")
    def _durum(self):
        if self.insan_onayi:
            self.durum = "onayli"
        elif self.belirsiz or self.durum == "belirsiz":
            self.belirsiz = True
            self.durum = "belirsiz"
        return self

    def onayla(self, onaylayan: str):
        return self.model_copy(
            update={
                "insan_onayi": True,
                "belirsiz": False,
                "onaylayan": onaylayan,
                "durum": "onayli",
            }
        )


class DestekTalebi(KaynakliKayit):
    id: str
    acilis: datetime
    ilk_yanit: datetime | None = None
    cozum: datetime | None = None


# --- Vaka ---


class Vaka(BaseModel):
    kod: str
    ad: str
    musteri: str
    tedarikci: str
    donem_baslangic: date
    donem_bitis: date
    belgeler: list[str] = []
    fiyat_kurallari: list[FiyatKurali] = []
    sla_kurallari: list[SlaKurali] = []
    sure_alanlari: list[SureAlani] = []
    yukumlulukler: list[Yukumluluk] = []
    fatura_satirlari: list[FaturaSatiri] = []
    kabul_kayitlari: list[KabulKaydi] = []
    destek_talepleri: list[DestekTalebi] = []


# --- Geçmiş ---


class GecmisAy(BaseModel):
    ay: str  # "2026-06"
    birlesik_sla: Decimal  # oran, örn. 0.97
    kanitsiz_saat: Decimal


class Gecmis(BaseModel):
    tedarikci: str
    sla_hedef: Decimal
    birim_fiyat: Decimal
    aylar: list[GecmisAy]


# --- Çıktılar ---

BulguTuru = Literal[
    "miktar_farki", "fiyat_farki", "sla_indirimi", "cakisma", "kritik_tarih", "eksik_kanit"
]


class Bulgu(BaseModel):
    id: str
    tur: BulguTuru
    baslik: str
    tutar_net: Decimal | None = None
    aciklama: str
    kaynaklar: list[str] = []
    detay: dict = {}
    durum: Literal["acik", "beklemede", "cozuldu"] = "acik"


class TakipMesaji(BaseModel):
    id: str
    bulgu_id: str
    alici_rol: str
    soru: str
    kaynaklar: list[str] = []
    durum: Literal["taslak", "gonderildi", "cevaplandi"] = "taslak"
    cevap: str | None = None
    hedef_kayit: str | None = None  # sorulan kabul kaydının kaynağı
    acik_karar: Literal["onay", "ret"] | None = None  # iş sahibinin arayüzde açıkça seçtiği karar
    cevaplayan: str | None = None
    ajan_yorumu: str | None = None  # onay | ret | belirsiz
    sonuc: str | None = None
