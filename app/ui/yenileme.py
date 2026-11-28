"""Yenileme: 6 aylık tedarikçi geçmişi ve önerilen madde (taslak etiketiyle); karar Satın Alma'da."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from mutabik import renewal, store
from mutabik.engine.money import D, tl_yaz, yuzde_yaz
from mutabik.portfolio import FATURALAR, KISILER, SATINALMA

from . import h


def goster(kod, durumlar, sonuclar, kisi) -> None:
    f = FATURALAR.get(kod)
    d = durumlar.get(kod)
    h.yaz(f'<div class="m-kirinti"><a href="{h.link(s="kritik")}" target="_self">Kritik tarihler</a> / {h.e(f.tedarikci if f else "")}</div>'
          f'<div class="m-h1">Yenileme önerisi · {h.e(f.tedarikci if f else "")}</div>')
    a = renewal.analiz(kod)
    if a is None or not a.veri_yeterli:
        st.info(f"Eğilim için veri yetersiz (en az 6 aylık geçmiş gerekir; bu tedarikçi için {a.ay_sayisi if a else 0} ay var). "
                "Madde önerisi üretilmedi.")
        return

    kutular = [
        ("Hedef altı ay", f"{a.hedef_alti_ay_sayisi}/{a.ay_sayisi}", "kirmizi"),
        ("Son ay birleşik SLA", f"{yuzde_yaz(D(a.aylar[-1]['birlesik_sla']))} (hedef {yuzde_yaz(a.sla_hedef)})", "kirmizi"),
        ("Kanıtsız saat (6 ay)", f"{a.kanitsiz_toplam_saat} saat · {a.kanitsiz_ay_sayisi} ayda", ""),
        ("Kanıtsız tutar", tl_yaz(a.kanitsiz_toplam_tl), ""),
    ]
    for c, (et, deg, ton) in zip(st.columns(4), kutular):
        c.markdown(h.tek(f'<div class="m-metrik {ton}"><div class="et">{et}</div><div class="deg" style="font-size:22px">{h.e(deg)}</div></div>'),
                   unsafe_allow_html=True)
    st.write("")

    sol, sag = st.columns([1.35, 1], gap="medium")
    with sol:
        with st.container(key=f"kart_gecmis_{kod}"):
            st.markdown("**Birleşik SLA — son 6 ay**")
            aylar = [renewal._ay_adi(x["ay"]) for x in a.aylar]
            df = pd.DataFrame({  # float yalnızca çizim için; hesaplar motorda Decimal
                "Ay": aylar * 2, "Seri": ["Birleşik SLA"] * len(aylar) + ["Hedef"] * len(aylar),
                "Oran": [float(D(x["birlesik_sla"]) * 100) for x in a.aylar] + [float(a.sla_hedef * 100)] * len(aylar)})
            grafik = (alt.Chart(df).mark_line(point=True).encode(
                x=alt.X("Ay:N", sort=aylar, title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Oran:Q", title="%", scale=alt.Scale(domain=[80, 100])),
                color=alt.Color("Seri:N", scale=alt.Scale(domain=["Birleşik SLA", "Hedef"], range=["#E03131", "#9AA1AE"]),
                                legend=alt.Legend(title=None, orient="bottom")),
                strokeDash=alt.condition(alt.datum.Seri == "Hedef", alt.value([6, 4]), alt.value([0])),
            ).properties(height=260))
            st.altair_chart(grafik, width="stretch")
            if a.ardisik_dusus_aylari:
                st.caption(f"{renewal._ay_adi(a.ardisik_dusus_aylari[0])}'dan {renewal._ay_adi(a.ardisik_dusus_aylari[-1])}'a kadar her ay düşüş.")
            satirlar = "".join(
                f'<div class="m-hesap"><span>{renewal._ay_adi(x["ay"])}</span>'
                f'<span style="color:{"#C92A2A" if D(x["birlesik_sla"]) < a.sla_hedef else "#1B7F55"};font-weight:600">{yuzde_yaz(D(x["birlesik_sla"]))}</span>'
                f'<span class="tut">{D(x["kanitsiz_saat"])} saat kanıtsız</span><span class="tut">{tl_yaz(D(x["kanitsiz_tl"]))}</span></div>'
                for x in a.aylar)
            h.yaz(satirlar)
    with sag:
        anahtar = f"yenileme_onerisi_{kod}"
        if anahtar not in st.session_state:
            with st.spinner("Geçmiş sapmalardan madde taslağı yazılıyor…"):
                st.session_state[anahtar] = renewal.oneri_yaz(a)
        o = st.session_state[anahtar]
        with st.container(key=f"kart_oneri_{kod}"):
            h.yaz(f'<div style="margin-bottom:10px">{h.durum_etiketi(renewal.TASLAK_ETIKETI.upper(), "amber")}</div>'
                  f'<div style="font-weight:800;font-size:18px;margin-bottom:8px">{h.e(o.madde_basligi)}</div>')
            st.text(o.madde_metni)
            h.yaz(f'<div class="m-oneri"><b>Hedef revizyonu:</b> {h.e(o.hedef_revizyonu)}</div>'
                  f'<div style="font-size:14.5px"><b>Gerekçe:</b> {h.e(o.gerekce)}</div>')
            st.caption("Geçmiş rakamları hesap motorundan gelir (soldaki tablo). "
                       + ("Madde metni yapay zekâ taslağıdır." if o.llm else "LLM'e ulaşılamadı; şablon taslak gösteriliyor."))

        with st.container(key=f"kart_ykarar_{kod}"):
            h.yaz(f'<div style="font-weight:700;font-size:18px;margin-bottom:8px">Yenileme kararı</div>'
                  f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">{h.avatar(SATINALMA)}'
                  f'<span style="color:#6B7280">Karar:</span><b>{h.e(KISILER[SATINALMA].ad)}</b></div>')
            if d and d.yenileme_karari:
                st.success(f"✅ {d.yenileme_karari.karar} — {d.yenileme_karari.zaman}")
                if kisi == SATINALMA and st.button("Kararı geri al", key=f"yk_geri_{kod}"):
                    d.yenileme_karari = None
                    store.kaydet(d)
                    h.bildir("Yenileme kararı geri alındı.", "↩️")
                    st.rerun()
                return
            secenekler = ["Koşullu fesih bildirimi gönder, önerilen maddelerle yeniden müzakere et",
                          "Süresinde fesih bildirimi gönder", "Mevcut şartlarla yenilenmesine izin ver"]
            secim = st.radio("Karar", secenekler, key=f"yk_secim_{kod}", label_visibility="collapsed", disabled=kisi != SATINALMA)
            if st.button("Kararı kaydet", type="primary", key=f"yk_kaydet_{kod}", width="stretch", disabled=kisi != SATINALMA):
                d.yenileme_karari = store.Onay(rol="Satın Alma", karar=secim + " (gönderim simülasyon)",
                                               zaman=store.zaman_damgasi(), not_=KISILER[kisi].ad)
                store.kaydet(d)
                h.bildir("Yenileme kararı kaydedildi.")
                st.rerun()
            if kisi != SATINALMA:
                st.caption(f"Yenileme / fesih kararı Satın Alma'dadır ({KISILER[SATINALMA].ad}).")
