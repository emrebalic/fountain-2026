"""Fatura panosu: özet kartları ve durum kolonları (kanban)."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from mutabik.engine.money import tl_yaz
from mutabik.portfolio import FATURALAR, KOLONLAR, MUHASEBE, donem_adi, kolon

from . import h

KOLON_TONU = {"İnceleme gerekli": "kirmizi", "İş sahibine soruldu": "amber", "Uyumlu": "yesil", "ERP'ye gönderildi": "gri"}


def etiketler(d, s) -> list[str]:
    out = []
    if s.fark_net > 0:
        out.append(h.pill(f"{tl_yaz(s.fark_net)} fark", "kirmizi"))
    if s.sla_indirimi > 0:
        out.append(h.pill("SLA", "gri"))
    if s.fiyat_farki > 0:
        out.append(h.pill("Fiyat", "gri"))
    if s.belirsiz_bedel > 0:
        out.append(h.pill("Onay bekleyen kanıt", "amber"))
    return out


def kart(kod, d, s, k) -> str:
    f = FATURALAR[kod]
    tags = etiketler(d, s)
    alt_sol = f.fatura_no
    if k == "Uyumlu":
        tags = [h.pill("Onaya hazır", "yesil")]
        alt_sol = ""
    elif k == "ERP'ye gönderildi":
        onay = d.muhasebe_onayi
        tags = [h.pill("Düzeltme istendi" if "Düzeltme" in onay.karar else "Onaylandı", "gri")]
        alt_sol = ""
    durum_yazi = ""
    if k == "İş sahibine soruldu":
        durum_yazi = "Cevap bekleniyor"
    elif k == "İnceleme gerekli" and any(m.durum == "taslak" for m in d.mesajlar):
        durum_yazi = "Soru taslağı hazır"
    kisi = MUHASEBE if k == "ERP'ye gönderildi" else f.sorumlu
    return h.tek(f"""
    <a class="m-link" href="{h.link(s='fatura', f=kod)}" target="_self"><div class="m-fkart">
      <div class="ust">{h.logo_kutu(f.kisa, f.renk)}<div><div class="ad">{h.e(f.tedarikci)}</div>
      <div class="alt">{h.e(f.hizmet)} · {tl_yaz(s.faturalanan_net)}</div></div></div>
      <div class="etiketler">{''.join(tags)}</div>
      <div class="alt-satir"><span>{alt_sol}</span><span style="margin-left:auto">{durum_yazi}</span>{h.avatar(kisi, 28)}</div>
    </div></a>""")


def goster(durumlar, sonuclar, kisi, arama: str = "") -> None:
    gorunum = st.query_params.get("g", "pano")
    sol, sag = st.columns([4, 1], vertical_alignment="bottom")
    with sol:
        donemler = " · ".join(dict.fromkeys(donem_adi(d.vaka) for d in durumlar.values()))
        h.yaz(f'<div class="m-kirinti">Hizmet faturaları · {h.e(donemler)}</div><div class="m-h1">Fatura panosu</div>')
    with sag:
        aktif = "background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.08);"
        h.yaz(f'<div style="display:flex;justify-content:flex-end"><div style="display:flex;background:#E9ECF2;border-radius:14px;padding:4px">'
              f'<a class="m-link" href="{h.link(s="pano", g="pano")}" target="_self"><div style="padding:7px 18px;border-radius:10px;font-weight:600;{aktif if gorunum == "pano" else ""}">Pano</div></a>'
              f'<a class="m-link" href="{h.link(s="pano", g="liste")}" target="_self"><div style="padding:7px 18px;border-radius:10px;font-weight:600;{aktif if gorunum == "liste" else ""}">Liste</div></a>'
              f'</div></div>')

    kodlar = [k for k in FATURALAR if not arama or arama.casefold() in
              (FATURALAR[k].tedarikci + FATURALAR[k].hizmet + FATURALAR[k].fatura_no).casefold()]

    toplam_fark = sum((sonuclar[k].fark_net for k in FATURALAR), Decimal(0))
    uyumlu = sum(1 for k in FATURALAR if sonuclar[k].fark_net == 0)
    c = st.columns(3)
    c[0].markdown(h.tek(f'<div class="m-ozet"><span class="sayi" style="background:#E8F0FE;color:#2457C5">{len(FATURALAR)}</span>fatura kontrol edildi</div>'), unsafe_allow_html=True)
    c[1].markdown(h.tek(f'<div class="m-ozet"><span class="sayi" style="background:#E6F6EE;color:#1B7F55">{uyumlu}</span>sözleşmeyle uyumlu</div>'), unsafe_allow_html=True)
    c[2].markdown(h.tek(f'<div class="m-ozet kirmizi"><span style="font-size:28px;font-weight:800;color:#C92A2A">{tl_yaz(toplam_fark)}</span>'
                        f'<span style="color:#C92A2A">fark yakalandı (net)</span></div>'), unsafe_allow_html=True)
    st.write("")

    if arama and not kodlar:
        st.info(f"'{arama}' ile eşleşen fatura yok. Tedarikçi adı, hizmet türü veya fatura numarasıyla arayabilirsiniz.")
        return
    if arama:
        st.caption(f"'{arama}' için {len(kodlar)} fatura gösteriliyor. Aramayı temizleyerek tümünü görebilirsiniz.")

    if gorunum == "liste":
        satirlar = []
        for kod in kodlar:
            f, s, d = FATURALAR[kod], sonuclar[kod], durumlar[kod]
            k = kolon(d, s)
            satirlar.append(
                f'<a class="m-link" href="{h.link(s="fatura", f=kod)}" target="_self"><div class="m-belge" style="background:#fff;border:1px solid #E7E9F0">'
                f'{h.logo_kutu(f.kisa, f.renk)}<div><div class="ad">{h.e(f.tedarikci)}</div><div class="alt">{h.e(f.hizmet)} · {f.fatura_no}</div></div>'
                f'<div class="sag" style="display:flex;gap:18px;align-items:center"><span>{tl_yaz(s.faturalanan_net)}</span>'
                f'{h.pill(f"{tl_yaz(s.fark_net)} fark", "kirmizi") if s.fark_net else h.pill("Fark yok", "yesil")}'
                f'{h.pill(k, KOLON_TONU[k])}{h.avatar(f.sorumlu)}</div></div></a>')
        h.yaz("".join(satirlar))
        return

    kolonlar = st.columns(4)
    for kol, ad in zip(kolonlar, KOLONLAR):
        kartlar = [kod for kod in kodlar if kolon(durumlar[kod], sonuclar[kod]) == ad]
        fg, bg = h.TONLAR[KOLON_TONU[ad]]
        govde = "".join(kart(kod, durumlar[kod], sonuclar[kod], ad) for kod in kartlar)
        kol.markdown(h.tek(f'<div class="m-kolon"><div class="bas">{ad}<span class="m-pill" style="color:{fg};background:#fff">{len(kartlar)}</span></div>{govde}</div>'),
                     unsafe_allow_html=True)
