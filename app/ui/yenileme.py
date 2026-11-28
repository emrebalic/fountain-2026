"""Yenileme: 6 aylık tedarikçi geçmişi ve önerilen madde (taslak etiketiyle); karar Satın Alma'da."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from mutabik import renewal, store
from mutabik.engine.money import D, tl_yaz, yuzde_yaz
from mutabik.portfolio import FATURALAR, KISILER, SATINALMA

from . import h, nav


def goster(kod, durumlar, sonuclar, kisi) -> None:
    f = FATURALAR.get(kod)
    d = durumlar.get(kod)

    def sag():
        if f:
            nav.link("tedarikciler", f"{f.tedarikci} sayfası", icon=":material/storefront:", t=kod)
            nav.link("kritik", "Kritik tarihler", icon=":material/event_upcoming:")

    h.sayfa_basi(f"Tedarikçiler / {h.e(f.tedarikci if f else '')}", f"Yenileme önerisi · {h.e(f.tedarikci if f else '')}",
                 "Geçmiş rakamları hesap motorundan gelir; madde metni yapay zekâ taslağıdır ve hukuk onayı gerektirir.",
                 sag=sag, oran=(4, 1.2))
    a = renewal.analiz(kod)
    if a is None or not a.veri_yeterli:
        h.yaz(f'<div class="m-uyari bilgi">Eğilim için veri yetersiz (en az 6 aylık geçmiş gerekir; bu tedarikçi için '
              f'{a.ay_sayisi if a else 0} ay var). Madde önerisi üretilmedi.</div>')
        return

    h.serit([
        ("Hedef altı ay", f"{a.hedef_alti_ay_sayisi}/{a.ay_sayisi}", "birleşik SLA", "risk"),
        ("Son ay birleşik SLA", yuzde_yaz(D(a.aylar[-1]["birlesik_sla"])), f"hedef {yuzde_yaz(a.sla_hedef)}", "risk"),
        ("Kanıtsız faturalanan", f"{a.kanitsiz_toplam_saat} saat", f"{a.kanitsiz_ay_sayisi} ayda", None),
        ("Kanıtsız tutar", tl_yaz(a.kanitsiz_toplam_tl), "6 ay, KDV hariç", None),
    ])

    sol, sag_kol = st.columns([1.3, 1], gap="medium")
    with sol:
        h.bolum("Birleşik SLA, son 6 ay", "")
        aylar = [renewal._ay_adi(x["ay"]) for x in a.aylar]
        df = pd.DataFrame({  # float yalnızca çizim için; hesaplar motorda Decimal
            "Ay": aylar * 2, "Seri": ["Birleşik SLA"] * len(aylar) + ["Hedef"] * len(aylar),
            "Oran": [float(D(x["birlesik_sla"]) * 100) for x in a.aylar] + [float(a.sla_hedef * 100)] * len(aylar)})
        grafik = (alt.Chart(df).mark_line(point=True, strokeWidth=2).encode(
            x=alt.X("Ay:N", sort=aylar, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Oran:Q", title="%", scale=alt.Scale(domain=[80, 100])),
            color=alt.Color("Seri:N", scale=alt.Scale(domain=["Birleşik SLA", "Hedef"], range=["#D92D20", "#98A2B3"]),
                            legend=alt.Legend(title=None, orient="bottom")),
            strokeDash=alt.condition(alt.datum.Seri == "Hedef", alt.value([6, 4]), alt.value([0])),
        ).properties(height=240))
        st.altair_chart(grafik, width="stretch")
        if a.ardisik_dusus_aylari:
            st.caption(f"{renewal._ay_adi(a.ardisik_dusus_aylari[0])}'dan {renewal._ay_adi(a.ardisik_dusus_aylari[-1])}'a kadar her ay düşüş.")
        h.yaz(h.tablo([("Ay", "sol"), ("Birleşik SLA", "sag"), ("Kanıtsız saat", "sag"), ("Tutar", "sag")], [
            [renewal._ay_adi(x["ay"]),
             f'<span style="color:{h.TONLAR["risk" if D(x["birlesik_sla"]) < a.sla_hedef else "ok"][0]}">{yuzde_yaz(D(x["birlesik_sla"]))}</span>',
             f'{D(x["kanitsiz_saat"])}', tl_yaz(D(x["kanitsiz_tl"]))] for x in a.aylar]))
    with sag_kol:
        anahtar = f"yenileme_onerisi_{kod}"
        if anahtar not in st.session_state:
            with st.spinner("Geçmiş sapmalardan madde taslağı yazılıyor…"):
                st.session_state[anahtar] = renewal.oneri_yaz(a)
        o = st.session_state[anahtar]
        h.bolum("Önerilen madde", "")  # soldaki grafik başlığıyla aynı hizada
        with st.container(key=f"kutu_oneri_{kod}"):
            h.yaz(f'<div style="margin-bottom:8px">{h.etiket(renewal.TASLAK_ETIKETI, "yz")}</div>'
                  f'<div style="font-weight:600;font-size:16px;margin-bottom:6px">{h.e(o.madde_basligi)}</div>')
            st.text(o.madde_metni)
            h.yaz(h.yz_notu(o.hedef_revizyonu, "Hedef revizyonu") + f'<div style="font-size:13.5px;margin-top:6px">'
                  f'<b>Gerekçe:</b> {h.e(o.gerekce)}</div>')
            st.caption("Madde metni yapay zekâ taslağıdır." if o.llm else "LLM'e ulaşılamadı; şablon taslak gösteriliyor.")
        st.write("")
        with st.container(key=f"kutu_ykarar_{kod}"):
            h.yaz(f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">'
                  f'<b style="font-size:14px">Yenileme kararı</b><span class="m-kucuk" style="display:flex;gap:6px;align-items:center">'
                  f'{h.avatar(SATINALMA, 22)}Karar: <b>{h.e(KISILER[SATINALMA].ad)}</b></span></div>')
            if d and d.yenileme_karari:
                h.yaz(f'<div class="m-uyari ok"><b>{h.e(d.yenileme_karari.karar)}</b><br>'
                      f'<span class="m-kucuk">{h.e(d.yenileme_karari.zaman)}</span></div>')
                if kisi == SATINALMA and st.button("Kararı geri al", key=f"yk_geri_{kod}"):
                    d.yenileme_karari = None
                    store.kaydet(d)
                    h.bildir("Yenileme kararı geri alındı.")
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
