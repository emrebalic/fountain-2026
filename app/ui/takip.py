"""Sayfa 3 — Takip: ajanın soru taslağı, insan 'Gönder'i, iş sahibinin gelen kutusu ve yeniden hesap."""

from __future__ import annotations

import streamlit as st

from mutabik.agent import runner, tools
from mutabik.store import zaman_damgasi

from .ortak import Baglam, para, vaka_yuklu_degil

DURUM_ADI = {"taslak": "Taslak", "gonderildi": "Gönderildi — cevap bekleniyor", "cevaplandi": "Cevaplandı"}
KARAR_SECENEKLERI = {
    "onay": "Evet, hizmet alındı — onaylıyorum",
    "ret": "Hayır, bu hizmet alınmadı",
    None: "Emin değilim",
}


def _ozet(b: Baglam) -> None:
    s = b.sonuc()
    c = st.columns(4)
    c[0].metric("Faturalanan (net)", para(s.faturalanan_net))
    c[1].metric("Doğru net tutar", para(s.dogru_net))
    c[2].metric("Kalan fark (net)", para(s.fark_net))
    c[3].metric("Doğrulanamayan", para(s.belirsiz_bedel))


def _taslak(b: Baglam, m) -> None:
    yeni = st.text_area("Soru (göndermeden önce düzenleyebilirsiniz)", m.soru, key=f"soru_{b.kod}_{m.id}", height=140)
    st.caption("Kaynaklar: " + " · ".join(m.kaynaklar))
    if st.button(f"Gönder → {m.alici_rol}", type="primary", key=f"gonder_{b.kod}_{m.id}"):
        m.soru = yeni.strip()
        tools.gelen_kutusuna_gonder(b.durum, m.id, insan_onayi=True)
        runner._kayit(b.durum, "insan", f"{b.rol} {m.id} mesajını gönderdi.")
        b.kaydet()
        st.rerun()


def _gelen_kutusu(b: Baglam, m) -> None:
    st.markdown(f"**Gelen kutusu — {m.alici_rol}**")
    st.info(m.soru)
    cevap = st.text_area("Cevabınız", key=f"cevap_{b.kod}_{m.id}",
                         placeholder="Örn. Evet, kat 2 tadilatı için 22, 27 ve 29 Kasım'da ek vardiya istedik.")
    karar = st.radio("Kararınız (zorunlu açık onay)", list(KARAR_SECENEKLERI), format_func=KARAR_SECENEKLERI.get,
                     index=2, key=f"karar_{b.kod}_{m.id}")
    if st.button("Cevabı gönder", type="primary", key=f"cevapla_{b.kod}_{m.id}", disabled=not cevap.strip()):
        m.cevap = cevap.strip()
        m.acik_karar = karar
        m.cevaplayan = "İş sahibi"
        m.durum = "cevaplandi"
        runner._kayit(b.durum, "insan", f"İş sahibi {m.id} mesajını cevapladı (açık karar: {karar or 'seçilmedi'}).")
        with st.spinner("Ajan cevabı okuyor ve hesabı yeniden çalıştırıyor…"):
            runner.cevabi_isle(b.durum, m.id)
        b.kaydet()
        st.rerun()


def goster(b: Baglam) -> None:
    if b.vaka is None:
        vaka_yuklu_degil()
        return

    st.subheader("Takip: eksik kanıtlar")
    st.caption("Ajan eksik kanıt için iş sahibine soru taslağı yazar. Mesaj ancak siz **Gönder**'e bastığınızda gider; "
               "kabul kaydı ancak iş sahibinin açık kararıyla güncellenir. E-posta/WhatsApp yerine uygulama içi gelen kutusu kullanılır.")
    _ozet(b)

    bekleyen = tools.bulgulari_getir(b.durum)["eksik_kanit_bulgulari"]
    sorulmamis = [x for x in bekleyen if not x["zaten_soruldu"]]
    if sorulmamis:
        st.warning(f"{len(sorulmamis)} doğrulanamayan kalem iş sahibine sorulmayı bekliyor.")
        if st.button("Ajan: soru taslağı hazırla", key=f"ajan_{b.kod}"):
            with st.spinner("Ajan bulguları okuyor ve soru yazıyor…"):
                runner.soru_taslaklari(b.durum)
            b.kaydet()
            st.rerun()
    elif not b.durum.mesajlar:
        st.success("Sorulacak eksik kanıt yok.")

    for m in b.durum.mesajlar:
        with st.container(border=True):
            st.markdown(f"**{m.id}** · Alıcı: {m.alici_rol} · Durum: {DURUM_ADI[m.durum]}")
            if m.durum == "taslak":
                _taslak(b, m)
            elif m.durum == "gonderildi":
                if b.rol == "İş sahibi":
                    _gelen_kutusu(b, m)
                else:
                    st.write(m.soru)
                    st.caption("İş sahibinin cevabı bekleniyor. Cevaplamak için kenar çubuğundan rolü **İş sahibi** seçin.")
            else:
                st.write(f"**Soru:** {m.soru}")
                st.write(f"**Cevap ({m.cevaplayan}):** {m.cevap}")
                karar = KARAR_SECENEKLERI.get(m.acik_karar, "Emin değilim")
                st.caption(f"Açık karar: {karar} · Ajan yorumu: {m.ajan_yorumu or '—'}")
                hala_bekliyor = any(x["bulgu_id"] == m.bulgu_id for x in bekleyen) and m.acik_karar
                if m.sonuc:
                    (st.warning if hala_bekliyor or m.ajan_yorumu == "belirsiz" else st.success)(m.sonuc)
                if hala_bekliyor and st.button("Cevabı yeniden işle", key=f"yeniden_{b.kod}_{m.id}"):
                    m.ajan_yorumu, m.sonuc = None, None
                    with st.spinner("Ajan cevabı yeniden işliyor…"):
                        runner.cevabi_isle(b.durum, m.id)
                    b.kaydet()
                    st.rerun()

    if b.durum.ajan_kaydi:
        with st.expander("Ajan kaydı (her adım)"):
            for a in b.durum.ajan_kaydi:
                st.text(f"{a.zaman} [{a.tur}] {a.metin}")
