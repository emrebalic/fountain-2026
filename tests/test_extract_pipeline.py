"""M3: demo belgelerinden LLM ile çıkarılan veri motora verilince SPEC §6 sonuçları çıkar.

Önbellekten (USE_CACHE=1) çalışır; önbellek yoksa atlanır. Önbelleği doldurmak için:
    uv run python scripts/warm_cache.py
"""

from datetime import date
from decimal import Decimal

import pytest

from mutabik import config
from mutabik.engine.summary import vaka_hesapla
from mutabik.extract.extractor import vaka_yukle
from mutabik.llm.client import OnbellekteYok

BUGUN = date(2026, 11, 28)


@pytest.fixture
def onbellekten(monkeypatch):
    monkeypatch.setenv("USE_CACHE", "1")


def yukle(kod):
    try:
        vaka, _ = vaka_yukle(config.DATA_DIR / kod)
    except OnbellekteYok as e:
        pytest.skip(str(e))
    return vaka


def test_vaka1_cikarimdan(onbellekten):
    v = yukle("vaka1_atlas_netorbit")
    s = vaka_hesapla(v, BUGUN)
    assert s.sla.birlesik_oran == Decimal("0.85")
    assert s.sla.ilk_yanit_oran == Decimal("0.9")
    assert s.sla.cozum_oran == Decimal("0.95")
    assert s.miktar_farki == Decimal("15000")
    assert s.sla_indirimi == Decimal("7425")
    assert s.dogru_net == Decimal("240075")
    assert s.fark_net == Decimal("22425")
    assert s.fark_brut == Decimal("26910")
    assert s.sure.fesih_ihbar_gun == 60
    assert s.kritik.son_bildirim == date(2026, 12, 2)
    assert s.kritik.kalan_gun == 4
    assert any(b.tur == "cakisma" for b in s.bulgular)


def test_vaka2_cikarimdan(onbellekten):
    v = yukle("vaka2_atlas_parlak")
    s = vaka_hesapla(v, BUGUN)
    assert s.faturalanan_net == Decimal("116840")
    assert s.onayli_net == Decimal("109880")
    assert s.fiyat_farki == Decimal("4200")
    assert s.belirsiz_bedel == Decimal("2760")
    assert s.fark_net == Decimal("6960")

    v.kabul_kayitlari = [k.onayla("İş sahibi") if k.durum == "belirsiz" else k for k in v.kabul_kayitlari]
    s2 = vaka_hesapla(v, BUGUN)
    assert s2.dogru_net == Decimal("112640")
    assert s2.fark_net == Decimal("4200")


@pytest.mark.parametrize("kod", ["kalkan_koruma", "mavi_sofra", "hizli_ekip"])
def test_diger_tedarikciler_cikarimi_demo_verisiyle_ayni(onbellekten, kod):
    """Belgelerden okunan veri, belgelerin üretildiği yapılandırılmış veriyle aynı sonucu verir."""
    from mutabik import demo_data

    v = yukle(kod)
    beklenen = vaka_hesapla(getattr(demo_data, kod)(), BUGUN)
    s = vaka_hesapla(v, BUGUN)
    assert (s.faturalanan_net, s.onayli_net, s.dogru_net, s.fark_net) == (
        beklenen.faturalanan_net, beklenen.onayli_net, beklenen.dogru_net, beklenen.fark_net)
    assert (s.sla.birlesik_oran if s.sla else None) == (beklenen.sla.birlesik_oran if beklenen.sla else None)
    assert s.kritik.son_bildirim == beklenen.kritik.son_bildirim
    assert all(k.belge for k in v.fatura_satirlari + v.kabul_kayitlari + v.fiyat_kurallari)


def test_kalkan_fiyat_cetveli_yanlis_satiri_yakalar(onbellekten):
    v = yukle("kalkan_koruma")
    assert len(v.fiyat_kurallari) == 4  # cetveldeki dört kalem
    s = vaka_hesapla(v, BUGUN)
    assert s.fiyat_farki == Decimal("6300")
    assert s.miktar_farki == 0
    b = next(b for b in s.bulgular if b.tur == "fiyat_farki")
    assert b.detay["alt_tur"] == "yanlis_fiyat" and b.detay["kalem"] == "Hafta sonu nöbeti"
