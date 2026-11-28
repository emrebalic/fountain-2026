"""Takvim: sözleşme, ödeme ve bildirim tarihleri (tümü veriden ve motordan türetilir)."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

import streamlit as st

from mutabik import config
from mutabik.portfolio import FATURALAR, MUHASEBE, PROJELER

from . import h

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
GUNLER = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


@dataclass
class Olay:
    tarih: date
    baslik: str
    proje: str | None
    kisi: str
    acil: bool = False


def olaylar(durumlar, sonuclar) -> list[Olay]:
    out = []
    for kod, f in FATURALAR.items():
        s, v = sonuclar[kod], durumlar[kod].vaka
        kisa = f.tedarikci.split()[0]
        if s.kritik:
            out.append(Olay(s.kritik.son_bildirim, f"{kisa} · fesih bildirimi son gün", f.proje, "KY",
                            acil=bool(s.kritik.bulgu and s.kritik.kalan_gun >= 0)))
        out.append(Olay(v.donem_bitis + timedelta(days=f.vade_gun), f"{kisa} · ödeme vadesi", f.proje, MUHASEBE))
        for y in v.yukumlulukler:
            if y.son_tarih:
                out.append(Olay(y.son_tarih, f"{kisa} · {y.ne[:40]}", f.proje, f.sorumlu))
    ilk = next(iter(durumlar.values())).vaka.donem_bitis
    sonraki_ay_sonu = date(ilk.year + (ilk.month // 12), ilk.month % 12 + 1, 1)
    sonraki_ay_sonu = date(sonraki_ay_sonu.year, sonraki_ay_sonu.month, calendar.monthrange(sonraki_ay_sonu.year, sonraki_ay_sonu.month)[1])
    out.append(Olay(sonraki_ay_sonu, f"{AYLAR[sonraki_ay_sonu.month - 1]} faturaları bekleniyor", None, MUHASEBE))
    return sorted(out, key=lambda o: o.tarih)


def renk(o: Olay) -> tuple[str, str]:
    if o.acil:
        return "#B35C00", "#FFF1DC"
    if o.proje:
        p = PROJELER[o.proje].renk
        return p, p + "1A"
    return "#4B5563", "#EEF0F4"


def goster(durumlar, sonuclar, ay_param: str | None) -> None:
    bugun = config.demo_today()
    if ay_param:
        yil, ay = map(int, ay_param.split("-"))
    else:
        sonraki = date(bugun.year + bugun.month // 12, bugun.month % 12 + 1, 1)
        yil, ay = sonraki.year, sonraki.month
    olay_listesi = olaylar(durumlar, sonuclar)
    bu_ay = [o for o in olay_listesi if (o.tarih.year, o.tarih.month) == (yil, ay)]

    h.yaz('<div class="m-kirinti">Tüm projelerin sözleşme, ödeme ve bildirim tarihleri</div><div class="m-h1">Takvim</div>')
    h.yaz('<div style="display:flex;gap:8px;align-items:center;margin-bottom:14px"><span style="color:#6B7280">Projeler:</span>'
          + "".join(f'<span class="m-pill" style="background:{p.renk}1A;color:{p.renk};font-size:14px;padding:6px 12px">'
                    f'<span style="width:9px;height:9px;border-radius:3px;background:{p.renk}"></span>{h.e(p.ad)}</span>'
                    for p in PROJELER.values()) + "</div>")

    onceki = date(yil, ay, 1) - timedelta(days=1)
    sonraki = date(yil, ay, 28) + timedelta(days=5)
    sol, sag = st.columns([2.4, 1], gap="medium")
    with sol:
        hucreler = []
        for g in calendar.Calendar(firstweekday=0).itermonthdates(yil, ay):
            olay_html = "".join(f'<div class="m-olay" style="color:{renk(o)[0]};background:{renk(o)[1]};'
                                f'{"border:2px solid #F0A43A" if o.acil else ""}">{h.e(o.baslik)}</div>'
                                for o in olay_listesi if o.tarih == g)
            sinif = "g" + (" disari" if g.month != ay else "") + (" bugun" if g == bugun else "")
            hucreler.append(f'<div class="{sinif}">{g.day}{olay_html}</div>')
        h.yaz(f"""<div class="m-kart">
          <div style="display:flex;align-items:center;gap:14px;margin-bottom:14px">
          <a class="m-link" href="{h.link(s='takvim', ay=f'{onceki.year}-{onceki.month:02d}')}" target="_self"><span class="m-pill" style="background:#F1F3F7;font-size:16px">‹</span></a>
          <span style="font-size:22px;font-weight:800">{AYLAR[ay - 1]} {yil}</span>
          <a class="m-link" href="{h.link(s='takvim', ay=f'{sonraki.year}-{sonraki.month:02d}')}" target="_self"><span class="m-pill" style="background:#F1F3F7;font-size:16px">›</span></a>
          <span style="margin-left:auto;color:#6B7280">{len(bu_ay)} etkinlik</span></div>
          <div class="m-takvim">{''.join(f'<div class="gb">{g}</div>' for g in GUNLER)}{''.join(hucreler)}</div></div>""")
    with sag:
        satirlar = "".join(
            f'<div style="display:flex;gap:12px;align-items:center;margin-bottom:12px">'
            f'<div class="m-tarihkutu" style="background:{renk(o)[1]};color:{renk(o)[0]};min-width:48px;height:52px">'
            f'<div class="g">{o.tarih.day}</div><div class="a">{AY_KISA[o.tarih.month - 1]}</div></div>'
            f'<div style="flex:1"><div style="font-weight:700;font-size:14.5px">{h.e(o.baslik)}</div>'
            f'<div style="color:#6B7280;font-size:13px">{h.e(PROJELER[o.proje].ad) if o.proje else "Tüm projeler"}</div></div>'
            f'{h.avatar(o.kisi, 28)}</div>' for o in bu_ay) or '<div style="color:#6B7280">Bu ay etkinlik yok.</div>'
        h.yaz(f'<div class="m-kart"><h3>{AYLAR[ay - 1]} ajandası</h3>{satirlar}</div>')
        for o in bu_ay:
            if o.acil:
                h.yaz(f'<div class="m-uyari" style="display:block;color:#7A3E00"><b>{o.tarih.day} {AYLAR[o.tarih.month - 1]}</b> '
                      f'{h.e(o.baslik.split(" · ")[0])} fesih bildirimi kaçarsa sözleşme otomatik uzar. '
                      f'<a href="{h.link(s="kritik")}" target="_self">Ayrıntılar kritik tarihlerde.</a></div>')
