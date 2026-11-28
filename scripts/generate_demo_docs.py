"""SPEC §5'teki sentetik demo belgelerini üretir.

Rakamlar `mutabik/demo_data.py` ile birebir aynıdır. Çalıştırma:
    uv run python scripts/generate_demo_docs.py
Tüm şirket adları ve rakamlar demo için uydurulmuştur.
"""

from __future__ import annotations

import json
import random
import sys
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mutabik.demo_data import GECMIS_NETORBIT, VAKA1_TALEP_SURELERI, vaka1_talepleri  # noqa: E402
from mutabik.engine.money import brut, kdv, tl  # noqa: E402

DATA = ROOT / "data"
FONT_DIRLERI = [ROOT / "assets" / "fonts", Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu")]


def font_bul(*adlar: str) -> Path:
    for d in FONT_DIRLERI:
        for ad in adlar:
            p = d / ad
            if p.exists():
                return p
    raise FileNotFoundError(f"Font bulunamadı: {adlar}. assets/fonts/ altına ekleyin.")


pdfmetrics.registerFont(TTFont("Govde", str(font_bul("DejaVuSans.ttf", "arial.ttf"))))
pdfmetrics.registerFont(TTFont("GovdeKalin", str(font_bul("DejaVuSans-Bold.ttf", "arialbd.ttf"))))

S_BASLIK = ParagraphStyle("baslik", fontName="GovdeKalin", fontSize=14, leading=18, alignment=TA_CENTER, spaceAfter=10)
S_ALT = ParagraphStyle("alt", fontName="Govde", fontSize=9, leading=12, alignment=TA_CENTER, textColor=colors.grey)
S_MADDE = ParagraphStyle("madde", fontName="GovdeKalin", fontSize=10.5, leading=14, spaceBefore=8)
S_METIN = ParagraphStyle("metin", fontName="Govde", fontSize=10, leading=14)
S_KUCUK = ParagraphStyle("kucuk", fontName="Govde", fontSize=8.5, leading=11, textColor=colors.grey)


def para(x) -> str:
    metin = f"{tl(x):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return metin


def pdf_yaz(yol: Path, ogeler: list) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(yol), pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
        title=yol.stem, author="Mutabık demo (sentetik)",
    )
    doc.build(ogeler + [Spacer(1, 18), Paragraph("Bu belge demo amaçlı sentetik veridir.", S_KUCUK)])


