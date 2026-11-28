"""Takvim: sözleşme, ödeme ve bildirim tarihleri (tümü veriden ve motordan türetilir)."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

import streamlit as st

from mutabik import config
from mutabik.portfolio import AYLAR, FATURALAR, MUHASEBE, PROJELER, SATINALMA

from . import h, nav

GUNLER = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


@dataclass
class Olay:
    tarih: date
    baslik: str
    proje: str | None
    kisi: str
    ton: str  # risk | yakin | ana | gri


def olaylar(durumlar, sonuclar) -> list[Olay]:
    bugun = config.demo_today()
    out = []
    for kod, f in FATURALAR.items():
        s, v = sonuclar[kod], durumlar[kod].vaka
        kisa = f.tedarikci.split()[0]
        if s.kritik:
            ton = h.kalan_gun_tonu((s.kritik.son_bildirim - bugun).days, bool(s.kritik.otomatik_yenileme_ay))
            out.append(Olay(s.kritik.son_bildirim, f"{kisa} · fesih bildirimi son gün", f.proje, SATINALMA, ton))
        out.append(Olay(v.donem_bitis + timedelta(days=f.vade_gun), f"{kisa} · ödeme vadesi", f.proje, MUHASEBE, "ana"))
        for y in v.yukumlulukler:
            if y.son_tarih:
                out.append(Olay(y.son_tarih, f"{kisa} · {y.ne[:40]}", f.proje, f.sorumlu, "gri"))
    ilk = next(iter(durumlar.values())).vaka.donem_bitis
    sonraki = date(ilk.year + ilk.month // 12, ilk.month % 12 + 1, 1)
    sonraki = date(sonraki.year, sonraki.month, calendar.monthrange(sonraki.year, sonraki.month)[1])
    out.append(Olay(sonraki, f"{AYLAR[sonraki.month - 1]} faturaları bekleniyor", None, MUHASEBE, "gri"))
    return sorted(out, key=lambda o: o.tarih)


def goster(durumlar, sonuclar) -> None:
    bugun = config.demo_today()
    if "takvim_ay" not in st.session_state:  # varsayılan: bir sonraki ay (fesih son günleri orada)
        sonraki = date(bugun.year + bugun.month // 12, bugun.month % 12 + 1, 1)
        st.session_state["takvim_ay"] = (sonraki.year, sonraki.month)
    yil, ay = st.session_state["takvim_ay"]
    olay_listesi = olaylar(durumlar, sonuclar)
    bu_ay = [o for o in olay_listesi if (o.tarih.year, o.tarih.month) == (yil, ay)]
    onceki = date(yil, ay, 1) - timedelta(days=1)
    sonraki = date(yil, ay, 28) + timedelta(days=5)

    def sag():
        c1, c2, c3 = st.columns([1, 1.4, 1], vertical_alignment="center")
        if c1.button("Önceki", icon=":material/chevron_left:", key="takvim_onceki", width="stretch"):
            st.session_state["takvim_ay"] = (onceki.year, onceki.month)
            st.rerun()
        c2.markdown(f'<div style="text-align:center;font-weight:600">{AYLAR[ay - 1]} {yil}</div>', unsafe_allow_html=True)
        if c3.button("Sonraki", icon=":material/chevron_right:", key="takvim_sonraki", width="stretch"):
            st.session_state["takvim_ay"] = (sonraki.year, sonraki.month)
            st.rerun()

    h.sayfa_basi("Tüm projelerin sözleşme, ödeme ve bildirim tarihleri", "Takvim",
                 "Kırmızı: kaçarsa sözleşme uzar (30 gün içinde) · turuncu: 90 gün içinde · lacivert: ödeme vadesi",
                 sag=sag, oran=(2.2, 1.3))

    sol, sag_kol = st.columns([2.4, 1], gap="medium")
    with sol:
        h.bolum("Ay görünümü", f"{AYLAR[ay - 1]} {yil}")  # sağdaki ajanda başlığıyla aynı hizada
        hucreler = []
        for g in calendar.Calendar(firstweekday=0).itermonthdates(yil, ay):
            olay_html = "".join(
                f'<div class="m-olay" style="color:{h.TONLAR[o.ton][0]};background:{h.TONLAR[o.ton][1]};'
                f'border-color:{h.TONLAR[o.ton][2]}">{h.e(o.baslik)}</div>' for o in olay_listesi if o.tarih == g)
            sinif = "g" + (" disari" if g.month != ay else "") + (" bugun" if g == bugun else "")
            hucreler.append(f'<div class="{sinif}"><span class="gun">{g.day}</span>{olay_html}</div>')
        h.yaz(f'<div class="m-takvim">{"".join(f"<div class=gb>{g}</div>" for g in GUNLER)}{"".join(hucreler)}</div>')
    with sag_kol:
        h.bolum(f"{AYLAR[ay - 1]} ajandası", f"{len(bu_ay)} etkinlik")
        if bu_ay:
            h.yaz(h.tablo([("Tarih", "sol"), ("Etkinlik", "sol")], [
                [f'<b class="m-sayi" style="color:{h.TONLAR[o.ton][0]}">{o.tarih:%d.%m}</b>',
                 h.ikili(h.e(o.baslik), h.e(PROJELER[o.proje].ad) if o.proje else "Tüm projeler")] for o in bu_ay]))
        else:
            st.caption("Bu ay etkinlik yok.")
        for o in bu_ay:
            if o.ton == "risk":
                h.yaz(f'<div class="m-uyari risk" style="margin-top:12px"><b>{o.tarih.day} {AYLAR[o.tarih.month - 1]}</b> '
                      f'{h.e(o.baslik.split(" · ")[0])} fesih bildirimi kaçarsa sözleşme kendiliğinden uzar.</div>')
                nav.link("kritik", "Kritik tarihlerde aç", icon=":material/arrow_forward:")
