"""M5: takip ajanı araçları (LLM'siz). Vaka 2: belirsiz 3 vardiya sorulur, onaylanır, kalan fark 4.200 TL."""

from decimal import Decimal

import pytest

from mutabik import config
from mutabik.agent import runner, tools
from mutabik.demo_data import vaka2
from mutabik.engine.summary import vaka_hesapla
from mutabik.store import VakaDurumu


@pytest.fixture
def durum():
    return VakaDurumu(kod="vaka2_yildiz_parlak", vaka=vaka2())


def _sor_ve_gonder(durum) -> str:
    runner._sablon_taslaklar(durum)
    [m] = durum.mesajlar
    tools.gelen_kutusuna_gonder(durum, m.id, insan_onayi=True)
    return m.id


def _cevapla(durum, mesaj_id, cevap, karar):
    m = tools._mesaj(durum, mesaj_id)
    m.cevap, m.acik_karar, m.cevaplayan, m.durum = cevap, karar, "İş sahibi", "cevaplandi"


def test_vaka1_kanitsiz_saat_sorulur_ret_farki_kesinlestirir():
    from mutabik.demo_data import vaka1

    d = VakaDurumu(kod="vaka1_atlas_netorbit", vaka=vaka1(), is_sahibi="Can Ersoy")
    mid = _sor_ve_gonder(d)
    assert d.mesajlar[0].bulgu_id.startswith("miktar_farki:") and d.mesajlar[0].alici_rol == "Can Ersoy"
    _cevapla(d, mid, "Hayır, 198 saat doğru.", "ret")
    tools.kabul_kaydini_guncelle(d, mid, "reddet")
    assert vaka_hesapla(d.vaka, config.demo_today()).fark_net == Decimal("22425")
    assert "kesinleşti" in d.mesajlar[0].sonuc


def test_vaka1_kanitsiz_saat_onaylanirsa_kabule_eklenir():
    from mutabik.demo_data import vaka1

    d = VakaDurumu(kod="vaka1_atlas_netorbit", vaka=vaka1(), is_sahibi="Can Ersoy")
    mid = _sor_ve_gonder(d)
    _cevapla(d, mid, "Evet, onay verdim.", "onay")
    tools.kabul_kaydini_guncelle(d, mid, "onayla")
    s = vaka_hesapla(d.vaka, config.demo_today())
    assert s.miktar_farki == 0
    # 210 saat × 1.250 = 262.500; SLA indirimi %3 → 254.625; fark yalnızca SLA (7.875)
    assert s.sla_indirimi == Decimal("7875.00") and s.fark_net == Decimal("7875.00")


def test_insan_onayi_olmadan_gonderilmez(durum):
    runner._sablon_taslaklar(durum)
    with pytest.raises(tools.AracHatasi):
        tools.gelen_kutusuna_gonder(durum, "M1")


def test_bir_bulgu_iki_kez_sorulmaz(durum):
    runner._sablon_taslaklar(durum)
    assert runner._sablon_taslaklar(durum) == "0 soru taslağı hazırlandı."


def test_vaka2_onay_sonrasi_kalan_fark(durum):
    mid = _sor_ve_gonder(durum)
    _cevapla(durum, mid, "Evet, ek vardiyaları biz istedik.", "onay")
    tools.kabul_kaydini_guncelle(durum, mid, "onayla")
    s = vaka_hesapla(durum.vaka, config.demo_today())
    assert s.dogru_net == Decimal("112640")
    assert s.dogru_brut == Decimal("135168")
    assert s.fark_net == Decimal("4200")
    assert tools.yeniden_hesapla(durum)["fark_net"] == "4.200 TL"


def test_acik_karar_olmadan_ajan_onaylayamaz(durum):
    mid = _sor_ve_gonder(durum)
    _cevapla(durum, mid, "Evet galiba yapıldı.", None)
    with pytest.raises(tools.AracHatasi):
        tools.kabul_kaydini_guncelle(durum, mid, "onayla")
    assert vaka_hesapla(durum.vaka, config.demo_today()).belirsiz_bedel == Decimal("2760")


def test_ajan_yorumu_acik_kararla_celisirse_kayit_degismez(durum):
    mid = _sor_ve_gonder(durum)
    _cevapla(durum, mid, "Evet yapıldı.", "onay")
    with pytest.raises(tools.AracHatasi):
        tools.kabul_kaydini_guncelle(durum, mid, "reddet")
    assert any(k.durum == "belirsiz" for k in durum.vaka.kabul_kayitlari)


def test_ret_miktar_farkina_doner(durum):
    mid = _sor_ve_gonder(durum)
    _cevapla(durum, mid, "Hayır, böyle bir vardiya olmadı.", "ret")
    tools.kabul_kaydini_guncelle(durum, mid, "reddet")
    s = vaka_hesapla(durum.vaka, config.demo_today())
    assert s.miktar_farki == Decimal("2760")
    assert s.fark_net == Decimal("6960")
    assert s.belirsiz_bedel == 0


def test_llm_yoksa_cevap_acik_karara_gore_islenir(durum, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("USE_CACHE", "1")  # önbellek boş → LLM hatası → kural tabanlı yol
    mid = _sor_ve_gonder(durum)
    _cevapla(durum, mid, "Evet.", "onay")
    runner.cevabi_isle(durum, mid)
    assert vaka_hesapla(durum.vaka, config.demo_today()).fark_net == Decimal("4200")
