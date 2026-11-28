"""Belirsiz kayıtlar sessizce kaybolmaz: bulgu olur, insana gider; iş sahibine yalnızca kabul kayıtları sorulur."""

from mutabik import config
from mutabik.agent import tools
from mutabik.demo_data import vaka1, vaka2
from mutabik.engine.summary import vaka_hesapla
from mutabik.store import VakaDurumu


def _belirsiz_yap(kayit):
    return kayit.model_copy(update={"guven": 0.5, "belirsiz": True})


def test_belirsiz_sure_alani_bulgu_uretir_ve_onayla_hesaba_girer():
    v = vaka1()
    i = next(i for i, a in enumerate(v.sure_alanlari) if a.alan == "bitis")
    v.sure_alanlari[i] = _belirsiz_yap(v.sure_alanlari[i])

    s = vaka_hesapla(v, config.demo_today())
    bulgu = next(b for b in s.bulgular if b.id.startswith("eksik_kanit:kural:") and b.id.endswith(":bitis"))
    assert bulgu.durum == "beklemede" and "Bitiş tarihi" in bulgu.baslik
    assert s.kritik is None  # belirsiz bitiş tarihiyle kritik tarih hesaplanmaz

    v.sure_alanlari[i] = v.sure_alanlari[i].onayla("Kerem Yalçın")
    s = vaka_hesapla(v, config.demo_today())
    assert s.kritik is not None and s.kritik.kalan_gun == 4
    assert not any(b.id.endswith(":bitis") for b in s.bulgular)


def test_belirsiz_destek_talebi_bulgu_uretir_ve_slaya_girmez():
    v = vaka1()
    v.destek_talepleri[0] = _belirsiz_yap(v.destek_talepleri[0])
    s = vaka_hesapla(v, config.demo_today())
    assert s.sla.toplam == 19
    assert any(b.id == "eksik_kanit:destek_talepleri" for b in s.bulgular)


def test_sozlesme_alani_is_sahibine_sorulmaz():
    v = vaka1()
    v.sure_alanlari[0] = _belirsiz_yap(v.sure_alanlari[0])
    v.destek_talepleri[0] = _belirsiz_yap(v.destek_talepleri[0])
    d = VakaDurumu(kod="vaka1_atlas_netorbit", vaka=v)
    sorulacak = [b["bulgu_id"] for b in tools.bulgulari_getir(d)["sorulacak_bulgular"]]
    assert all(b.startswith("miktar_farki:") for b in sorulacak)


def test_belirsiz_kabul_kaydi_yine_sorulur():
    d = VakaDurumu(kod="vaka2_yildiz_parlak", vaka=vaka2())
    sorulacak = [b["bulgu_id"] for b in tools.bulgulari_getir(d)["sorulacak_bulgular"]]
    assert any(b.startswith("eksik_kanit:") for b in sorulacak)


def test_hedef_bazli_sla_aciklamasi_yontemi_soyler():
    v = vaka1()
    v.sla_kurallari[0] = v.sla_kurallari[0].model_copy(update={"hesaplama_yontemi": "hedef_bazli"})
    s = vaka_hesapla(v, config.demo_today())
    b = next(b for b in s.bulgular if b.tur == "sla_indirimi")
    assert "hedef bazlı" in b.aciklama and "düşük olan esas alındı" in b.aciklama
    assert "tüm hedefleri tuttu" not in b.aciklama
