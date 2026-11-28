"""Faturalar: durum gruplarına ayrılmış sık satırlı tablo."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from mutabik.engine.money import tl_yaz
from mutabik.portfolio import FATURALAR, KISILER, KOLONLAR, KONTROL_YETKILILERI, donem_adi, kolon

from . import h, nav, ortak

YENI_KONTROL_ACIKLAMA = (
    "**Yeni kontrol** bir faturanın belgelerini yeniden okutur ve hesabı baştan yapar.\n\n"
    "1. Faturayı seçin; isterseniz yeni belge ekleyin (ör. tedarikçinin sonradan gönderdiği kabul formu, "
    "ek protokol veya saha fişi).\n"
    "2. Yapay zekâ belgeleri okur; her alanı kaynağı ve güven puanıyla çıkarır.\n"
    "3. Kod; miktar, fiyat, SLA ve KDV farklarını ayrı ayrı hesaplar.\n"
    "4. Sonuç faturanın sayfasına yansır. Bu faturadaki sorular ve onaylar sıfırlanır.\n\n"
    "Kontrolü Muhasebe veya Satın Alma başlatır."
)


def yeni_kontrol_dugmesi(kisi: str, fatura: str | None = None) -> None:
    """'Yeni kontrol' bağlantısı ve yanında ne işe yaradığını anlatan '?' düğmesi."""
    if kisi not in KONTROL_YETKILILERI:
        return
    c1, c2 = st.columns([2.4, 1], vertical_alignment="center", gap="small")
    with c1, st.container(key="yenikontrol"):
        nav.link("yeni", "Yeni kontrol", icon=":material/add:", f=fatura)
    with c2:
        with st.popover("?", help="Yeni kontrol ne yapar?", width="stretch"):
            st.markdown(YENI_KONTROL_ACIKLAMA)


def goster(durumlar, sonuclar, kisi) -> None:
    donem = " · ".join(dict.fromkeys(donem_adi(d.vaka) for d in durumlar.values()))
    h.sayfa_basi(f"Hizmet faturaları · {h.e(donem)}", "Faturalar",
                 "Her fatura ödemeden önce sözleşme, hizmet kabulü ve SLA kayıtlarına karşı kontrol edildi.",
                 sag=lambda: yeni_kontrol_dugmesi(kisi), oran=(5, 1.2))

    toplam_fark = sum((s.fark_net for s in sonuclar.values()), Decimal(0))
    uyumlu = sum(1 for s in sonuclar.values() if s.fark_net == 0)
    soruldu = sum(1 for d in durumlar.values() for m in d.mesajlar if m.durum == "gonderildi")
    h.serit([
        ("Kontrol edilen fatura", str(len(FATURALAR)), None, None),
        ("Sözleşmeyle uyumlu", str(uyumlu), None, "ok" if uyumlu else None),
        ("Yakalanan fark (net)", tl_yaz(toplam_fark), "ödeme öncesi", "risk" if toplam_fark else None),
        ("İş sahibi cevabı bekleyen", str(soruldu), "soru", "bekle" if soruldu else None),
    ])

    satirlar, gruplar = [], {}
    for ad in KOLONLAR:
        kodlar = [k for k in FATURALAR if kolon(durumlar[k], sonuclar[k]) == ad]
        if not kodlar:
            continue
        gruplar[len(satirlar)] = (f'{h.etiket(ad, ortak.KOLON_TONU[ad])} '
                                  f'<span class="m-soluk m-kucuk" style="margin-left:6px">{len(kodlar)} fatura</span>')
        for kod in kodlar:
            f, d, s = FATURALAR[kod], durumlar[kod], sonuclar[kod]
            notlar = []
            if any(m.durum == "taslak" for m in d.mesajlar):
                notlar.append("Soru taslağı hazır")
            if any(m.durum == "gonderildi" for m in d.mesajlar):
                notlar.append(f"{KISILER[f.sorumlu].ad} cevabı bekleniyor")
            if d.muhasebe_onayi:
                notlar.append(f"{d.muhasebe_onayi.not_ or 'Muhasebe'} · {d.muhasebe_onayi.zaman.split()[0]}")
            bulgu = ", ".join(dict.fromkeys(ortak.bulgu_basligi(b, ortak.bulgu_birimi(s, b)) for b in ortak.para_bulgulari(s)))
            satirlar.append((kod, [
                nav.linkci("faturalar", f.tedarikci, f=kod),
                h.ikili(f'<span class="m-sayi">{h.e(f.fatura_no)}</span>', h.e(f.hizmet)),
                h.tutar(s.faturalanan_net),
                h.tutar(s.dogru_net),
                h.fark(s.fark_net),
                h.ikili(h.e(bulgu) or '<span class="m-soluk">Fark yok</span>', h.e(" · ".join(notlar))),
                h.e(KISILER[f.sorumlu].ad),
            ]))
    h.satir_tablosu("faturalar", [("Tedarikçi", 1.5, "sol"), ("Fatura", 1.2, "sol"), ("Faturalanan", 1.1, "sag"),
                                  ("Olması gereken", 1.1, "sag"), ("Fark", 1, "sag"), ("Bulgular", 2.6, "sol"),
                                  ("İş sahibi", 1.1, "sol")], satirlar, gruplar)
    st.caption("Tutarlar KDV hariç (net). Olması gereken tutar, onaylı hizmet kabulü ve sözleşme fiyatlarından kodla "
               "hesaplanır; SLA hedefi tutmadıysa sözleşmedeki indirim düşülür.")
