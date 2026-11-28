"""İlişki haritası: proje → tedarikçi → sözleşme → belgeler (bulgunun hangi belgeden geldiği zinciri)."""

from __future__ import annotations

import streamlit as st

from mutabik.engine.money import tarih_yaz, tl_yaz, yuzde_yaz
from mutabik.portfolio import FATURALAR, KISILER, PROJELER

from . import h

AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def _kisa_tarih(t) -> str:
    return f"{AY_KISA[t.month - 1]} {t.year}" if t else "—"


def satir(kod, d, s) -> str:
    f = FATURALAR[kod]
    p = PROJELER[f.proje]
    v = d.vaka
    if s.sla and s.sla.birlesik_oran is not None:
        hedef = v.sla_kurallari[0].hedef_oran
        renk = "#C92A2A" if s.sla.birlesik_oran < hedef else "#1B7F55"
        alt = f'{h.e(f.hizmet)} · <b style="color:{renk}">SLA {yuzde_yaz(s.sla.birlesik_oran)}</b> · hedef {yuzde_yaz(hedef)}'
    else:
        fk = v.fiyat_kurallari[-1] if v.fiyat_kurallari else None
        alt = f"{h.e(f.hizmet)} · {h.e(fk.birim.capitalize())}: {tl_yaz(fk.birim_fiyat)}" if fk else h.e(f.hizmet)
    if s.kritik and s.kritik.bulgu and s.kritik.kalan_gun >= 0:
        etiket = h.pill(f"Fesih: {s.kritik.son_bildirim.day} {AY_KISA[s.kritik.son_bildirim.month - 1]}", "amber")
    elif s.fark_net > 0:
        etiket = h.pill(f"{tl_yaz(s.fark_net)} fark", "kirmizi")
    else:
        etiket = h.pill("Uyumlu", "yesil")
    sure = s.sure
    belgeler = "".join(
        f'<div class="m-belge" style="background:#fff;border:1px solid #E7E9F0;margin-bottom:8px;padding:8px 12px">'
        f'{h.pill(b.tur, {"PDF": "kirmizi", "FOTO": "amber", "XML": "mavi", "CSV": "yesil"}[b.tur])}'
        f'<span class="ad" style="font-size:14.5px">{h.e(b.aciklama if b.etiket == "Kurallar" else b.ad.split(".")[0].replace("_", " ").capitalize())}</span></div>'
        for b in f.belgeler)
    tedarikci_kisi = KISILER[f.tedarikci_kisi]
    return h.tek(f"""<div class="m-harita" style="background:{p.renk}0D">
      <div class="m-ok"><div class="m-hkutu dolu" style="background:{p.renk}"><div style="font-weight:800;font-size:17px">{h.e(p.ad)}</div>
        <div style="opacity:.85;font-size:13.5px;margin-bottom:8px">{h.e(p.aciklama)}</div>{h.ekip(p.ekip, 26, beyaz=True)}</div></div>
      <div class="m-ok"><a class="m-link" href="{h.link(s='fatura', f=kod)}" target="_self"><div class="m-hkutu" style="border-color:{p.renk}">
        {h.pill("TEDARİKÇİ", "yesil" if p.kod == "gebze" else "mor" if p.kod == "ankara" else "mavi")}
        <div style="font-weight:800;font-size:17px;margin-top:6px">{h.e(f.tedarikci)}</div>
        <div style="font-size:14px;color:#4B5563">{alt}</div>
        <div style="display:flex;gap:6px;align-items:center;margin-top:8px">{h.avatar(f.tedarikci_kisi, 24)}<span style="font-size:14px">{h.e(tedarikci_kisi.ad)}</span></div>
      </div></a></div>
      <div class="m-ok"><a class="m-link" href="{h.link(s='sozlesmeler', f=kod)}" target="_self"><div class="m-hkutu" style="border:1px solid #E7E9F0">
        <div style="font-weight:700">{h.e(f.sozlesme_adi.capitalize())}</div>
        <div style="color:#6B7280;font-size:13.5px">{_kisa_tarih(sure.baslangic if sure else None)} – {_kisa_tarih(sure.bitis if sure else None)}</div>
        <div style="margin-top:6px">{etiket}</div></div></a></div>
      <div>{belgeler}</div></div>""")


def goster(durumlar, sonuclar) -> None:
    belge = sum(len(f.belgeler) for f in FATURALAR.values())
    kisiler = {k for p in PROJELER.values() for k in p.ekip}
    sol, sag = st.columns([2, 3], vertical_alignment="bottom")
    sol.markdown(h.tek(f'<div class="m-kirinti">{len(PROJELER)} proje · {len(kisiler)} kişi · {len(FATURALAR)} tedarikçi · '
                       f'{len(FATURALAR)} sözleşme · {belge} belge</div><div class="m-h1">İlişki haritası</div>'), unsafe_allow_html=True)
    sag.markdown(h.tek('<div style="display:flex;gap:8px;justify-content:flex-end">' + "".join(
        f'<span class="m-pill" style="background:{p.renk}1A;color:{p.renk};font-size:14px;padding:6px 12px">'
        f'<span style="width:9px;height:9px;border-radius:3px;background:{p.renk}"></span>{h.e(p.ad)}</span>' for p in PROJELER.values())
        + "</div>"), unsafe_allow_html=True)
    h.yaz('<div class="m-kart" style="padding:8px 22px 4px"><div class="m-harita" style="padding:10px 22px;margin:0;font-size:13px;'
          'font-weight:700;color:#6B7280;letter-spacing:.05em"><div>PROJE</div><div>TEDARİKÇİ</div><div>SÖZLEŞME</div><div>BELGELER</div></div></div>')
    sirali = sorted(FATURALAR, key=lambda k: (list(PROJELER).index(FATURALAR[k].proje), not FATURALAR[k].belgeli))
    h.yaz("".join(satir(kod, durumlar[kod], sonuclar[kod]) for kod in sirali))
    st.caption("Her belge yapay zekânın okuduğu kaynaktır. Bir bulguya tıklandığında hangi belgeden ve maddeden geldiği bu zincir üzerinden gösterilir.")
