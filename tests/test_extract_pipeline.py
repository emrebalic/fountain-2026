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
    v = yukle("vaka2_yildiz_parlak")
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
