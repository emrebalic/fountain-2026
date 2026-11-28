"""Sayfa 5 — Tarihler ve çakışmalar: fesih uyarısı (kalan gün) ve çakışan maddeler yan yana."""

from __future__ import annotations

import streamlit as st

from mutabik import config
from mutabik.engine.conflicts import ALAN_ADLARI
from mutabik.engine.money import tarih_yaz

from .ortak import Baglam, tablo, vaka_yuklu_degil


def goster(b: Baglam) -> None:
    s = b.sonuc()
    if s is None:
        vaka_yuklu_degil()
        return

    st.subheader("Kritik tarihler")
    st.caption(f"Hesap tarihi (DEMO_TODAY): {tarih_yaz(config.demo_today())}. "
               "Son bildirim = bitiş − fesih bildirim süresi; kalan gün kodla hesaplanır.")

    k = s.kritik
    if k is None:
        st.info("Sözleşmenin süre kuralı çözülemedi (bitiş veya bildirim süresi eksik ya da çakışma insan kararı bekliyor).")
    else:
        if k.bulgu and k.kalan_gun >= 0:
            st.error(f"### ⏰ {b.vaka.tedarikci} fesih bildirimine {k.kalan_gun} gün kaldı\n{k.bulgu.aciklama}")
        elif k.bulgu:
            st.error(f"### {k.bulgu.baslik}\n{k.bulgu.aciklama}")
        else:
            st.success(f"Fesih bildirimi için son tarih {tarih_yaz(k.son_bildirim)}; {k.kalan_gun} gün var.")

        c = st.columns(5)
        c[0].metric("Sözleşme bitişi", tarih_yaz(k.bitis))
        c[1].metric("Fesih bildirim süresi", f"{s.sure.fesih_ihbar_gun} gün")
        c[2].metric("Son bildirim tarihi", tarih_yaz(k.son_bildirim))
        c[3].metric("Kalan gün", k.kalan_gun)
        c[4].metric("Otomatik yenileme", f"{k.otomatik_yenileme_ay} ay" if k.otomatik_yenileme_ay else "—")
        st.caption("Kaynaklar: " + " · ".join(f"{ALAN_ADLARI.get(alan, alan)}: {kaynak}"
                                              for alan, kaynak in s.sure.kaynaklar.items()))
        if k.bulgu and b.rol == "Satın Alma":
            st.info("Yenileme / fesih kararı Satın Alma'dadır. Tedarikçi geçmişi ve madde önerisi için **Yenileme** sekmesine bakın.")

    st.subheader("Belgeler arası çakışmalar")
    cakismalar = [x for x in s.bulgular if x.tur == "cakisma"]
    if not cakismalar:
        st.success("Belgeler arasında çakışan kural bulunmadı.")
    for c in cakismalar:
        with st.container(border=True):
            st.markdown(f"**{c.baslik}**")
            taraflar = c.detay.get("taraflar", [])
            kolonlar = st.columns(len(taraflar) or 1)
            for kol, t in zip(kolonlar, taraflar):
                gecerli = t["kaynak"] == c.detay.get("gecerli_kaynak")
                with kol:
                    st.markdown(f"{'✅ **Geçerli**' if gecerli else '~~Geçersiz~~'} — {t['kaynak']}")
                    st.markdown(f"## {t['deger']}")
            if c.detay.get("gecerli"):
                st.caption(c.aciklama)
            else:
                st.warning(c.aciklama)

    if b.vaka.yukumlulukler:
        st.subheader("Yükümlülükler")
        tablo([{"Kim": y.kim, "Ne": y.ne, "Son tarih": tarih_yaz(y.son_tarih) if y.son_tarih else "—",
                "Kaynak": y.kaynak} for y in b.vaka.yukumlulukler], belirsiz_sutunu=None)
