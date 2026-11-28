"""Kritik tarihler: acil fesih bildirimi kartı ve yaklaşan tarihler (kalan gün kodla, DEMO_TODAY'e göre)."""

from __future__ import annotations

import streamlit as st

from mutabik import config, store
from mutabik.engine.deadlines import yenileme_tutari
from mutabik.engine.money import tarih_yaz, tl_yaz, yuzde_yaz
from mutabik.portfolio import AYLAR, FATURALAR, KISILER, SATINALMA, donem_adi

from . import h

AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def uzun_tarih(t) -> str:
    return f"{t.day} {AYLAR[t.month - 1]} {t.year}"


def bildirim_metni(f, d, s) -> str:
    k = s.kritik
    sla = f" {donem_adi(d.vaka)} döneminde birleşik SLA oranı {yuzde_yaz(s.sla.birlesik_oran)} olarak gerçekleşmiş, sözleşmedeki hedefin altında kalmıştır." \
        if s.sla and s.sla_indirimi else ""
    return (f"Sayın {f.tedarikci} yetkilisi,\n\n{f.sozlesme_adi.capitalize()} kapsamında, sözleşmenin {tarih_yaz(k.bitis)} "
            f"tarihinde sona ermesinin ardından aynı şartlarla otomatik olarak yenilenmesini istemediğimizi, "
            f"{s.sure.fesih_ihbar_gun} günlük bildirim süresine uygun olarak bildiririz.{sla}\n\n"
            "Hizmet seviyesi, faturalama kanıtı ve indirim kademelerine ilişkin güncellenmiş şartlarla yeni bir "
            "sözleşme için görüşmeye açığız.\n\nSaygılarımızla,\nAtlas Lojistik A.Ş. — Satın Alma")


def acil_kart(kod, d, s, kisi) -> None:
    f, k = FATURALAR[kod], s.kritik
    sahip = KISILER[f.sorumlu]
    tutar = yenileme_tutari(s.faturalanan_net, k.otomatik_yenileme_ay)
    cakisma = next((b for b in s.bulgular if b.tur == "cakisma"), None)
    kutular = [f'<div class="m-bilgi"><div class="et">Kaçarsa</div><div class="deg">{k.otomatik_yenileme_ay} ay yenileme · ≈ {tl_yaz(tutar)}</div></div>']
    if s.sla and s.sla_indirimi:
        kutular.append(f'<div class="m-bilgi kirmizi"><div class="et">Performans</div><div class="deg">{h.e(donem_adi(d.vaka))} SLA {yuzde_yaz(s.sla.birlesik_oran)} '
                       f'(hedef {yuzde_yaz(d.vaka.sla_kurallari[0].hedef_oran)})</div></div>')
    if cakisma:
        kutular.append(f'<div class="m-bilgi"><div class="et">Dikkat</div><div class="deg">{h.e(cakisma.detay["gecerli_kaynak"].split(",")[0])}: '
                       f'süre {h.e(cakisma.detay["gecerli"])}</div></div>')
    oneri = ("Koşullu fesih bildirimi gönder, SLA performansına göre yeniden pazarlık aç." if s.sla and s.sla_indirimi
             else "Yenileme kararından önce performansı ve fiyatları gözden geçir.")
    with st.container(key=f"kart_acil_{kod}"):
        h.yaz(f"""<div style="display:flex;gap:20px;align-items:center">
          <div class="m-acil" style="border:none;padding:0;margin:0"><div class="gunkutu"><div class="s">{k.kalan_gun}</div><div>gün kaldı</div></div></div>
          <div>{h.durum_etiketi("ACİL · FESİH BİLDİRİMİ", "amber")}
          <div style="font-size:24px;font-weight:800;margin-top:6px">{h.e(f.tedarikci)} · {h.e(f.hizmet)}</div>
          <div style="color:#6B7280">Son bildirim {uzun_tarih(k.son_bildirim)} · sözleşme {uzun_tarih(k.bitis)}'de bitiyor</div></div></div>
          <div style="display:grid;grid-template-columns:repeat({len(kutular)},1fr);gap:12px;margin-top:18px">{''.join(kutular)}</div>
          <div class="m-oneri"><b>Öneri:</b> {oneri}</div>
          <div style="display:flex;gap:18px;align-items:center;margin-bottom:12px">{h.avatar(SATINALMA)}<span>Karar: <b>{h.e(KISILER[SATINALMA].ad)}</b></span>
          {h.avatar(sahip.kod)}<span>Görüş: <b>{h.e(sahip.ad)}</b></span></div>""")
        c1, c2, _ = st.columns([1.2, 1, 2])
        if c1.button("Bildirim taslağı hazırla", type="primary", key=f"bildirim_{kod}", disabled=kisi != SATINALMA):
            d.bildirim_taslagi = bildirim_metni(f, d, s)
            store.kaydet(d)
            h.bildir("Fesih bildirimi taslağı hazırlandı.", "📝")
            st.rerun()
        c2.markdown(h.tek(f'<a class="m-link" href="{h.link(s="yenileme", f=kod)}" target="_self"><div style="background:#F1F3F7;'
                          f'border-radius:12px;padding:10px 16px;text-align:center;font-weight:600">Maddeleri gör</div></a>'), unsafe_allow_html=True)
        if kisi != SATINALMA:
            st.caption(f"Yenileme / fesih kararı Satın Alma'dadır ({KISILER[SATINALMA].ad}). Sağ üstten kullanıcıyı değiştirebilirsiniz.")
        if d.bildirim_taslagi:
            st.text_area("Fesih bildirimi taslağı (gönderim kararı Yenileme sayfasında kaydedilir)", d.bildirim_taslagi,
                         height=220, key=f"bildirim_metin_{kod}")
        if d.yenileme_karari:
            st.success(f"✅ Satın Alma kararı: {d.yenileme_karari.karar} — {d.yenileme_karari.zaman}")


