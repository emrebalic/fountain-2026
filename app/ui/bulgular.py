"""Sayfa 2 — Bulgular: fark özeti, miktar / fiyat / SLA ayrı satırlarda, SLA iki yöntemle."""

from __future__ import annotations

import streamlit as st

from .ortak import Baglam, bulgu_aciklamasi, para, tablo, vaka_yuklu_degil, yuzde

TUR_ADI = {
    "miktar_farki": "Miktar farkı",
    "fiyat_farki": "Fiyat farkı",
    "sla_indirimi": "SLA indirimi",
    "eksik_kanit": "Doğrulanamayan kanıt",
    "cakisma": "Çakışma",
    "kritik_tarih": "Kritik tarih",
}


def goster(b: Baglam) -> None:
    s = b.sonuc()
    if s is None:
        vaka_yuklu_degil()
        return

    st.subheader("Fatura bulguları")
    if s.fark_net > 0:
        st.error(
            f"### Fark: {para(s.fark_net)} net · {para(s.fark_brut)} brüt\n"
            f"Faturalanan {para(s.faturalanan_net)} net ({para(s.faturalanan_brut)} brüt), "
            f"sözleşmeye göre doğrulanan {para(s.dogru_net)} net ({para(s.dogru_brut)} brüt)."
        )
    else:
        st.success(f"Fatura sözleşmeyle uyumlu: {para(s.faturalanan_net)} net.")

    c = st.columns(4)
    c[0].metric("Faturalanan (net)", para(s.faturalanan_net))
    c[1].metric("Onaylı kabul bedeli", para(s.onayli_net))
    c[2].metric("Doğru net tutar", para(s.dogru_net))
    c[3].metric("Doğru brüt tutar (KDV %20)", para(s.dogru_brut))

    st.markdown("#### Farkın kırılımı")
    satirlar = [
        {"Kalem": "Miktar farkı", "Tutar (net)": para(s.miktar_farki),
         "Açıklama": "Faturalanan miktar onaylı hizmet kabulünü aşıyor"},
        {"Kalem": "Fiyat farkı", "Tutar (net)": para(s.fiyat_farki),
         "Açıklama": "Faturada o tarihte geçerli olmayan fiyat"},
        {"Kalem": "SLA indirimi", "Tutar (net)": para(s.sla_indirimi),
         "Açıklama": "Sözleşmedeki SLA indirimi faturaya yansıtılmamış"},
        {"Kalem": "Doğrulanamayan (belirsiz kanıt)", "Tutar (net)": para(s.belirsiz_bedel),
         "Açıklama": "İş sahibi onaylayana kadar hesaba katılmaz", "Durum": "Belirsiz" if s.belirsiz_bedel else ""},
        {"Kalem": "Toplam fark", "Tutar (net)": para(s.fark_net), "Açıklama": f"Brüt {para(s.fark_brut)}"},
    ]
    for r in satirlar:
        r.setdefault("Durum", "")
    tablo(satirlar)

    if s.sla:
        st.markdown("#### SLA performansı")
        yontem = s.sla_indirim.yontem if s.sla_indirim else "—"
        st.caption(f"Sözleşmenin belirttiği yöntem: **{ {'birlesik': 'birleşik', 'hedef_bazli': 'hedef bazlı'}.get(yontem, yontem)}**. "
                   "Her iki yöntem birlikte gösterilir; indirimde sözleşmenin yöntemi kullanılır.")
        c = st.columns(3)
        c[0].metric("İlk yanıt (hedef bazlı)", yuzde(s.sla.ilk_yanit_oran), f"{s.sla.ilk_yanit_basarili}/{s.sla.toplam}", delta_color="off")
        c[1].metric("Çözüm (hedef bazlı)", yuzde(s.sla.cozum_oran), f"{s.sla.cozum_basarili}/{s.sla.toplam}", delta_color="off")
        c[2].metric("Birleşik", yuzde(s.sla.birlesik_oran), f"{s.sla.birlesik_basarili}/{s.sla.toplam}", delta_color="off")
        if s.sla.ihlaller:
            with st.expander(f"Hedefi tutmayan {len(s.sla.ihlaller)} talep"):
                tablo([{"Talep": i["id"], "İlk yanıt (dk)": i["ilk_yanit_dk"],
                        "Çözüm (dk)": i["cozum_dk"],
                        "İhlal": ", ".join(x for x, ok in (("ilk yanıt", i["ilk_yanit_tuttu"]), ("çözüm", i["cozum_tuttu"])) if not ok),
                        "Kaynak": i["kaynak"]} for i in s.sla.ihlaller], belirsiz_sutunu=None)

    st.markdown("#### Bulgular ve açıklamalar")
    fatura_bulgulari = [x for x in s.bulgular if x.tur in ("miktar_farki", "fiyat_farki", "sla_indirimi", "eksik_kanit")]
    if not fatura_bulgulari:
        st.caption("Fatura için bulgu yok.")
    for bulgu in fatura_bulgulari:
        tutar = f" — {para(bulgu.tutar_net)}" if bulgu.tutar_net is not None else ""
        etiket = " (beklemede)" if bulgu.durum == "beklemede" else ""
        with st.expander(f"{bulgu.baslik}{tutar}{etiket}", expanded=True):
            with st.spinner("Açıklama yazılıyor…"):
                st.write(bulgu_aciklamasi(bulgu, b))
            st.caption("Kaynaklar: " + " · ".join(bulgu.kaynaklar))
    diger = [x for x in s.bulgular if x.tur in ("cakisma", "kritik_tarih")]
    if diger:
        st.info(f"{len(diger)} sözleşme uyarısı var (çakışma / kritik tarih). **Tarihler ve çakışmalar** sekmesine bakın.")
