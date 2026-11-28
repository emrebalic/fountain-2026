"""Genel arama: tedarikçi, fatura, sözleşme kuralı, bulgu, belge ve kişi. Her sonuç kendi sayfasına götürür."""

from __future__ import annotations

import streamlit as st

from mutabik.portfolio import FATURALAR, KISILER, belgeler as belge_listesi

from . import belgeler, h, kayitlar, nav, ortak


def norm(s: str) -> str:
    """Türkçe büyük/küçük harf duyarsız karşılaştırma."""
    return s.replace("İ", "i").replace("I", "ı").lower()


def eslesir(sorgu: str, *alanlar: str) -> bool:
    metin = norm(" ".join(a for a in alanlar if a))
    return all(p in metin for p in norm(sorgu).split())


def goster(sorgu: str, durumlar, sonuclar) -> None:
    sorgu = (sorgu or "").strip()
    h.sayfa_basi("Arama", f"“{h.e(sorgu)}” için sonuçlar" if sorgu else "Arama",
                 "Tedarikçi, fatura no, sözleşme no, madde, belge veya kişi adıyla arayın (üstteki kutuya yazıp Enter).")
    if not sorgu:
        return

    toplam = 0

    # Tedarikçi / fatura / sözleşme
    satirlar = []
    for kod, f in FATURALAR.items():
        if eslesir(sorgu, f.tedarikci, f.tedarikci_unvan, f.hizmet, f.fatura_no, f.sozlesme_no, f.sozlesme_adi):
            d, s = durumlar[kod], sonuclar[kod]
            satirlar.append((kod, [nav.linkci("tedarikciler", f.tedarikci, t=kod), nav.linkci("faturalar", f.fatura_no, f=kod),
                                   nav.linkci("sozlesmeler", f.sozlesme_no, f=kod), h.e(f.hizmet),
                                   h.etiket(*ortak.sozlesme_durumu(d, s))]))
    if satirlar:
        toplam += len(satirlar)
        h.bolum("Tedarikçiler, faturalar ve sözleşmeler", f"{len(satirlar)} sonuç")
        h.satir_tablosu("ara_ted", [("Tedarikçi", 1.4, "sol"), ("Fatura", 1.2, "sol"), ("Sözleşme", 1.2, "sol"),
                                    ("Hizmet", 1.2, "sol"), ("Durum", 1.5, "sol")], satirlar)

    # Sözleşme kuralları
    satirlar = []
    for kod, d in durumlar.items():
        for i, x in enumerate(kayitlar.kurallar(d.vaka)):
            if eslesir(sorgu, x.grup, x.ne, x.deger, x.kaynak, FATURALAR[kod].tedarikci):
                satirlar.append((f"{kod}_{i}", [nav.linkci("sozlesmeler", FATURALAR[kod].tedarikci, f=kod),
                                                h.rozet(h.madde_kisa(x.kaynak), "ana"), h.e(x.ne), f"<b>{h.e(x.deger)}</b>",
                                                f'<span class="m-soluk m-kucuk">{h.e(x.kaynak)}</span>']))
    if satirlar:
        toplam += len(satirlar)
        h.bolum("Sözleşme maddeleri", f"{len(satirlar)} sonuç")
        h.satir_tablosu("ara_kural", [("Sözleşme", 1.3, "sol"), ("Madde", .8, "sol"), ("Kural", 2, "sol"),
                                      ("Değer", 1.6, "sol"), ("Kaynak", 1.8, "sol")], satirlar[:40])

    # Bulgular
    satirlar = []
    for kod, s in sonuclar.items():
        for b in ortak.para_bulgulari(s) + [x for x in s.bulgular if x.tur in ("cakisma", "kritik_tarih")]:
            baslik = ortak.bulgu_basligi(b, ortak.bulgu_birimi(s, b))
            if eslesir(sorgu, baslik, b.aciklama, FATURALAR[kod].tedarikci, " ".join(b.kaynaklar)):
                satirlar.append((f"{kod}_{b.id}", [nav.linkci("faturalar", FATURALAR[kod].tedarikci, f=kod),
                                                   f"<b>{h.e(baslik)}</b>", h.e(b.aciklama),
                                                   h.tutar(b.tutar_net, "risk") if b.tutar_net else ""]))
    if satirlar:
        toplam += len(satirlar)
        h.bolum("Bulgular", f"{len(satirlar)} sonuç")
        h.satir_tablosu("ara_bulgu", [("Fatura", 1.3, "sol"), ("Bulgu", 1.6, "sol"), ("Açıklama", 3.6, "sol"),
                                      ("Tutar", 1, "sag")], satirlar)

    # Belgeler
    satirlar = []
    for kod in FATURALAR:
        for i, b in enumerate(belge_listesi(kod)):
            if eslesir(sorgu, b.ad, b.yol.name, b.tur_adi, FATURALAR[kod].tedarikci):
                def ac(b=b, kod=kod, i=i):
                    if st.button("Aç", key=f"ara_ac_{kod}_{i}", width="stretch"):
                        belgeler.goruntule(b, durumlar[kod].vaka)
                satirlar.append((f"{kod}_{i}", [nav.linkci("tedarikciler", FATURALAR[kod].tedarikci, t=kod),
                                                h.ikili(f"<b>{h.e(b.ad)}</b>", h.e(b.yol.name)), h.e(b.tur_adi), ac]))
    if satirlar:
        toplam += len(satirlar)
        h.bolum("Belgeler", f"{len(satirlar)} sonuç")
        h.satir_tablosu("ara_belge", [("Tedarikçi", 1.3, "sol"), ("Belge", 2.6, "sol"), ("Tür", 1.4, "sol"),
                                      ("", .6, "sol")], satirlar)

    # Kişiler
    satirlar = []
    for kk, k in KISILER.items():
        if eslesir(sorgu, k.ad, k.unvan, k.rol):
            ilgili = [kod for kod, f in FATURALAR.items() if kk in (f.sorumlu, f.tedarikci_kisi)]
            hucre = nav.linkci("tedarikciler", FATURALAR[ilgili[0]].tedarikci, t=ilgili[0]) if ilgili else "—"
            satirlar.append((kk, [f"<b>{h.e(k.ad)}</b>", h.e(k.unvan), h.e(k.rol), hucre]))
    if satirlar:
        toplam += len(satirlar)
        h.bolum("Kişiler", f"{len(satirlar)} sonuç")
        h.satir_tablosu("ara_kisi", [("Kişi", 1.4, "sol"), ("Unvan", 2, "sol"), ("Rol", 1, "sol"), ("İlgili", 1.4, "sol")],
                        satirlar)

    if not toplam:
        h.yaz(f'<div class="m-uyari bilgi">“{h.e(sorgu)}” ile eşleşen sonuç yok. Tedarikçi adı (ör. Kalkan), fatura no '
              '(ör. NB-2026-1187), madde (ör. fesih) veya belge türü (ör. fiyat cetveli) deneyin.</div>')
