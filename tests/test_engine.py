"""Motorun kenar durumları."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from mutabik.demo_data import vaka1, vaka2
from mutabik.engine.conflicts import sure_kuralini_coz
from mutabik.engine.deadlines import kritik_tarihler
from mutabik.engine.money import D, brut, tl_yaz, yuzde_yaz
from mutabik.engine.pricing import fiyat_dilimleri
from mutabik.engine.sla import sla_indirimi, sla_oranlari
from mutabik.engine.summary import vaka_hesapla
from mutabik.models import DestekTalebi, KabulKaydi, SureAlani, SureKurali

BUGUN = date(2026, 11, 28)


def test_float_reddedilir():
    with pytest.raises(TypeError):
        D(0.1)


def test_brut_ve_bicim():
    assert brut(Decimal("240075")) == Decimal("288090.00")
    assert tl_yaz(Decimal("22425")) == "22.425 TL"
    assert tl_yaz(Decimal("12.5")) == "12,50 TL"
    assert yuzde_yaz(Decimal("0.85")) == "%85"


def test_guven_esigi_belirsiz_yapar():
    k = KabulKaydi(
        kalem="x", miktar=Decimal(1), baslangic=BUGUN, bitis=BUGUN, kaynak="fiş", guven=0.79
    )
    assert k.belirsiz and k.durum == "belirsiz"
    onayli = k.onayla("İş sahibi")
    assert not onayli.belirsiz and onayli.durum == "onayli"
    # JSON'a yazılıp geri okununca onay kaybolmaz
    geri = KabulKaydi.model_validate_json(onayli.model_dump_json())
    assert geri.durum == "onayli"


def test_fiyat_dilimi_sinir_gunu():
    kurallar = vaka2().fiyat_kurallari
    dilimler = fiyat_dilimleri(kurallar, "Temizlik", date(2026, 11, 1), date(2026, 11, 30))
    assert [(d.baslangic.day, d.bitis.day, d.birim_fiyat) for d in dilimler] == [
        (1, 15, Decimal("850")),
        (16, 30, Decimal("920")),
    ]
    tek = fiyat_dilimleri(kurallar, "temizlik", date(2026, 11, 16), date(2026, 11, 16))
    assert tek[0].birim_fiyat == Decimal("920")


def test_dilimlere_yayilan_kabul_fiyatlanmaz():
    v = vaka2()
    v.kabul_kayitlari = [
        KabulKaydi(
            kalem="Temizlik",
            miktar=Decimal("127"),
            baslangic=date(2026, 11, 1),
            bitis=date(2026, 11, 30),
            kaynak="Kabul",
            guven=0.95,
        )
    ]
    s = vaka_hesapla(v, BUGUN)
    assert s.onayli_net == 0
    assert any(b.baslik == "Fiyatlanamayan kabul kaydı" for b in s.bulgular)


def test_sla_sinir_degeri_basarili():
    kural = vaka1().sla_kurallari[0]
    t0 = datetime(2026, 11, 3, 10, 0)
    talep = DestekTalebi(
        id="x",
        acilis=t0,
        ilk_yanit=t0 + timedelta(minutes=15),
        cozum=t0 + timedelta(minutes=240),
        kaynak="k",
        guven=1,
    )
    s = sla_oranlari([talep], kural)
    assert s.birlesik_oran == 1


def test_sla_bos_talep_listesi():
    kural = vaka1().sla_kurallari[0]
    s = sla_oranlari([], kural)
    assert s.birlesik_oran is None
    assert sla_indirimi(s, kural, Decimal("1000"), []).indirim == 0


def test_sla_yontemi_belirsizse_indirim_yok():
    v = vaka1()
    kural = v.sla_kurallari[0].model_copy(update={"hesaplama_yontemi": "belirsiz"})
    s = sla_oranlari(v.destek_talepleri, kural)
    sonuc = sla_indirimi(s, kural, Decimal("247500"), [])
    assert sonuc.indirim == 0
    assert sonuc.bulgu.tur == "eksik_kanit"


def test_hedef_bazli_yontem_en_dusuk_hedefi_kullanir():
    v = vaka1()
    kural = v.sla_kurallari[0].model_copy(update={"hesaplama_yontemi": "hedef_bazli"})
    s = sla_oranlari(v.destek_talepleri, kural)
    sonuc = sla_indirimi(s, kural, Decimal("247500"), [])
    assert sonuc.kullanilan_oran == Decimal("0.9")
    assert sonuc.indirim == Decimal("7425.00")


def test_kabul_faturadan_fazlaysa_negatif_fark_yok():
    v = vaka1()
    v.kabul_kayitlari = [k.model_copy(update={"miktar": Decimal("220")}) for k in v.kabul_kayitlari]
    s = vaka_hesapla(v, BUGUN)
    assert s.miktar_farki == 0


def test_cozulemeyen_cakisma_insana_gider():
    alanlar = [
        SureAlani(alan="bitis", deger=date(2027, 1, 31), kaynak="A", guven=0.9),
        SureAlani(alan="fesih_ihbar_gun", deger=30, kaynak="A", guven=0.9),
        SureAlani(alan="fesih_ihbar_gun", deger=45, kaynak="B", guven=0.9),
    ]
    sure, bulgular = sure_kuralini_coz(alanlar)
    assert sure is None
    assert bulgular[0].durum == "beklemede"


def test_son_bildirim_gecmisse():
    sure = SureKurali(bitis=date(2027, 1, 31), fesih_ihbar_gun=60, otomatik_yenileme_ay=12)
    k = kritik_tarihler(sure, date(2026, 12, 10))
    assert k.kalan_gun < 0
    assert "geçti" in k.bulgu.aciklama
    assert "31.01.2028" in k.bulgu.aciklama
