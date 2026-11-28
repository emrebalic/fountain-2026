"""SPEC §5'teki sentetik demo verisi, yapılandırılmış hâliyle.

Kabul testleri motoru bu girdilerle (LLM olmadan) çalıştırır. Belge üreten script
(`scripts/generate_demo_docs.py`) da aynı rakamları buradan alır; böylece PDF'ler ile
beklenen değerler hiçbir zaman ayrışmaz.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from mutabik.models import (
    CezaKademesi,
    DestekTalebi,
    FaturaSatiri,
    FiyatKurali,
    Gecmis,
    GecmisAy,
    KabulKaydi,
    SlaKurali,
    SureAlani,
    Vaka,
)

KASIM_BAS = date(2026, 11, 1)
KASIM_BIT = date(2026, 11, 30)

# --- Vaka 1: destek kayıtları ---
# (ilk yanıt dk, çözüm dk). T04 ve T11'de ilk yanıt gecikmeli, farklı bir talepte (T16) çözüm gecikmeli.
VAKA1_TALEP_SURELERI: list[tuple[int, int]] = [
    (8, 95), (12, 140), (6, 60), (21, 180), (9, 210),
    (14, 75), (5, 120), (11, 230), (7, 90), (13, 160),
    (19, 110), (10, 200), (4, 45), (15, 240), (9, 130),
    (12, 268), (6, 85), (8, 175), (11, 150), (7, 100),
]


def vaka1_talepleri() -> list[DestekTalebi]:
    talepler = []
    for i, (ilk, coz) in enumerate(VAKA1_TALEP_SURELERI, start=1):
        gun = 2 + (i - 1) * 27 // 20  # 2–28 Kasım arasına yay
        acilis = datetime(2026, 11, gun, 9 + (i % 7), 5 * (i % 6))
        talepler.append(
            DestekTalebi(
                id=f"NO-{1100 + i}",
                acilis=acilis,
                ilk_yanit=acilis + timedelta(minutes=ilk),
                cozum=acilis + timedelta(minutes=coz),
                kaynak=f"Destek kayıtları Kasım 2026, satır {i}",
                guven=0.98,
            )
        )
    return talepler


def vaka1() -> Vaka:
    return Vaka(
        kod="vaka1_atlas_netorbit",
        ad="Atlas Lojistik / NetOrbit Bilişim — BT destek",
        musteri="Atlas Lojistik A.Ş.",
        tedarikci="NetOrbit Bilişim",
        donem_baslangic=KASIM_BAS,
        donem_bitis=KASIM_BIT,
        fiyat_kurallari=[
            FiyatKurali(
                kalem="BT destek",
                birim="saat",
                birim_fiyat=Decimal("1250"),
                kaynak="Ana sözleşme, Madde 4.1",
                guven=0.97,
            )
        ],
        sla_kurallari=[
            SlaKurali(
                ilk_yanit_dk=15,
                cozum_dk=240,
                hedef_oran=Decimal("0.95"),
                hesaplama_yontemi="birlesik",
                ceza_kademeleri=[
                    CezaKademesi(esik_oran=Decimal("0.95"), indirim_orani=Decimal("0.03"))
                ],
                kaynak="Ana sözleşme, Madde 7.1–7.2",
                guven=0.95,
            )
        ],
        sure_alanlari=[
            SureAlani(alan="bitis", deger=date(2027, 1, 31), kaynak="Ana sözleşme, Madde 9", guven=0.97),
            SureAlani(alan="otomatik_yenileme_ay", deger=12, kaynak="Ana sözleşme, Madde 9", guven=0.95),
            SureAlani(alan="fesih_ihbar_gun", deger=30, kaynak="Ana sözleşme, Madde 9", guven=0.96),
            SureAlani(
                alan="fesih_ihbar_gun",
                deger=60,
                degistirdigi_madde="Ana sözleşme, Madde 9",
                kaynak="Ek Protokol 2, Madde 1",
                guven=0.96,
            ),
        ],
        fatura_satirlari=[
            FaturaSatiri(
                kalem="BT destek",
                miktar=Decimal("210"),
                birim="saat",
                birim_fiyat=Decimal("1250"),
                donem_baslangic=KASIM_BAS,
                donem_bitis=KASIM_BIT,
                kaynak="Fatura NB-2026-1187, satır 1",
                guven=0.98,
            )
        ],
        kabul_kayitlari=[
            KabulKaydi(
                kalem="BT destek",
                miktar=Decimal("198"),
                baslangic=KASIM_BAS,
                bitis=KASIM_BIT,
                onaylayan="Can Ersoy (BT Operasyon)",
                durum="onayli",
                kaynak="Hizmet kabul formu Kasım 2026",
                guven=0.97,
            )
        ],
        destek_talepleri=vaka1_talepleri(),
    )


def vaka2() -> Vaka:
    return Vaka(
        kod="vaka2_atlas_parlak",
        ad="Gebze Depo / Parlak Tesis Hizmetleri — temizlik",
        musteri="Atlas Lojistik A.Ş.",
        tedarikci="Parlak Tesis Hizmetleri",
        donem_baslangic=KASIM_BAS,
        donem_bitis=KASIM_BIT,
        fiyat_kurallari=[
            FiyatKurali(
                kalem="Temizlik",
                birim="vardiya",
                birim_fiyat=Decimal("850"),
                kaynak="Ana sözleşme, Madde 5.1",
                guven=0.97,
            ),
            FiyatKurali(
                kalem="Temizlik",
                birim="vardiya",
                birim_fiyat=Decimal("920"),
                gecerlilik_baslangic=date(2026, 11, 16),
                degistirdigi_madde="Ana sözleşme, Madde 5.1",
                kaynak="Ek Protokol 1, Madde 1",
                guven=0.96,
            ),
        ],
        sure_alanlari=[
            SureAlani(alan="bitis", deger=date(2027, 8, 31), kaynak="Ana sözleşme, Madde 11", guven=0.96),
            SureAlani(alan="otomatik_yenileme_ay", deger=12, kaynak="Ana sözleşme, Madde 11", guven=0.95),
            SureAlani(alan="fesih_ihbar_gun", deger=60, kaynak="Ana sözleşme, Madde 11", guven=0.96),
        ],
        fatura_satirlari=[
            FaturaSatiri(
                kalem="Temizlik",
                miktar=Decimal("127"),
                birim="vardiya",
                birim_fiyat=Decimal("920"),
                donem_baslangic=KASIM_BAS,
                donem_bitis=KASIM_BIT,
                kaynak="Fatura PT-2026-0458, satır 1",
                guven=0.98,
            )
        ],
        kabul_kayitlari=[
            KabulKaydi(
                kalem="Temizlik",
                miktar=Decimal("60"),
                baslangic=date(2026, 11, 1),
                bitis=date(2026, 11, 15),
                onaylayan="Zeynep Arslan (Gebze Depo)",
                durum="onayli",
                kaynak="Hizmet kabul formu Kasım 2026, satır 1",
                guven=0.97,
            ),
            KabulKaydi(
                kalem="Temizlik",
                miktar=Decimal("64"),
                baslangic=date(2026, 11, 16),
                bitis=date(2026, 11, 30),
                onaylayan="Zeynep Arslan (Gebze Depo)",
                durum="onayli",
                kaynak="Hizmet kabul formu Kasım 2026, satır 2",
                guven=0.97,
            ),
            KabulKaydi(
                kalem="Temizlik",
                miktar=Decimal("3"),
                baslangic=date(2026, 11, 16),
                bitis=date(2026, 11, 30),
                onaylayan=None,
                durum="belirsiz",
                kaynak="Saha fişi (el yazısı ek), 16–30 Kasım",
                guven=0.55,
            ),
        ],
    )


# --- Diğer üç tedarikçi (belgeleri scripts/generate_demo_docs.py bu verilerden üretir) ---


def _talepler(onek: str, n: int, gec: set[int], ilk_dk: int, coz_dk: int, kaynak: str) -> list[DestekTalebi]:
    """n kayıt; `gec` içindeki sıra numaralarında çözüm hedefi aşılır, diğerleri hedefte."""
    out = []
    for i in range(1, n + 1):
        acilis = datetime(2026, 11, 1 + (i - 1) * 28 // n, 8 + (i % 9), 7 * (i % 8))
        out.append(
            DestekTalebi(
                id=f"{onek}-{i:03d}",
                acilis=acilis,
                ilk_yanit=acilis + timedelta(minutes=max(1, ilk_dk - 3 - i % 5)),
                cozum=acilis + timedelta(minutes=coz_dk + 25 if i in gec else coz_dk - 10 - i % 20),
                kaynak=f"{kaynak}, satır {i}",
                guven=0.97,
            )
        )
    return out


def _sure(bitis: date, fesih_gun: int, madde: str) -> list[SureAlani]:
    kaynak = f"Ana sözleşme, Madde {madde}"
    return [
        SureAlani(alan="bitis", deger=bitis, kaynak=kaynak, guven=0.96),
        SureAlani(alan="otomatik_yenileme_ay", deger=12, kaynak=kaynak, guven=0.95),
        SureAlani(alan="fesih_ihbar_gun", deger=fesih_gun, kaynak=kaynak, guven=0.96),
    ]


def _sla(ilk: int, coz: int, kaynak: str) -> SlaKurali:
    return SlaKurali(ilk_yanit_dk=ilk, cozum_dk=coz, hedef_oran=Decimal("0.95"), hesaplama_yontemi="birlesik",
                     ceza_kademeleri=[CezaKademesi(esik_oran=Decimal("0.95"), indirim_orani=Decimal("0.03"))],
                     kaynak=kaynak, guven=0.95)


# Kalkan Koruma — Ek-1 Fiyat Cetveli: (kalem, birim, birim fiyat, kapsam)
KALKAN_CETVEL: list[tuple[str, str, int, str]] = [
    ("Gündüz nöbeti", "saat", 780, "Hafta içi 08.00–20.00 arası planlı nöbet"),
    ("Gece nöbeti", "saat", 860, "Hafta içi 20.00–08.00 arası planlı nöbet"),
    ("Hafta sonu nöbeti", "saat", 940, "Cumartesi, pazar ve resmi tatillerde planlı nöbet"),
    ("Ek devriye", "saat", 1150, "Müşterinin yazılı talebiyle, planlı nöbet dışında yapılan devriye"),
]
# Kasım: (kalem, kabul edilen saat, faturadaki birim fiyat). Hafta sonu satırı yanlışlıkla
# "Ek devriye" fiyatından (1.150 TL) faturalanmış; cetvele göre 940 TL olmalı → 30 × 210 = 6.300 TL.
KALKAN_KASIM: list[tuple[str, int, int]] = [
    ("Gündüz nöbeti", 120, 780),
    ("Gece nöbeti", 80, 860),
    ("Hafta sonu nöbeti", 30, 1150),
]


def kalkan_koruma() -> Vaka:
    return Vaka(
        kod="kalkan_koruma",
        ad="Ankara Aktarma / Kalkan Koruma — güvenlik",
        musteri="Atlas Lojistik A.Ş.",
        tedarikci="Kalkan Koruma",
        donem_baslangic=KASIM_BAS,
        donem_bitis=KASIM_BIT,
        fiyat_kurallari=[
            FiyatKurali(kalem=k, birim=b, birim_fiyat=Decimal(f), kaynak=f"Ek-1 Fiyat Cetveli, Satır {i}", guven=0.97)
            for i, (k, b, f, _) in enumerate(KALKAN_CETVEL, start=1)
        ],
        sla_kurallari=[_sla(10, 60, "Ana sözleşme, Madde 6.1–6.2")],
        sure_alanlari=_sure(date(2027, 3, 31), 30, "10"),
        fatura_satirlari=[
            FaturaSatiri(kalem=k, miktar=Decimal(m), birim="saat", birim_fiyat=Decimal(f), donem_baslangic=KASIM_BAS,
                         donem_bitis=KASIM_BIT, kaynak=f"Fatura KK-2026-0311, satır {i}", guven=0.98)
            for i, (k, m, f) in enumerate(KALKAN_KASIM, start=1)
        ],
        kabul_kayitlari=[
            KabulKaydi(kalem=k, miktar=Decimal(m), baslangic=KASIM_BAS, bitis=KASIM_BIT,
                       onaylayan="Selin Öztürk (Ankara Aktarma)", durum="onayli",
                       kaynak=f"Nöbet çizelgesi Kasım 2026, satır {i}", guven=0.97)
            for i, (k, m, _) in enumerate(KALKAN_KASIM, start=1)
        ],
        # 50 olayın 49'u hedefte → birleşik %98
        destek_talepleri=_talepler("KK", 50, {37}, 10, 60, "Olay kayıtları Kasım 2026"),
    )


# Mavi Sofra — haftalık öğün sayımı: (başlangıç günü, bitiş günü, öğün)
MAVI_SOFRA_FIYAT = 205
MAVI_SOFRA_HAFTALAR: list[tuple[int, int, int]] = [(1, 8, 520), (9, 15, 495), (16, 22, 510), (23, 30, 525)]


def mavi_sofra() -> Vaka:
    toplam = sum(o for _, _, o in MAVI_SOFRA_HAFTALAR)
    return Vaka(
        kod="mavi_sofra",
        ad="Gebze Depo / Mavi Sofra Yemek — personel yemeği",
        musteri="Atlas Lojistik A.Ş.",
        tedarikci="Mavi Sofra Yemek",
        donem_baslangic=KASIM_BAS,
        donem_bitis=KASIM_BIT,
        fiyat_kurallari=[FiyatKurali(kalem="Personel yemeği", birim="öğün", birim_fiyat=Decimal(MAVI_SOFRA_FIYAT),
                                     kaynak="Ana sözleşme, Madde 4.2", guven=0.97)],
        sure_alanlari=_sure(date(2027, 6, 30), 30, "12"),
        fatura_satirlari=[FaturaSatiri(kalem="Personel yemeği", miktar=Decimal(toplam), birim="öğün",
                                       birim_fiyat=Decimal(MAVI_SOFRA_FIYAT), donem_baslangic=KASIM_BAS,
                                       donem_bitis=KASIM_BIT, kaynak="Fatura MS-2026-1102, satır 1", guven=0.98)],
        kabul_kayitlari=[
            KabulKaydi(kalem="Personel yemeği", miktar=Decimal(o), baslangic=date(2026, 11, b), bitis=date(2026, 11, s),
                       onaylayan="Mert Doğan (Gebze Depo)", durum="onayli",
                       kaynak=f"Öğün sayım tablosu Kasım 2026, satır {i}", guven=0.97)
            for i, (b, s, o) in enumerate(MAVI_SOFRA_HAFTALAR, start=1)
        ],
    )


# Hızlı Ekip — fiyat tablosu (sözleşme Madde 3.1) ve Kasım teslimatları: (kalem, adet, birim fiyat)
HIZLI_EKIP_KASIM: list[tuple[str, int, int]] = [("Standart teslimat", 387, 140), ("Acil teslimat", 25, 260)]


def hizli_ekip() -> Vaka:
    return Vaka(
        kod="hizli_ekip",
        ad="Merkez Ofis / Hızlı Ekip Kurye — kurye",
        musteri="Atlas Lojistik A.Ş.",
        tedarikci="Hızlı Ekip Kurye",
        donem_baslangic=KASIM_BAS,
        donem_bitis=KASIM_BIT,
        fiyat_kurallari=[
            FiyatKurali(kalem=k, birim="teslimat", birim_fiyat=Decimal(f), kaynak="Ana sözleşme, Madde 3.1", guven=0.97)
            for k, _, f in HIZLI_EKIP_KASIM
        ],
        sla_kurallari=[_sla(30, 180, "Ana sözleşme, Madde 5.1–5.2")],
        sure_alanlari=_sure(date(2027, 12, 31), 30, "9"),
        fatura_satirlari=[
            FaturaSatiri(kalem=k, miktar=Decimal(m), birim="teslimat", birim_fiyat=Decimal(f), donem_baslangic=KASIM_BAS,
                         donem_bitis=KASIM_BIT, kaynak=f"Fatura HE-2026-0877, satır {i}", guven=0.98)
            for i, (k, m, f) in enumerate(HIZLI_EKIP_KASIM, start=1)
        ],
        kabul_kayitlari=[
            KabulKaydi(kalem=k, miktar=Decimal(m), baslangic=KASIM_BAS, bitis=KASIM_BIT,
                       onaylayan="Ebru Koç (Merkez Ofis BT)", durum="onayli",
                       kaynak=f"Teslimat kabul özeti Kasım 2026, satır {i}", guven=0.97)
            for i, (k, m, _) in enumerate(HIZLI_EKIP_KASIM, start=1)
        ],
        # Yalnızca acil gönderiler SLA'ya tabidir: 25 acil teslimatın 24'ü zamanında → %96
        destek_talepleri=_talepler("HE", 25, {12}, 30, 180, "Acil teslimat kayıtları Kasım 2026"),
    )


GECMIS_NETORBIT = {
    "2026-06": (97, 0),
    "2026-07": (94, 0),
    "2026-08": (92, 6),
    "2026-09": (90, 0),
    "2026-10": (88, 8),
    "2026-11": (85, 12),
}


def gecmis_netorbit() -> Gecmis:
    return Gecmis(
        tedarikci="NetOrbit Bilişim",
        sla_hedef=Decimal("0.95"),
        birim_fiyat=Decimal("1250"),
        aylar=[
            GecmisAy(ay=ay, birlesik_sla=Decimal(sla) / 100, kanitsiz_saat=Decimal(saat))
            for ay, (sla, saat) in GECMIS_NETORBIT.items()
        ],
    )
