"""Tedarikçiler: SLA performansı, Kasım farkı, bitiş tarihi ve durum."""

from __future__ import annotations

import streamlit as st

from mutabik.engine.money import tarih_yaz, tl_yaz, yuzde_yaz
from mutabik.portfolio import FATURALAR, KISILER, donem_adi

from . import h

AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def kart(kod, d, s) -> str:
    f = FATURALAR[kod]
    v = d.vaka
    sahip = KISILER[f.sorumlu]
    if s.sla and s.sla.birlesik_oran is not None:
        hedef = v.sla_kurallari[0].hedef_oran
        kotu = s.sla.birlesik_oran < hedef
        renk = "#E03131" if kotu else "#1F9D6B"
        genislik = int(s.sla.birlesik_oran * 100)  # yalnızca çubuk genişliği (görsel)
        sla = (f'<div style="display:flex;justify-content:space-between;color:#6B7280;font-size:14px;margin-top:14px">'
               f'<span>{h.e(donem_adi(v))} SLA · hedef {yuzde_yaz(hedef)}</span><b style="color:{renk};margin-left:auto">{yuzde_yaz(s.sla.birlesik_oran)}</b></div>'
               f'<div class="m-bar"><div style="width:{genislik}%;background:{renk}"></div></div>')
    else:
        sla = '<div style="color:#6B7280;font-size:14px;margin:14px 0 18px">Bu sözleşmede SLA tanımlı değil</div>'
    fark = (f'<div class="deg" style="color:#C92A2A">{tl_yaz(s.fark_net)}</div>' if s.fark_net > 0 else '<div class="deg">—</div>')
    bitis = s.sure.bitis if s.sure else None
    bitis_yazi = f"{bitis.day} {AY_KISA[bitis.month - 1]} {bitis.year}" if bitis else "—"
    if s.sla and s.sla_indirimi:
        durum = h.pill("Yeniden pazarlık önerilir", "kirmizi")
    elif s.fiyat_farki:
        durum = h.pill("Fiyatı yanlış uyguladı", "amber")
    elif s.fark_net:
        durum = h.pill("Faturada fark var", "kirmizi")
    else:
        durum = h.pill("Sorunsuz", "yesil")
    hedef_link = h.link(s="yenileme", f=kod) if kod == "vaka1_atlas_netorbit" else h.link(s="fatura", f=kod)
    return h.tek(f"""<a class="m-link" href="{hedef_link}" target="_self"><div class="m-tkart">
      <div style="display:flex;gap:12px;align-items:center">{h.logo_kutu(f.kisa, f.renk, 44)}
      <div><div style="font-weight:700;font-size:17px">{h.e(f.tedarikci)}</div><div style="color:#6B7280;font-size:14px">{h.e(f.hizmet)}</div></div></div>
      {sla}
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
        <div class="m-bilgi"><div class="et">{h.e(donem_adi(v))} farkı</div>{fark}</div>
        <div class="m-bilgi"><div class="et">Bitiş</div><div class="deg">{bitis_yazi}</div></div></div>
      <div style="display:flex;align-items:center;gap:8px;margin:14px 0 10px">{h.avatar(sahip.kod)}<span style="color:#6B7280">Sorumlu:&nbsp;</span><b>{h.e(sahip.ad)}</b><span style="margin-left:auto">{h.avatar(f.tedarikci_kisi)}</span></div>
      {durum}</div></a>""")


def goster(durumlar, sonuclar) -> None:
    farkli = sum(1 for s in sonuclar.values() if s.fark_net > 0)
    ihlal = sum(1 for s in sonuclar.values() if s.sla and s.sla_indirimi)
    sol, sag = st.columns([3, 2], vertical_alignment="bottom")
    sol.markdown(h.tek(f'<div class="m-kirinti">Dış kaynak hizmet tedarikçileri · {h.e(donem_adi(next(iter(durumlar.values())).vaka))}</div><div class="m-h1">Tedarikçiler</div>'),
                 unsafe_allow_html=True)
    sag.markdown(h.tek(f'<div style="display:flex;gap:8px;justify-content:flex-end">'
                       f'<span class="m-pill" style="background:#fff;border:1px solid #E7E9F0">{len(FATURALAR)} aktif</span>'
                       f'{h.pill(f"{farkli} faturada fark", "kirmizi")}{h.pill(f"{ihlal} SLA ihlali", "kirmizi")}</div>'),
                 unsafe_allow_html=True)
    cols = st.columns(3)
    for i, kod in enumerate(FATURALAR):
        cols[i % 3].markdown(kart(kod, durumlar[kod], sonuclar[kod]), unsafe_allow_html=True)
    st.caption("SLA oranları destek ve teslim kayıtlarından kodla hesaplanır.")
