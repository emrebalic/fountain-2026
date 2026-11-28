"""SPEC §6 kabul testleri. Motor LLM olmadan, yapılandırılmış girdilerle çalışır.

Bu testlerdeki beklenen değerler şartnameden gelir ve her zaman geçmelidir.
"""

from datetime import date
from decimal import Decimal

import pytest

from mutabik.demo_data import gecmis_netorbit, vaka1, vaka2
from mutabik.engine.history import VERI_YETERSIZ, gecmis_analizi
from mutabik.engine.sla import sla_oranlari
from mutabik.engine.summary import vaka_hesapla
from mutabik.models import Gecmis

BUGUN = date(2026, 11, 28)


def TL(x) -> Decimal:
    return Decimal(str(x))


def bulgu(sonuc, tur):
    return [b for b in sonuc.bulgular if b.tur == tur]


# ---------------- Vaka 1 ----------------


@pytest.fixture
def v1():
    return vaka_hesapla(vaka1(), BUGUN)


def test_vaka1_sla_oranlari():
    v = vaka1()
    s = sla_oranlari(v.destek_talepleri, v.sla_kurallari[0])
    assert (s.ilk_yanit_basarili, s.toplam) == (18, 20)
    assert s.ilk_yanit_oran == Decimal("0.9")
    assert (s.cozum_basarili, s.toplam) == (19, 20)
    assert s.cozum_oran == Decimal("0.95")
    assert (s.birlesik_basarili, s.toplam) == (17, 20)
    assert s.birlesik_oran == Decimal("0.85")


def test_vaka1_faturalanan_ve_kabul(v1):
    assert v1.faturalanan_net == TL(262500)
    assert v1.onayli_net == TL(247500)


def test_vaka1_miktar_farki(v1):
    assert v1.miktar_farki == TL(15000)
    [b] = bulgu(v1, "miktar_farki")
    assert b.tutar_net == TL(15000)


def test_vaka1_fiyat_farki_yok(v1):
    assert v1.fiyat_farki == TL(0)
    assert bulgu(v1, "fiyat_farki") == []


def test_vaka1_sla_indirimi(v1):
    assert v1.sla_indirimi == TL(7425)
    [b] = bulgu(v1, "sla_indirimi")
    assert b.tutar_net == TL(7425)
    assert b.detay["yontem"] == "birlesik"


def test_vaka1_dogru_tutar(v1):
    assert v1.dogru_net == TL(240075)
    assert v1.dogru_brut == TL(288090)


def test_vaka1_toplam_fark(v1):
    assert v1.faturalanan_brut == TL(315000)
    assert v1.fark_net == TL(22425)
    assert v1.fark_brut == TL(26910)


# ---------------- Vaka 2 ----------------


@pytest.fixture
def v2():
    return vaka_hesapla(vaka2(), BUGUN)


def test_vaka2_faturalanan(v2):
    assert v2.faturalanan_net == TL(116840)


def test_vaka2_onayli_kabul_bedeli(v2):
    [k] = v2.kalemler
    bedeller = sorted(f.bedel for f in k.kabuller if f.kayit.durum == "onayli")
    assert bedeller == [TL(51000), TL(58880)]
    assert v2.onayli_net == TL(109880)


def test_vaka2_ilk_durum_dogrulanamayan(v2):
    assert v2.fark_net == TL(6960)
    assert v2.fiyat_farki == TL(4200)
    assert v2.belirsiz_bedel == TL(2760)
    assert v2.miktar_farki == TL(0)
    [fiyat] = bulgu(v2, "fiyat_farki")
    assert fiyat.tutar_net == TL(4200)
    [eksik] = bulgu(v2, "eksik_kanit")
    assert eksik.tutar_net == TL(2760)
    assert eksik.durum == "beklemede"


def test_vaka2_is_sahibi_onayindan_sonra():
    v = vaka2()
    v.kabul_kayitlari = [
        k.onayla("İş sahibi") if k.durum == "belirsiz" else k for k in v.kabul_kayitlari
    ]
    s = vaka_hesapla(v, BUGUN)
    assert s.dogru_net == TL(112640)
    assert s.dogru_brut == TL(135168)
    assert s.fark_net == TL(4200)
    assert s.fiyat_farki == TL(4200)
    assert s.belirsiz_bedel == TL(0)
    assert [b.tur for b in s.para_bulgulari] == ["fiyat_farki"]


# ---------------- Vaka 3: çakışma ve tarih (Vaka 1 sözleşmesi) ----------------


def test_vaka3_cakisma(v1):
    [c] = bulgu(v1, "cakisma")
    assert c.detay["alan"] == "fesih_ihbar_gun"
    taraflar = {t["kaynak"]: t["deger"] for t in c.detay["taraflar"]}
    assert taraflar == {
        "Ana sözleşme, Madde 9": "30 gün",
        "Ek Protokol 2, Madde 1": "60 gün",
    }
    assert c.detay["gecerli"] == "60 gün"
    assert v1.sure.fesih_ihbar_gun == 60


def test_vaka3_kritik_tarih(v1):
    assert v1.kritik.son_bildirim == date(2026, 12, 2)
    assert v1.kritik.kalan_gun == 4
    [k] = bulgu(v1, "kritik_tarih")
    assert "4 gün" in k.baslik
    assert "02.12.2026" in k.aciklama


# ---------------- Geçmiş ----------------


def test_gecmis_sla_egilimi():
    a = gecmis_analizi(gecmis_netorbit())
    assert a.veri_yeterli
    assert a.hedef_alti_ay_sayisi == 5
    assert a.ay_sayisi == 6
    assert a.ardisik_dusus_aylari == ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]


def test_gecmis_kanitsiz_saat():
    a = gecmis_analizi(gecmis_netorbit())
    assert a.kanitsiz_ay_sayisi == 3
    assert a.kanitsiz_toplam_saat == Decimal("26")
    assert a.kanitsiz_toplam_tl == TL(32500)


def test_gecmis_veri_yetersiz():
    g = gecmis_netorbit()
    kisa = Gecmis(**{**g.model_dump(), "aylar": g.model_dump()["aylar"][:5]})
    a = gecmis_analizi(kisa)
    assert not a.veri_yeterli
    assert a.mesaj == VERI_YETERSIZ
