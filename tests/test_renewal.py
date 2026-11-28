"""M7: yenileme önerisi (LLM'siz yollar)."""

from mutabik import config, renewal


def test_vaka1_gecmis_var():
    a = renewal.analiz("vaka1_atlas_netorbit")
    assert a.veri_yeterli and a.hedef_alti_ay_sayisi == 5


def test_vaka2_gecmis_yok():
    assert renewal.analiz("vaka2_yildiz_parlak") is None


def test_girdi_ozeti_motor_rakamlarini_tasir():
    o = renewal.girdi_ozeti(renewal.analiz("vaka1_atlas_netorbit"))
    assert o["aylik_birlesik_sla"]["Kasım 2026"] == "%85"
    assert o["kanitsiz_toplam"] == "26 saat × 1.250 TL = 32.500 TL"
    assert o["ardisik_dusus"] == "Temmuz 2026–Kasım 2026 arası her ay düşüş"


def test_llm_yoksa_sablon(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("USE_CACHE", "1")
    o = renewal.oneri_yaz(renewal.analiz("vaka1_atlas_netorbit"))
    assert not o.llm and "32.500 TL" in o.gerekce
