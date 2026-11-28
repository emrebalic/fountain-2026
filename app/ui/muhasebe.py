"""Sayfa 4 — Muhasebe onayı: düzeltme faturası talebi ve açık onay butonu."""

from __future__ import annotations

import streamlit as st

from mutabik import store
from mutabik.engine.money import kdv

from .ortak import Baglam, para, tablo, vaka_yuklu_degil


def talep_metni(b: Baglam, s) -> str:
    v = b.vaka
    fatura = v.fatura_satirlari[0].kaynak.split(",")[0] if v.fatura_satirlari else "ilgili fatura"
    kalemler = []
    if s.miktar_farki:
        kalemler.append(f"- Miktar farkı: {para(s.miktar_farki)}")
    if s.fiyat_farki:
        kalemler.append(f"- Fiyat farkı: {para(s.fiyat_farki)}")
    if s.sla_indirimi:
        kalemler.append(f"- Uygulanmamış SLA indirimi: {para(s.sla_indirimi)}")
    if s.belirsiz_bedel:
        kalemler.append(f"- Doğrulanamayan hizmet: {para(s.belirsiz_bedel)}")
    return (
        f"Sayın {v.tedarikci} yetkilisi,\n\n"
        f"{fatura} sözleşme, hizmet kabul ve SLA kayıtlarına göre kontrol edilmiştir. "
        f"Faturalanan {para(s.faturalanan_net)} net tutar yerine {para(s.dogru_net)} net "
        f"({para(s.dogru_brut)} KDV dahil) tutarın faturalanması gerekmektedir.\n\n"
        "Fark kalemleri:\n" + "\n".join(kalemler) + "\n\n"
        f"Toplam fark: {para(s.fark_net)} net / {para(s.fark_brut)} KDV dahil. "
        f"Bu tutar için düzeltme (iade) faturası düzenlemenizi rica ederiz.\n\n"
        f"Saygılarımızla,\n{v.musteri} — Muhasebe"
    )


def goster(b: Baglam) -> None:
    s = b.sonuc()
    if s is None:
        vaka_yuklu_degil()
        return

    st.subheader("Muhasebe onayı")
    tablo([
        {"": "Net", "Faturalanan": para(s.faturalanan_net), "Doğru tutar": para(s.dogru_net), "Fark": para(s.fark_net)},
        {"": "KDV %20", "Faturalanan": para(kdv(s.faturalanan_net)), "Doğru tutar": para(kdv(s.dogru_net)),
         "Fark": para(kdv(s.faturalanan_net) - kdv(s.dogru_net))},
        {"": "Brüt", "Faturalanan": para(s.faturalanan_brut), "Doğru tutar": para(s.dogru_brut), "Fark": para(s.fark_brut)},
    ], belirsiz_sutunu=None)

    bekleyen = [x for x in s.bulgular if x.tur == "eksik_kanit" and x.durum == "beklemede"]
    if bekleyen:
        st.warning(
            f"{len(bekleyen)} kalem iş sahibinin onayını bekliyor ({para(s.belirsiz_bedel)}). "
            "Önce **Takip** sekmesinden iş sahibine sorun; cevap gelince tutar güncellenir."
        )

    onay = b.durum.muhasebe_onayi
    if s.fark_net <= 0:
        st.success("Fark yok; fatura olduğu gibi ödenebilir.")

    st.markdown("#### Düzeltme faturası talebi (taslak)")
    metin = talep_metni(b, s) if s.fark_net > 0 else "Düzeltme gerekmiyor."
    st.text_area("Tedarikçiye gidecek metin", metin, height=300, disabled=True, key=f"talep_{b.kod}")

    if onay:
        st.success(f"✅ {onay.rol} tarafından onaylandı — {onay.zaman}. {onay.karar}")
        if b.rol == "Muhasebe" and st.button("Onayı geri al", key=f"geri_{b.kod}"):
            b.durum.muhasebe_onayi = None
            b.kaydet()
            st.rerun()
        return

    if b.rol != "Muhasebe":
        st.info("Onay yetkisi Muhasebe rolündedir. Kenar çubuğundan rolü **Muhasebe** seçin.")
        return

    st.caption("Karar sizde: onaylamadan hiçbir talep gönderilmez (gönderim uygulama içinde simüle edilir).")
    c1, c2 = st.columns(2)
    if s.fark_net > 0 and c1.button("Onayla ve düzeltme faturası talep et", type="primary", key=f"onay_{b.kod}"):
        b.durum.muhasebe_onayi = store.Onay(
            rol="Muhasebe",
            karar=f"Düzeltme faturası talebi gönderildi (simülasyon): {para(s.fark_net)} net / {para(s.fark_brut)} brüt.",
            zaman=store.zaman_damgasi(),
            ozet={"dogru_net": str(s.dogru_net), "fark_net": str(s.fark_net), "fark_brut": str(s.fark_brut)},
        )
        b.kaydet()
        st.rerun()
    if c2.button("Faturayı olduğu gibi onayla", key=f"oldugu_{b.kod}"):
        b.durum.muhasebe_onayi = store.Onay(
            rol="Muhasebe", karar=f"Fatura olduğu gibi onaylandı: {para(s.faturalanan_net)} net.",
            zaman=store.zaman_damgasi(),
        )
        b.kaydet()
        st.rerun()
