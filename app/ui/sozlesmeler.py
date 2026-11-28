"""Sözleşmeler: liste ve detay (süre, yenileme, çakışma, kaynağa bağlı çıkarılan kurallar)."""

from __future__ import annotations

import streamlit as st

from mutabik.engine.conflicts import ALAN_ADLARI, deger_yaz
from mutabik.engine.money import tarih_yaz, tl_yaz, yuzde_yaz
from mutabik.portfolio import FATURALAR, PROJELER

from . import h


def kurallar(v) -> list[tuple[str, str, str, object]]:
    """(kaynak, ne, değer, kayıt) listesi."""
    out = []
    for k in v.fiyat_kurallari:
        gec = f" · {tarih_yaz(k.gecerlilik_baslangic)}'dan itibaren" if k.gecerlilik_baslangic else ""
        out.append((k.kaynak, f"Birim fiyat — {k.kalem.lower()}{gec}", f"{tl_yaz(k.birim_fiyat)}/{k.birim}", k))
    for k in v.sla_kurallari:
        yontem = {"birlesik": "birleşik", "hedef_bazli": "hedef bazlı", "belirsiz": "yöntem belirsiz"}[k.hesaplama_yontemi]
        out.append((k.kaynak, "SLA hedefleri", f"İlk yanıt ≤ {k.ilk_yanit_dk} dk · çözüm ≤ {k.cozum_dk} dk", k))
        out.append((k.kaynak, f"Hedef sürede tamamlanan talep ({yontem})", f"En az {yuzde_yaz(k.hedef_oran)}", k))
        for c in k.ceza_kademeleri:
            out.append((k.kaynak, f"Hedefin altındaki ay ({yuzde_yaz(c.esik_oran)} altı)", f"Aylık bedelden {yuzde_yaz(c.indirim_orani)} indirim", k))
    for a in v.sure_alanlari:
        out.append((a.kaynak, ALAN_ADLARI[a.alan], deger_yaz(a.alan, a.deger), a))
    for y in v.yukumlulukler:
        out.append((y.kaynak, f"Yükümlülük — {y.kim}", y.ne, y))
    return out


def kural_karti(kaynak, ne, deger, kayit, gecersiz: bool) -> str:
    ep = "Ek Protokol" in kaynak
    rozet = h.pill(h.madde_kisa(kaynak), "amber" if ep else "mavi")
    sinif = "m-kural belirsiz" if getattr(kayit, "belirsiz", False) else "m-kural"
    deger_html = f"<s style='color:#9AA1AE'>{h.e(deger)}</s>" if gecersiz else h.e(deger)
    return (f'<div class="{sinif}">{rozet}<div class="ne">{h.e(ne)}</div><div class="deg">{deger_html}</div>'
            f'<div class="guv">Kaynak: {h.e(kaynak)} · güven {kayit.guven:.2f}{" · geçersiz (ek protokolle değişti)" if gecersiz else ""}'
            f'{" · BELİRSİZ — insan onayı bekliyor" if getattr(kayit, "belirsiz", False) else ""}</div></div>')


def liste(durumlar, sonuclar) -> None:
    h.yaz('<div class="m-kirinti">Hizmet sözleşmeleri</div><div class="m-h1">Sözleşmeler</div>')
    cols = st.columns(3)
    for i, (kod, f) in enumerate(FATURALAR.items()):
        s, v = sonuclar[kod], durumlar[kod].vaka
        cakisma = sum(1 for b in s.bulgular if b.tur == "cakisma")
        bitis = tarih_yaz(s.sure.bitis) if s.sure else "—"
        cols[i % 3].markdown(h.tek(f"""<a class="m-link" href="{h.link(s='sozlesmeler', f=kod)}" target="_self"><div class="m-tkart">
          <div style="display:flex;gap:12px;align-items:center">{h.logo_kutu(f.kisa, f.renk, 40)}<div><div style="font-weight:700">{h.e(f.sozlesme_adi)}</div>
          <div style="color:#6B7280;font-size:13px">{h.e(f.tedarikci)}</div></div></div>
          <div style="display:flex;gap:6px;margin-top:12px;flex-wrap:wrap">{h.pill("Yürürlükte", "yesil")}{h.pill(f"Bitiş {bitis}", "gri")}
          {h.pill(f"{len(kurallar(v))} kural", "mavi")}{h.pill(f"{cakisma} çakışma", "amber") if cakisma else ""}</div></div></a>"""),
                             unsafe_allow_html=True)


