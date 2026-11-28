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
                onaylayan="Murat Kaya (BT Operasyon)",
                durum="onayli",
                kaynak="Hizmet kabul formu Kasım 2026",
                guven=0.97,
            )
        ],
        destek_talepleri=vaka1_talepleri(),
    )


def vaka2() -> Vaka:
    return Vaka(
        kod="vaka2_yildiz_parlak",
        ad="Yıldız AVM / Parlak Tesis Hizmetleri — temizlik",
        musteri="Yıldız AVM İşletmeciliği A.Ş.",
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
                onaylayan="Elif Demir (Tesis Müdürü)",
                durum="onayli",
                kaynak="Hizmet kabul formu Kasım 2026, satır 1",
                guven=0.97,
            ),
            KabulKaydi(
                kalem="Temizlik",
                miktar=Decimal("64"),
                baslangic=date(2026, 11, 16),
                bitis=date(2026, 11, 30),
                onaylayan="Elif Demir (Tesis Müdürü)",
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