def tablo(satirlar: list[list], genislikler: list[float], baslik_satiri: bool = True) -> Table:
    t = Table(satirlar, colWidths=[g * cm for g in genislikler], repeatRows=1 if baslik_satiri else 0)
    stil = [
        ("FONTNAME", (0, 0), (-1, -1), "Govde"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    if baslik_satiri:
        stil += [("FONTNAME", (0, 0), (-1, 0), "GovdeKalin"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE"))]
    t.setStyle(TableStyle(stil))
    return t


def maddeler(liste: list[tuple[str, str]]) -> list:
    out = []
    for no, metin in liste:
        out.append(Paragraph(no, S_MADDE))
        out.append(Paragraph(metin, S_METIN))
    return out


def imza(sol: str, sag: str) -> Table:
    t = Table([[sol, sag], ["İmza / Kaşe", "İmza / Kaşe"]], colWidths=[8 * cm, 8 * cm])
    t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "Govde"), ("FONTSIZE", (0, 0), (-1, -1), 9),
                           ("TOPPADDING", (0, 0), (-1, -1), 14), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    return t


# ---------------------------------------------------------------- Vaka 1

def vaka1_belgeleri() -> None:
    d = DATA / "vaka1_atlas_netorbit"

    pdf_yaz(d / "ana_sozlesme.pdf", [
        Paragraph("BİLGİ TEKNOLOJİLERİ DESTEK HİZMET SÖZLEŞMESİ", S_BASLIK),
        Paragraph("Sözleşme No: AL-NB-2025-014 · İmza tarihi: 20.01.2025", S_ALT),
        *maddeler([
            ("Madde 1 — Taraflar",
             "Bu sözleşme, Atlas Lojistik A.Ş. (“Müşteri”) ile NetOrbit Bilişim Hizmetleri Ltd. Şti. "
             "(“Tedarikçi”) arasında aşağıdaki şartlarla akdedilmiştir."),
            ("Madde 2 — Konu",
             "Tedarikçi, Müşteri'nin genel müdürlük ve depo lokasyonlarındaki son kullanıcı ve sunucu "
             "altyapısı için uzaktan ve yerinde BT destek hizmeti verir."),
            ("Madde 4 — Ücret ve ödeme",
             "4.1. BT destek hizmetinin birim fiyatı <b>1.250 TL/saat</b>'tir (KDV hariç).<br/>"
             "4.2. Faturalama aylık yapılır; faturalanan saat, Müşteri'nin onayladığı aylık hizmet kabul "
             "formundaki saati aşamaz.<br/>"
             "4.3. KDV yürürlükteki oran üzerinden ayrıca faturalanır."),
            ("Madde 7 — Hizmet seviyesi (SLA)",
             "7.1. Her destek talebi için hedefler: ilk yanıt en geç <b>15 dakika</b>, çözüm en geç "
             "<b>240 dakika</b>.<br/>"
             "7.2. SLA performansı aylık ve <b>birleşik</b> olarak ölçülür: bir talep ancak ilk yanıt ve "
             "çözüm hedeflerinin ikisini de tutarsa başarılı sayılır. Aylık birleşik SLA oranı "
             "<b>%95</b>'in altında kalırsa, o ayın net hizmet bedelinden <b>%3</b> indirim uygulanır ve "
             "indirim ilgili ayın faturasına yansıtılır."),
            ("Madde 8 — Raporlama",
             "Tedarikçi, her ayın 5. gününe kadar önceki aya ait destek kayıtlarını ve SLA raporunu Müşteri'ye sunar."),
            ("Madde 9 — Süre ve fesih",
             "Sözleşme 01.02.2025'te yürürlüğe girer ve <b>31.01.2027</b>'de sona erer. Taraflardan biri "
             "sona erme tarihinden en az <b>30 gün</b> önce yazılı fesih bildiriminde bulunmadıkça "
             "sözleşme aynı şartlarla <b>12 ay</b> süreyle kendiliğinden yenilenir."),
        ]),
        Spacer(1, 20),
        imza("Atlas Lojistik A.Ş.", "NetOrbit Bilişim Hizmetleri Ltd. Şti."),
    ])

    pdf_yaz(d / "ek_protokol_2.pdf", [
        Paragraph("EK PROTOKOL 2", S_BASLIK),
        Paragraph("AL-NB-2025-014 sayılı BT Destek Hizmet Sözleşmesi'ne ektir · Tarih: 15.09.2026", S_ALT),
        *maddeler([
            ("Madde 1",
             "Ana sözleşmenin 9. maddesindeki fesih bildirim süresi <b>60 gün</b> olarak değiştirilmiştir."),
            ("Madde 2",
             "Ana sözleşmenin bu protokolle değiştirilmeyen tüm hükümleri aynen geçerlidir."),
        ]),
        Spacer(1, 20),
        imza("Atlas Lojistik A.Ş.", "NetOrbit Bilişim Hizmetleri Ltd. Şti."),
    ])

    net = Decimal(210) * Decimal(1250)
    pdf_yaz(d / "fatura_2026_11.pdf", [
        Paragraph("NetOrbit Bilişim Hizmetleri Ltd. Şti.", S_BASLIK),
        Paragraph("FATURA · No: NB-2026-1187 · Tarih: 30.11.2026 · Alıcı: Atlas Lojistik A.Ş.", S_ALT),
        Spacer(1, 10),
        tablo([
            ["#", "Açıklama", "Dönem", "Miktar", "Birim fiyat (TL)", "Tutar (TL)"],
            ["1", "BT destek hizmeti", "01–30.11.2026", "210 saat", para(1250), para(net)],
        ], [0.8, 4.4, 2.8, 2.0, 2.8, 2.8]),
        Spacer(1, 10),
        tablo([
            ["Ara toplam (net)", para(net)],
            ["KDV %20", para(kdv(net))],
            ["Genel toplam", para(brut(net))],
        ], [12.8, 2.8], baslik_satiri=False),
        Spacer(1, 8),
        Paragraph("Ödeme vadesi: 30 gün. IBAN bilgisi sözleşmede kayıtlıdır.", S_KUCUK),
    ])

    pdf_yaz(d / "hizmet_kabul_2026_11.pdf", [
        Paragraph("HİZMET KABUL FORMU", S_BASLIK),
        Paragraph("Atlas Lojistik A.Ş. · Tedarikçi: NetOrbit Bilişim · Dönem: Kasım 2026", S_ALT),
        Spacer(1, 10),
        tablo([
            ["Hizmet", "Dönem", "Kabul edilen miktar", "Durum"],
            ["BT destek hizmeti", "01–30.11.2026", "198 saat", "Onaylandı"],
        ], [4.5, 3.5, 4.0, 3.5]),
        Spacer(1, 12),
        Paragraph("Onaylayan: Can Ersoy, BT Operasyon Müdürü · Onay tarihi: 30.11.2026", S_METIN),
        Paragraph("Not: 12 saatlik bölüm için tedarikçi tarafından iş kaydı sunulmamıştır.", S_KUCUK),
    ])

    satirlar = [["#", "Talep No", "Açılış", "İlk yanıt", "Çözüm"]]
    for i, t in enumerate(vaka1_talepleri(), start=1):
        satirlar.append([str(i), t.id, f"{t.acilis:%d.%m.%Y %H:%M}", f"{t.ilk_yanit:%d.%m.%Y %H:%M}",
                         f"{t.cozum:%d.%m.%Y %H:%M}"])
    assert len(VAKA1_TALEP_SURELERI) == 20
    pdf_yaz(d / "destek_kayitlari_2026_11.pdf", [
        Paragraph("DESTEK TALEP KAYITLARI — KASIM 2026", S_BASLIK),
        Paragraph("Kaynak: NetOrbit servis masası dışa aktarımı · Müşteri: Atlas Lojistik A.Ş.", S_ALT),
        Spacer(1, 8),
        tablo(satirlar, [0.8, 2.4, 3.8, 3.8, 3.8]),
    ])


# ---------------------------------------------------------------- Vaka 2

def vaka2_belgeleri() -> None:
    d = DATA / "vaka2_yildiz_parlak"

    pdf_yaz(d / "ana_sozlesme.pdf", [
        Paragraph("TEMİZLİK HİZMETİ ALIM SÖZLEŞMESİ", S_BASLIK),
        Paragraph("Sözleşme No: YA-PT-2025-031 · İmza tarihi: 25.08.2025", S_ALT),
        *maddeler([
            ("Madde 1 — Taraflar",
             "Atlas Lojistik A.Ş. (“Müşteri”) ile Parlak Tesis Hizmetleri A.Ş. (“Tedarikçi”)."),
            ("Madde 2 — Konu",
             "Tedarikçi, Müşteri'nin Gebze Depo tesisinin ortak alanlarında vardiya esaslı genel temizlik hizmeti verir. "
             "Bir vardiya 8 saatlik tek personel çalışmasıdır."),
            ("Madde 5 — Ücret",
             "5.1. Temizlik hizmetinin birim fiyatı <b>850 TL/vardiya</b>'dır (KDV hariç).<br/>"
             "5.2. Faturalama aylık yapılır ve Müşteri'nin onayladığı hizmet kabul kayıtlarına dayanır."),
            ("Madde 11 — Süre ve fesih",
             "Sözleşme 01.09.2025'te başlar ve <b>31.08.2027</b>'de sona erer. Sona erme tarihinden en az "
             "<b>60 gün</b> önce yazılı bildirim yapılmazsa <b>12 ay</b> uzar."),
        ]),
        Spacer(1, 20),
        imza("Atlas Lojistik A.Ş.", "Parlak Tesis Hizmetleri A.Ş."),
    ])

    pdf_yaz(d / "ek_protokol_1.pdf", [
        Paragraph("EK PROTOKOL 1", S_BASLIK),
        Paragraph("YA-PT-2025-031 sayılı Temizlik Hizmeti Alım Sözleşmesi'ne ektir · Tarih: 10.11.2026", S_ALT),
        *maddeler([
            ("Madde 1",
             "Ana sözleşmenin 5.1 maddesindeki birim fiyat, <b>16.11.2026</b> tarihinden itibaren "
             "<b>920 TL/vardiya</b> olarak uygulanır. Bu tarihten önce verilen hizmetler eski fiyattan faturalanır."),
            ("Madde 2", "Ana sözleşmenin diğer hükümleri aynen geçerlidir."),
        ]),
        Spacer(1, 20),
        imza("Atlas Lojistik A.Ş.", "Parlak Tesis Hizmetleri A.Ş."),
    ])

    net = Decimal(127) * Decimal(920)
    pdf_yaz(d / "fatura_2026_11.pdf", [
        Paragraph("Parlak Tesis Hizmetleri A.Ş.", S_BASLIK),
        Paragraph("FATURA · No: PT-2026-0458 · Tarih: 30.11.2026 · Alıcı: Atlas Lojistik A.Ş. (Gebze Depo)", S_ALT),
        Spacer(1, 10),
        tablo([
            ["#", "Açıklama", "Dönem", "Miktar", "Birim fiyat (TL)", "Tutar (TL)"],
            ["1", "Genel temizlik hizmeti", "01–30.11.2026", "127 vardiya", para(920), para(net)],
        ], [0.8, 4.4, 2.8, 2.2, 2.6, 2.8]),
        Spacer(1, 10),
        tablo([
            ["Ara toplam (net)", para(net)],
            ["KDV %20", para(kdv(net))],
            ["Genel toplam", para(brut(net))],
        ], [12.8, 2.8], baslik_satiri=False),
    ])

    pdf_yaz(d / "hizmet_kabul_2026_11.pdf", [
        Paragraph("HİZMET KABUL KAYDI", S_BASLIK),
        Paragraph("Atlas Lojistik · Gebze Depo · Tedarikçi: Parlak Tesis Hizmetleri · Dönem: Kasım 2026", S_ALT),
        Spacer(1, 10),
        tablo([
            ["#", "Hizmet", "Tarih aralığı", "Vardiya", "Durum"],
            ["1", "Genel temizlik", "01–15.11.2026", "60", "Onaylandı"],
            ["2", "Genel temizlik", "16–30.11.2026", "64", "Onaylandı"],
        ], [0.8, 4.0, 3.6, 2.4, 3.2]),
        Spacer(1, 12),
        Paragraph("Onaylayan: Zeynep Arslan, Gebze Depo Tesis Sorumlusu · Onay tarihi: 30.11.2026", S_METIN),
    ])

    saha_fisi(d / "saha_fisi.png")


def saha_fisi(yol: Path) -> None:
    """Taranmış görünümlü saha fişi: basılı başlık + el yazısıyla eklenmiş 3 vardiya, belirsiz imza."""
    rnd = random.Random(42)
    W, H = 1240, 1600
    img = Image.new("RGB", (W, H), (246, 243, 234))
    dr = ImageDraw.Draw(img)

    basili = ImageFont.truetype(str(font_bul("DejaVuSans.ttf", "arial.ttf")), 34)
    basili_k = ImageFont.truetype(str(font_bul("DejaVuSans-Bold.ttf", "arialbd.ttf")), 44)
    el = ImageFont.truetype(str(font_bul("Inkfree.ttf", "segoesc.ttf", "DejaVuSans-Oblique.ttf")), 52)
    el_k = ImageFont.truetype(str(font_bul("Inkfree.ttf", "segoesc.ttf", "DejaVuSans-Oblique.ttf")), 40)

    dr.text((80, 70), "PARLAK TESİS HİZMETLERİ", font=basili_k, fill=(30, 30, 30))
    dr.text((80, 130), "SAHA FİŞİ — Atlas Lojistik Gebze Depo", font=basili, fill=(30, 30, 30))
    dr.text((80, 180), "Dönem: 16–30 Kasım 2026        Fiş No: SF-1126", font=basili, fill=(30, 30, 30))
    dr.line((80, 240, W - 80, 240), fill=(60, 60, 60), width=3)

    # Basılı tablo
    y0 = 280
    sutunlar = [80, 560, 860, W - 80]
    basliklar = ["Açıklama", "Tarih", "Vardiya"]
    for x, b in zip(sutunlar, basliklar):
        dr.text((x + 15, y0 + 12), b, font=basili, fill=(30, 30, 30))
    satirlar = [("Genel temizlik (planlı)", "16–30.11", "64")]
    for i in range(6):
        y = y0 + 70 * (i + 1)
        dr.line((80, y, W - 80, y), fill=(120, 120, 120), width=2)
    for x in sutunlar:
        dr.line((x, y0, x, y0 + 70 * 6), fill=(120, 120, 120), width=2)
    for i, (a, t, v) in enumerate(satirlar, start=1):
        y = y0 + 70 * i + 14
        dr.text((95, y), a, font=basili, fill=(30, 30, 30))
        dr.text((575, y), t, font=basili, fill=(30, 30, 30))
        dr.text((875, y), v, font=basili, fill=(30, 30, 30))

    # El yazısı ek satır (mavi tükenmez)
    mavi = (28, 52, 140)
    y = y0 + 70 * 2 + 6
    dr.text((95, y), "Ek temizlik (kat 2 tadilat)", font=el_k, fill=mavi)
    dr.text((575, y), "22-27-29.11", font=el_k, fill=mavi)
    dr.text((880, y - 6), "+3", font=el, fill=mavi)

    dr.text((80, 820), "Not:", font=basili, fill=(30, 30, 30))
    dr.text((180, 808), "ek 3 vardiya talep üzerine yapıldı", font=el_k, fill=mavi)

    # İmza alanı: karalanmış, okunaksız
    dr.text((80, 1180), "Müşteri onayı (Ad Soyad / İmza):", font=basili, fill=(30, 30, 30))
    x, yy = 620, 1200
    noktalar = []
    for _ in range(40):
        x += rnd.randint(4, 14)
        yy += rnd.randint(-22, 22)
        yy = max(1150, min(1250, yy))
        noktalar.append((x, yy))
    dr.line(noktalar, fill=mavi, width=4, joint="curve")
    dr.text((640, 1270), "?", font=el, fill=(28, 52, 140))
    dr.line((600, 1300, W - 80, 1300), fill=(120, 120, 120), width=2)

    # Tarama etkisi: hafif döndürme, bulanıklık, gren
    img = img.rotate(-1.4, resample=Image.BICUBIC, expand=False, fillcolor=(235, 232, 222))
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    piksel = img.load()
    for _ in range(9000):
        px, py = rnd.randrange(W), rnd.randrange(H)
        r, g, b = piksel[px, py]
        n = rnd.randint(-35, 10)
        piksel[px, py] = (max(0, r + n), max(0, g + n), max(0, b + n))
    yol.parent.mkdir(parents=True, exist_ok=True)
    img.save(yol, optimize=True)


# ---------------------------------------------------------------- Geçmiş

def gecmis() -> None:
    veri = {
        "tedarikci": "NetOrbit Bilişim",
        "sla_hedef": "0.95",
        "birim_fiyat": "1250",
        "kaynak": "NetOrbit aylık SLA raporları ve hizmet kabul formları, Haziran–Kasım 2026",
        "aylar": [
            {"ay": ay, "birlesik_sla": str(Decimal(sla) / 100), "kanitsiz_saat": str(saat)}
            for ay, (sla, saat) in GECMIS_NETORBIT.items()
        ],
    }
    (DATA / "gecmis_netorbit.json").write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    vaka1_belgeleri()
    vaka2_belgeleri()
    gecmis()
    for p in sorted(DATA.rglob("*")):
        if p.is_file() and "cache" not in p.parts and "state" not in p.parts:
            print(p.relative_to(ROOT))
