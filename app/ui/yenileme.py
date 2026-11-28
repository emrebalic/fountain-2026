"""Sayfa 6 — Yenileme: 6 aylık geçmiş ve önerilen madde (taslak etiketiyle), Satın Alma kararı."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from mutabik import renewal, store
from mutabik.engine.money import D, tl_yaz, yuzde_yaz

from .ortak import Baglam, tablo


def goster(b: Baglam) -> None:
    st.subheader("Yenileme: tedarikçi geçmişi")
    a = renewal.analiz(b.kod)
    if a is None or not a.veri_yeterli:
        st.info(f"{renewal.TASLAK_ETIKETI.split(' —')[0]} üretilmedi: eğilim için veri yetersiz "
                f"(en az 6 aylık geçmiş gerekir; bu tedarikçi için {a.ay_sayisi if a else 0} ay var).")
        return

    c = st.columns(4)
    c[0].metric("Hedef altı ay", f"{a.hedef_alti_ay_sayisi}/{a.ay_sayisi}")
    c[1].metric("Son ay birleşik SLA", yuzde_yaz(D(a.aylar[-1]["birlesik_sla"])), f"hedef {yuzde_yaz(a.sla_hedef)}",
                delta_color="off")
    c[2].metric("Kanıtsız saat (6 ay)", f"{a.kanitsiz_toplam_saat} saat", f"{a.kanitsiz_ay_sayisi} ayda", delta_color="off")
    c[3].metric("Kanıtsız tutar", tl_yaz(a.kanitsiz_toplam_tl))

    aylar = [renewal._ay_adi(x["ay"]) for x in a.aylar]
    df = pd.DataFrame(  # float yalnızca grafik çizimi için; hesaplar Decimal ile motorda
        {"Ay": aylar * 2,
         "Seri": ["Birleşik SLA"] * len(aylar) + ["Hedef"] * len(aylar),
         "Oran": [float(D(x["birlesik_sla"]) * 100) for x in a.aylar] + [float(a.sla_hedef * 100)] * len(aylar)}
    )
    grafik = (
        alt.Chart(df)
        .mark_line(point=True)
        .encode(
            x=alt.X("Ay:N", sort=aylar, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Oran:Q", title="%", scale=alt.Scale(domain=[80, 100])),
            color=alt.Color("Seri:N", scale=alt.Scale(domain=["Birleşik SLA", "Hedef"], range=["#D9480F", "#868E96"]),
                            legend=alt.Legend(title=None, orient="bottom")),
            strokeDash=alt.condition(alt.datum.Seri == "Hedef", alt.value([6, 4]), alt.value([0])),
        )
        .properties(height=280)
    )
    st.altair_chart(grafik, width="stretch")
    if a.ardisik_dusus_aylari:
        st.caption(f"{renewal._ay_adi(a.ardisik_dusus_aylari[0])}'dan {renewal._ay_adi(a.ardisik_dusus_aylari[-1])}'a "
                   "kadar her ay düşüş.")

    tablo([{"Ay": renewal._ay_adi(x["ay"]), "Birleşik SLA": yuzde_yaz(D(x["birlesik_sla"])),
            "Hedefin altında": "Evet" if D(x["birlesik_sla"]) < a.sla_hedef else "Hayır",
            "Kanıtsız saat": x["kanitsiz_saat"], "Kanıtsız tutar": tl_yaz(D(x["kanitsiz_tl"]))} for x in a.aylar],
          belirsiz_sutunu=None)

    st.subheader("Önerilen madde")
    anahtar = f"yenileme_onerisi_{b.kod}"
    if anahtar not in st.session_state:
        with st.spinner("Geçmiş sapmalardan madde taslağı yazılıyor…"):
            st.session_state[anahtar] = renewal.oneri_yaz(a)
    o = st.session_state[anahtar]
    with st.container(border=True):
        st.warning(f"**{renewal.TASLAK_ETIKETI}**")
        st.markdown(f"#### {o.madde_basligi}")
        st.text(o.madde_metni)
        st.markdown(f"**Hedef revizyonu:** {o.hedef_revizyonu}")
        st.markdown(f"**Gerekçe:** {o.gerekce}")
        st.caption("Geçmiş rakamları hesap motorundan gelir (yukarıdaki tablo). "
                   + ("Madde metni yapay zekâ taslağıdır." if o.llm else "LLM'e ulaşılamadı; şablon taslak gösteriliyor."))

    st.subheader("Yenileme kararı")
    karar = b.durum.yenileme_karari
    if karar:
        st.success(f"✅ {karar.rol}: {karar.karar} — {karar.zaman}")
        if b.rol == "Satın Alma" and st.button("Kararı geri al", key=f"yk_geri_{b.kod}"):
            b.durum.yenileme_karari = None
            b.kaydet()
            st.rerun()
        return
    if b.rol != "Satın Alma":
        st.info("Yenileme / fesih kararı Satın Alma rolündedir.")
        return
    secenekler = {
        "Önerilen maddelerle yeniden müzakere et (hukuk onayından sonra)": "yeniden_muzakere",
        "Süresinde fesih bildirimi gönder": "fesih",
        "Mevcut şartlarla yenilenmesine izin ver": "yenile",
    }
    secim = st.radio("Karar", list(secenekler), key=f"yk_secim_{b.kod}")
    if st.button("Kararı kaydet", type="primary", key=f"yk_kaydet_{b.kod}"):
        b.durum.yenileme_karari = store.Onay(rol="Satın Alma", karar=secim, zaman=store.zaman_damgasi(),
                                             ozet={"kod": secenekler[secim]})
        b.kaydet()
        st.rerun()
