"""M2: demo belgeleri var ve Türkçe karakterler geri okunabiliyor."""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from pypdf import PdfReader

from mutabik.demo_data import gecmis_netorbit
from mutabik.models import Gecmis

DATA = Path(__file__).resolve().parent.parent / "data"


def metin(yol: Path) -> str:
    # Satır kırılmalarını tek boşluğa indir (paragraflar PDF'de satırlara bölünür)
    return " ".join(" ".join(p.extract_text() for p in PdfReader(yol).pages).split())


@pytest.mark.parametrize(
    "dosya, beklenenler",
    [
        ("vaka1_atlas_netorbit/ana_sozlesme.pdf", ["1.250 TL/saat", "15 dakika", "240 dakika", "%95", "%3", "31.01.2027", "30 gün", "12 ay", "BİLGİ", "ş"]),
        ("vaka1_atlas_netorbit/ek_protokol_2.pdf", ["9. maddesindeki fesih bildirim süresi", "60 gün"]),
        ("vaka1_atlas_netorbit/fatura_2026_11.pdf", ["210 saat", "262.500,00", "315.000,00"]),
        ("vaka1_atlas_netorbit/hizmet_kabul_2026_11.pdf", ["198 saat", "Onaylandı"]),
        ("vaka1_atlas_netorbit/destek_kayitlari_2026_11.pdf", ["NO-1101", "NO-1120"]),
        ("vaka2_atlas_parlak/ana_sozlesme.pdf", ["850 TL/vardiya"]),
        ("vaka2_atlas_parlak/ek_protokol_1.pdf", ["16.11.2026", "920 TL/vardiya"]),
        ("vaka2_atlas_parlak/fatura_2026_11.pdf", ["127 vardiya", "116.840,00"]),
        ("vaka2_atlas_parlak/hizmet_kabul_2026_11.pdf", ["01–15.11.2026", "60", "64"]),
        ("kalkan_koruma/ek1_fiyat_cetveli.pdf", ["EK-1 FİYAT CETVELİ", "780,00", "860,00", "940,00", "1.150,00"]),
        ("kalkan_koruma/fatura_2026_11.pdf", ["Hafta sonu nöbeti", "1.150,00", "196.900,00"]),
        ("kalkan_koruma/nobet_cizelgesi_2026_11.pdf", ["Gündüz nöbeti", "120", "Onaylandı"]),
        ("kalkan_koruma/olay_kayitlari_2026_11.pdf", ["KK-001", "KK-050"]),
        ("mavi_sofra/fatura_2026_11.pdf", ["2.050 öğün", "420.250,00"]),
        ("mavi_sofra/ogun_sayimi_2026_11.pdf", ["520", "525", "2.050"]),
        ("hizli_ekip/ana_sozlesme.pdf", ["140,00", "260,00", "30 dakika", "180 dakika"]),
        ("hizli_ekip/acil_teslimatlar_2026_11.pdf", ["HE-001", "HE-025"]),
    ],
)
def test_pdf_icerik(dosya, beklenenler):
    yol = DATA / dosya
    assert yol.exists(), f"{dosya} yok; scripts/generate_demo_docs.py çalıştırın"
    m = metin(yol)
    for b in beklenenler:
        assert b in m, f"{dosya}: '{b}' bulunamadı"


def test_saha_fisi_var():
    assert (DATA / "vaka2_atlas_parlak" / "saha_fisi.png").stat().st_size > 50_000


def test_gecmis_json_demo_ile_ayni():
    g = Gecmis.model_validate_json((DATA / "gecmis_netorbit.json").read_text(encoding="utf-8"))
    beklenen = gecmis_netorbit()
    assert [(a.ay, a.birlesik_sla, a.kanitsiz_saat) for a in g.aylar] == [
        (a.ay, a.birlesik_sla, a.kanitsiz_saat) for a in beklenen.aylar
    ]
    assert g.sla_hedef == Decimal("0.95")