def goster(durumlar, sonuclar, kisi) -> None:
    sol, sag = st.columns([4, 1], vertical_alignment="bottom")
    sol.markdown(h.tek('<div class="m-kirinti">Fesih, yenileme ve fiyat güncelleme tarihleri</div><div class="m-h1">Kritik tarihler</div>'),
                 unsafe_allow_html=True)
    sag.markdown(h.tek(f'<div style="text-align:right;color:#6B7280">Bugün: {tarih_yaz(config.demo_today())}</div>'), unsafe_allow_html=True)

    tarihli = [(kod, sonuclar[kod]) for kod in FATURALAR if sonuclar[kod].kritik]
    acil = [(kod, s) for kod, s in tarihli if s.kritik.bulgu and s.kritik.kalan_gun >= 0]
    for kod, s in acil:
        acil_kart(kod, durumlar[kod], s, kisi)
        st.write("")

    st.markdown("#### Yaklaşan")
    diger = sorted([(kod, s) for kod, s in tarihli if (kod, s) not in acil], key=lambda x: x[1].kritik.kalan_gun)
    cols = st.columns(3)
    for i, (kod, s) in enumerate(diger):
        f, k = FATURALAR[kod], s.kritik
        cols[i % 3].markdown(h.tek(f"""<div class="m-tkart" style="display:flex;gap:16px">
          <div class="m-tarihkutu"><div class="g">{k.son_bildirim.day}</div><div class="a">{AY_KISA[k.son_bildirim.month - 1]}</div></div>
          <div><div style="font-weight:700">{h.e(f.tedarikci)} · {h.e(f.hizmet.lower())}</div>
          <div style="color:#6B7280;font-size:14px;margin:2px 0 8px">Fesih / yenileme bildirimi · sözleşme {uzun_tarih(k.bitis)}'de bitiyor</div>
          {h.pill(f"{k.kalan_gun} gün kaldı", "gri")}</div></div>"""), unsafe_allow_html=True)
