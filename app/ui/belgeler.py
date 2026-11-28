"""Sayfa 1 — Belgeler: yükleme ve çıkarılan kurallar (kaynak + güven, belirsiz satırlar sarı)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import streamlit as st

from mutabik import config, store
from mutabik.engine.conflicts import ALAN_ADLARI, deger_yaz
from mutabik.engine.money import tarih_yaz
from mutabik.extract.extractor import belge_cikar, manifest_oku, vaka_yukle
from mutabik.extract.reader import pdf_metni
from mutabik.llm.client import LLMHatasi

from .ortak import Baglam, durum_yaz, guven_yaz, para, tablo, yuzde

BELGE_TURLERI = {
    "sozlesme": "Ana sözleşme",
    "ek_protokol": "Ek protokol",
    "fatura": "Fatura",
    "kabul": "Hizmet kabulü",
    "destek": "Destek kayıtları",
    "saha_fisi": "Saha fişi (görüntü)",
}


def _demo_yukle(b: Baglam) -> None:
    klasor = config.DATA_DIR / b.kod
    ilerleme = st.progress(0.0, text="Belgeler okunuyor…")

    def adim(i, n, ad):
        ilerleme.progress(i / n, text=f"{ad} okunuyor… ({i + 1}/{n})")

    try:
        vaka, _ = vaka_yukle(klasor, ilerleme=adim)
    except LLMHatasi as e:
        ilerleme.empty()
        st.error(f"Belgeler okunamadı: {e}")
        return
    ilerleme.empty()
    b.durum = store.sifirla(b.kod)
    b.durum.vaka = vaka
    b.kaydet()
    st.session_state["durum"] = b.durum
    st.rerun()


def _yeni_belge(b: Baglam) -> None:
    man = manifest_oku(config.DATA_DIR / b.kod)
    with st.expander("Yeni belge ekle"):
        dosya = st.file_uploader("PDF veya görüntü", type=["pdf", "png", "jpg", "jpeg"], key=f"yukle_{b.kod}")
        tur = st.selectbox("Belge türü", list(BELGE_TURLERI), format_func=BELGE_TURLERI.get, key=f"tur_{b.kod}")
        if dosya and st.button("Belgeyi oku ve vakaya ekle", key=f"oku_{b.kod}"):
            with tempfile.TemporaryDirectory() as d:
                yol = Path(d) / dosya.name
                yol.write_bytes(dosya.getvalue())
                try:
                    with st.spinner("Okunuyor…"):
                        c = belge_cikar(yol, tur, man.kalem, man.birim)
                except LLMHatasi as e:
                    st.error(str(e))
                    return
            v = b.durum.vaka
            for alan in c.__dict__:
                getattr(v, alan).extend(getattr(c, alan))
            v.belgeler.append(dosya.name)
            b.kaydet()
            st.success(f"{dosya.name} eklendi.")
            st.rerun()


def _belge_onizleme(b: Baglam) -> None:
    man = manifest_oku(config.DATA_DIR / b.kod)
    with st.expander("Belgeleri görüntüle"):
        secim = st.selectbox("Belge", man.belgeler, format_func=lambda x: x.ad, key=f"onizle_{b.kod}")
        yol = config.DATA_DIR / b.kod / secim.dosya
        if yol.suffix.lower() == ".pdf":
            st.text(pdf_metni(yol))
        else:
            st.image(str(yol), width=520)


def goster(b: Baglam) -> None:
    sol, sag = st.columns([3, 1])
    with sol:
        st.subheader("Belgeler ve çıkarılan kurallar")
        st.caption("Yapay zekâ belgeleri okur; her alanın kaynağı ve güven puanı vardır. "
                   "Güveni 0,80'in altındaki alanlar sarıdır ve insan onayı olmadan hesaba girmez.")
    with sag:
        if st.button("Demo belgelerini yükle", type="primary", width="stretch"):
            _demo_yukle(b)
        st.caption("Önbellekten" if config.use_cache() else "Canlı okuma (önbellekte olanlar tekrar okunmaz)")

    if b.vaka is None:
        st.info("Henüz belge okunmadı.")
        _belge_onizleme(b)
        return

    v = b.vaka
    st.markdown(f"**{v.musteri}** (müşteri) · **{v.tedarikci}** (tedarikçi) · "
                f"Dönem {tarih_yaz(v.donem_baslangic)}–{tarih_yaz(v.donem_bitis)} · {len(v.belgeler)} belge")

    st.markdown("#### Sözleşme kuralları")
    kurallar = []
    for k in v.fiyat_kurallari:
        gecerlilik = f"{tarih_yaz(k.gecerlilik_baslangic)}'dan itibaren" if k.gecerlilik_baslangic else "Sözleşme süresince"
        kurallar.append({"Kural": f"Birim fiyat — {k.kalem}", "Değer": f"{para(k.birim_fiyat)}/{k.birim} ({gecerlilik})",
                         "Kaynak": k.kaynak, "Güven": guven_yaz(k.guven), "Durum": durum_yaz(k)})
    for k in v.sla_kurallari:
        yontem = {"birlesik": "birleşik", "hedef_bazli": "hedef bazlı", "belirsiz": "BELİRSİZ"}[k.hesaplama_yontemi]
        kademe = ", ".join(f"{yuzde(c.esik_oran)} altı → {yuzde(c.indirim_orani)} indirim" for c in k.ceza_kademeleri)
        kurallar.append({"Kural": "SLA", "Değer": f"İlk yanıt ≤ {k.ilk_yanit_dk} dk, çözüm ≤ {k.cozum_dk} dk; "
                         f"aylık {yontem} hedef {yuzde(k.hedef_oran)}; {kademe}",
                         "Kaynak": k.kaynak, "Güven": guven_yaz(k.guven),
                         "Durum": "Belirsiz — yöntem açık değil" if k.hesaplama_yontemi == "belirsiz" else durum_yaz(k)})
    for a in v.sure_alanlari:
        ek = f" (değiştirir: {a.degistirdigi_madde})" if a.degistirdigi_madde else ""
        kurallar.append({"Kural": ALAN_ADLARI[a.alan], "Değer": deger_yaz(a.alan, a.deger) + ek,
                         "Kaynak": a.kaynak, "Güven": guven_yaz(a.guven), "Durum": durum_yaz(a)})
    for y in v.yukumlulukler:
        kurallar.append({"Kural": f"Yükümlülük — {y.kim}", "Değer": y.ne, "Kaynak": y.kaynak,
                         "Güven": guven_yaz(y.guven), "Durum": durum_yaz(y)})
    tablo(kurallar)

    st.markdown("#### Kanıtlar")
    kanit = []
    for f in v.fatura_satirlari:
        kanit.append({"Kanıt": "Fatura satırı", "Kalem": f.kalem, "Miktar": f"{f.miktar} {f.birim}",
                      "Birim fiyat": para(f.birim_fiyat),
                      "Dönem": f"{tarih_yaz(f.donem_baslangic)}–{tarih_yaz(f.donem_bitis)}",
                      "Kaynak": f.kaynak, "Güven": guven_yaz(f.guven), "Durum": durum_yaz(f)})
    for k in v.kabul_kayitlari:
        kanit.append({"Kanıt": "Hizmet kabulü", "Kalem": k.kalem, "Miktar": f"{k.miktar}", "Birim fiyat": "",
                      "Dönem": f"{tarih_yaz(k.baslangic)}–{tarih_yaz(k.bitis)}",
                      "Kaynak": k.kaynak, "Güven": guven_yaz(k.guven), "Durum": durum_yaz(k)})
    tablo(kanit)

    if v.destek_talepleri:
        with st.expander(f"Destek kayıtları ({len(v.destek_talepleri)} talep)"):
            tablo([{"Talep": t.id, "Açılış": f"{t.acilis:%d.%m.%Y %H:%M}",
                    "İlk yanıt": f"{t.ilk_yanit:%H:%M}" if t.ilk_yanit else "—",
                    "Çözüm": f"{t.cozum:%d.%m %H:%M}" if t.cozum else "—",
                    "Kaynak": t.kaynak, "Güven": guven_yaz(t.guven), "Durum": durum_yaz(t)} for t in v.destek_talepleri])

    _belge_onizleme(b)
    _yeni_belge(b)