def goster(kod, durumlar, sonuclar) -> None:
    if kod not in FATURALAR:
        liste(durumlar, sonuclar)
        return
    f, d, s = FATURALAR[kod], durumlar[kod], sonuclar[kod]
    v = d.vaka
    proje = PROJELER[f.proje]
    kurallar_ = kurallar(v)
    cakismalar = [b for b in s.bulgular if b.tur == "cakisma"]
    gecersiz = {(t["kaynak"], ALAN_ADLARI[c.detay["alan"]]) for c in cakismalar for t in c.detay["taraflar"]
                if t["kaynak"] != c.detay.get("gecerli_kaynak")}

    h.yaz(f'<div class="m-kirinti"><a href="{h.link(s="sozlesmeler")}" target="_self">Sözleşmeler</a> / {h.e(f.tedarikci)}</div>'
          f'<div class="m-h1">{h.e(f.sozlesme_adi[0].upper() + f.sozlesme_adi[1:])} {h.durum_etiketi("YÜRÜRLÜKTE", "yesil")}</div>'
          f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">{h.proje_cipi(f.proje)}'
          f'<span style="color:#6B7280">Sorumlular</span>{h.ekip(proje.ekip)}<span style="color:#6B7280">· Tedarikçi tarafı</span>'
          f'{h.avatar(f.tedarikci_kisi)}</div>')

    sure = s.sure
    belge_say = sum(1 for b in f.belgeler if b.etiket == "Kurallar")
    bilgiler = [
        ("Süre", f"{tarih_yaz(sure.baslangic) if sure and sure.baslangic else '—'} – {tarih_yaz(sure.bitis) if sure else '—'}"),
        ("Yenileme", f"{sure.otomatik_yenileme_ay} ay, otomatik" if sure and sure.otomatik_yenileme_ay else "—"),
        ("Belgeler", f"Sözleşme + {belge_say - 1} ek protokol" if belge_say > 1 else "Sözleşme"),
        ("Kurallar", f"{len(kurallar_)} kural · {len(cakismalar)} çakışma"),
    ]
    for c, (et, deg) in zip(st.columns(4), bilgiler):
        c.markdown(h.tek(f'<div class="m-metrik"><div class="et">{et}</div><div style="font-weight:700;font-size:17px;margin-top:4px">{h.e(deg)}</div></div>'),
                   unsafe_allow_html=True)
    st.write("")

    for c in cakismalar:
        taraflar = "".join(
            f'<div class="taraf {"gecerli" if t["kaynak"] == c.detay.get("gecerli_kaynak") else ""}" style="flex:1">'
            f'<div style="font-size:13px;font-weight:700;color:#7A3E00">{h.e(t["kaynak"])}'
            f'{" · geçerli" if t["kaynak"] == c.detay.get("gecerli_kaynak") else ""}</div>'
            f'<div style="font-weight:700;font-size:17px">{"" if t["kaynak"] == c.detay.get("gecerli_kaynak") else "<s>"}'
            f'{h.e(t["deger"])} önce bildirim{"" if t["kaynak"] == c.detay.get("gecerli_kaynak") else "</s>"}</div></div>'
            for t in c.detay["taraflar"])
        son = f" Son gün: {tarih_yaz(s.kritik.son_bildirim)} · <a href='{h.link(s='kritik')}' target='_self'><b>Kritik tarihler</b></a>" if s.kritik else ""
        h.yaz(f'<div class="m-cakisma"><div style="font-weight:700;font-size:17px;color:#7A3E00;margin-bottom:12px">⚠ {h.e(c.baslik)}</div>'
              f'<div style="display:flex;gap:12px">{taraflar}</div>'
              f'<div style="color:#7A3E00;font-size:14px;margin-top:12px">{h.e(c.aciklama)}{son}</div></div>')

    ust_sol, ust_sag = st.columns([3, 1], vertical_alignment="bottom")
    ust_sol.markdown("#### Çıkarılan kurallar")
    ust_sag.markdown('<div style="text-align:right;color:#6B7280;font-size:14px">Her kural kaynak maddeye bağlı</div>', unsafe_allow_html=True)
    tamami = st.session_state.get(f"tum_{kod}", False)
    gosterilen = kurallar_ if tamami else kurallar_[:6]
    for i in range(0, len(gosterilen), 3):
        cols = st.columns(3)
        for c, (kaynak, ne, deger, kayit) in zip(cols, gosterilen[i:i + 3]):
            c.markdown(h.tek(kural_karti(kaynak, ne, deger, kayit, (kaynak, ne) in gecersiz)), unsafe_allow_html=True)
        st.write("")
    if len(kurallar_) > 6:
        _, orta, _ = st.columns([2, 1.2, 2])
        if orta.button("Daralt" if tamami else f"{len(kurallar_)} kuralın tamamını göster", key=f"tum_btn_{kod}", width="stretch"):
            st.session_state[f"tum_{kod}"] = not tamami
            st.rerun()
