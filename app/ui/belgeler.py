"""Belge listesi ve orijinal belgeyi açan görüntüleyici (PDF sayfaları veya taranmış görsel)."""

from __future__ import annotations

import streamlit as st

from mutabik.portfolio import Belge, belgeler

from . import h, kayitlar


@st.dialog("Belge", width="large")
def goruntule(b: Belge, vaka) -> None:
    h.yaz(f'<div class="m-h1" style="font-size:18px">{h.e(b.ad)}</div>'
          f'<div class="m-alt">{h.e(b.tur_adi)} · {h.e(b.ozet)} · {h.e(b.yol.name)}'
          f'{" · kullanıcı yükledi" if b.yuklenen else ""}</div>')
    sol, sag = st.columns([1.6, 1], gap="medium")
    with sol:
        if b.bicim == "PDF":
            try:
                st.pdf(str(b.yol), height=720)
            except Exception as hata:  # görüntüleyici yüklenemezse metni göster, indirme her zaman açık
                st.caption(f"PDF görüntüleyici açılamadı ({hata}); belgenin metni gösteriliyor.")
                from mutabik.extract.reader import pdf_metni

                st.text(pdf_metni(b.yol))
        else:
            st.image(str(b.yol), width="stretch")
        st.download_button("Orijinal dosyayı indir", b.yol.read_bytes(), file_name=b.yol.name,
                           mime="application/pdf" if b.bicim == "PDF" else "image/png", key=f"indir_{b.kod}_{b.dosya}")
    with sag:
        satirlar = kayitlar.belgeden(vaka, b.dosya) if vaka else []
        h.bolum("Bu belgeden çıkarılanlar", f"{len(satirlar)} kayıt")
        if not satirlar:
            st.caption("Bu belgeden hesaba giren bir kayıt çıkarılmadı.")
            return
        st.caption("Yapay zekâ okudu; her kayıt kaynak satırı ve güven puanıyla tutulur. 0,80 altı belirsizdir ve "
                   "insan onayına gider.")
        gosterilen = satirlar[:40]
        h.yaz(h.tablo([("Alan", "sol"), ("Değer", "sol"), ("Kaynak", "sol"), ("Güven", "sag")],
                      [[h.e(s.ne), h.e(s.deger), f'<span class="m-soluk m-kucuk">{h.e(h.madde_kisa(s.kaynak))}</span>',
                        f"{s.kayit.guven:.2f}"] for s in gosterilen],
                      ["belirsiz" if s.belirsiz else "" for s in gosterilen]))
        if len(satirlar) > len(gosterilen):
            st.caption(f"İlk {len(gosterilen)} kayıt gösteriliyor ({len(satirlar)} kayıt var).")


def liste(kod: str, vaka, anahtar: str, filtre=None, baslik: str = "Belgeler") -> None:
    """Belgeler tablosu; satırdaki 'Aç' orijinal belgeyi görüntüleyicide açar."""
    bl = [b for b in belgeler(kod) if filtre is None or filtre(b)]
    h.bolum(baslik, f"{len(bl)} belge · açmak için satırdaki düğmeye basın")
    satirlar = []
    for i, b in enumerate(bl):
        def ac(b=b, i=i):
            if st.button("Aç", key=f"ac_{anahtar}_{i}", width="stretch"):
                goruntule(b, vaka)
        satirlar.append((str(i), [
            h.ikili(f"<b>{h.e(b.ad)}</b>", h.e(b.yol.name)),
            h.e(b.tur_adi) + (" " + h.rozet("Yüklendi", "ana") if b.yuklenen else ""),
            f'<span class="m-soluk">{h.e(b.ozet)}</span>',
            ac,
        ]))
    h.satir_tablosu(f"belge_{anahtar}", [("Belge", 3, "sol"), ("Tür", 1.6, "sol"), ("Dosya", 1.8, "sol"), ("", .8, "sol")],
                    satirlar)
