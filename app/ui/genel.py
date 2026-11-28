"""Genel bakış: üstte sözleşme istatistikleri, altında yan yana üç tespit kartı (riskler, yaklaşan tarihler,
yükümlülükler), en altta tam genişlikte sözleşme tablosu."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from mutabik import config
from mutabik.engine.money import tarih_yaz, tl_yaz
from mutabik.portfolio import FATURALAR, ORGANIZASYON, PROJELER, donem_adi

from . import h, nav, ortak

KART_SINIRI = 5  # her kartta en fazla bu kadar satır; fazlası "+N daha" olarak gösterilir


def _oge(ton, sol, sag="") -> str:
    return (f'<div class="oge"><i style="background:{h.TONLAR[ton][2]}"></i><div class="sol">{sol}</div>'
            f'<div class="sag">{sag}</div></div>')


def _kart(baslik: str, alt: str, ogeler: list[str], bos: str) -> str:
    fazla = len(ogeler) - KART_SINIRI
    govde = "".join(ogeler[:KART_SINIRI]) or _oge("ok", bos)
    if fazla > 0:
        govde += f'<div class="oge m-soluk m-kucuk" style="padding-left:31px">+{fazla} daha</div>'
    return (f'<div class="m-panel" style="display:flex;flex-direction:column"><div class="bas"><b>{h.e(baslik)}</b>'
            f'<span class="m-soluk m-kucuk">{alt}</span></div><div style="flex:1">{govde}</div></div>')


def _tespitler(durumlar, sonuclar) -> None:
    riskler = []
    for kod, s in sonuclar.items():
        for b in ortak.para_bulgulari(s):
            ton = ortak.bulgu_tonu(b)
            riskler.append((b.tutar_net or Decimal(0), ton, ortak.tedarikci_kisa(kod),
                            ortak.bulgu_basligi(b, ortak.bulgu_birimi(s, b))))
        for b in s.bulgular:
            if b.tur == "cakisma":
                riskler.append((Decimal(0), "yakin", ortak.tedarikci_kisa(kod),
                                f"Madde çakışması: {' ↔ '.join(t['deger'] for t in b.detay['taraflar'])}"))
    riskler.sort(key=lambda r: r[0], reverse=True)
    risk_ogeleri = [_oge(ton, f'<b>{h.e(ted)}</b><span class="m-ikincil m-tek" title="{h.e(baslik)}">{h.e(baslik)}</span>',
                         h.tutar(t, "risk") if t else "")
                    for t, ton, ted, baslik in riskler]

    tarihler = sorted(((kod, s.kritik) for kod, s in sonuclar.items() if s.kritik and s.kritik.kalan_gun >= 0),
                      key=lambda x: x[1].kalan_gun)
    tarih_ogeleri = []
    for kod, k in tarihler:
        ton = h.kalan_gun_tonu(k.kalan_gun, bool(k.otomatik_yenileme_ay))
        tarih_ogeleri.append(_oge(ton, h.ikili(f"<b>{h.e(ortak.tedarikci_kisa(kod))}</b>",
                                               f'Fesih bildirimi son günü <span class="m-sayi">{tarih_yaz(k.son_bildirim)}</span>'),
                                  f'<span class="m-sayi" style="color:{h.TONLAR[ton][0]};font-weight:600">{k.kalan_gun} gün</span>'))

    # Açıklama tek satır (kartlar eşit boyda kalsın); tam metin fareyle üzerine gelince görünür.
    yukumluluk_ogeleri = [_oge("ana", f"<b>{h.e(ortak.tedarikci_kisa(kod))}</b>"
                                      f'<span class="m-ikincil m-tek" title="{h.e(y.ne)}">{h.e(y.ne)}</span>',
                               f'<span class="m-soluk m-kucuk">{h.e(h.madde_kisa(y.kaynak))}</span>')
                          for kod, d in durumlar.items() for y in d.vaka.yukumlulukler]

    h.bolum("Tespitler", h.rozet("Yapay zekâ okudu, kod hesapladı", "yz"))
    # Tek blok: üç kart her zaman aynı yükseklikte.
    h.yaz('<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;align-items:stretch">'
          + _kart("Riskler", f"{len(riskler)} bulgu", risk_ogeleri, "Açık risk yok")
          + _kart("Yaklaşan tarihler", "fesih bildirimi", tarih_ogeleri, "Yaklaşan tarih yok")
          + _kart("Yükümlülükler", "sözleşmelerden", yukumluluk_ogeleri, "Süreli yükümlülük yok")
          + "</div>")
    c1, c2, c3 = st.columns(3, gap="small")
    with c1:
        nav.link("faturalar", "Fatura bulgularına git", icon=":material/arrow_forward:")
    with c2:
        nav.link("kritik", "Kritik tarihlere git", icon=":material/arrow_forward:")
    with c3:
        nav.link("sozlesmeler", "Sözleşme kurallarına git", icon=":material/arrow_forward:")


def goster(durumlar, sonuclar, kisi) -> None:
    donem = donem_adi(next(iter(durumlar.values())).vaka)
    h.sayfa_basi(f"{h.e(ORGANIZASYON[0])} · {h.e(ORGANIZASYON[1])}", "Genel bakış",
                 f"{len(FATURALAR)} hizmet sözleşmesi, {donem} faturaları · bugün {tarih_yaz(config.demo_today())}")

    toplam = sum((s.faturalanan_net for s in sonuclar.values()), Decimal(0))
    fark = sum((s.fark_net for s in sonuclar.values()), Decimal(0))
    farkli = sum(1 for s in sonuclar.values() if s.fark_net > 0)
    yakin = min(((kod, s.kritik) for kod, s in sonuclar.items() if s.kritik and s.kritik.kalan_gun >= 0),
                key=lambda x: x[1].kalan_gun, default=None)
    hucre_yakin = ("—", None, None)
    if yakin:
        kod, k = yakin
        hucre_yakin = (f"{k.kalan_gun} gün", f"{ortak.tedarikci_kisa(kod)} fesih bildirimi · {k.son_bildirim:%d.%m.%Y}",
                       h.kalan_gun_tonu(k.kalan_gun))
    h.serit([
        ("Aktif sözleşme", str(len(FATURALAR)), f"{len(PROJELER)} projede", None),
        (f"{donem} hizmet bedeli", tl_yaz(toplam), "faturalanan, KDV hariç", None),
        ("Yakalanan fark", tl_yaz(fark), f"{farkli} faturada, net", "risk" if fark else None),
        ("En yakın son tarih", hucre_yakin[0], hucre_yakin[1], hucre_yakin[2]),
    ])

    _tespitler(durumlar, sonuclar)

    h.bolum("Sözleşmeler", "Tedarikçi adına tıklayınca sözleşme ayrıntısı açılır")
    satirlar = []
    for kod, f in FATURALAR.items():
        d, s = durumlar[kod], sonuclar[kod]
        metin, ton = ortak.sozlesme_durumu(d, s)
        satirlar.append((kod, [
            nav.linkci("sozlesmeler", f.tedarikci, f=kod),
            h.ikili(h.e(f.hizmet), h.e(PROJELER[f.proje].ad)),
            h.ikili(h.e(f.sozlesme_no), f"bitiş {s.sure.bitis:%d.%m.%Y}" if s.sure else ""),
            ortak.kalan_hucre(s),
            ortak.sla_hucre(d, s),
            h.tutar(s.faturalanan_net),
            h.fark(s.fark_net),
            h.etiket(metin, ton),
        ]))
    h.satir_tablosu("genel", [("Tedarikçi", 1.6, "sol"), ("Hizmet", 1.3, "sol"), ("Sözleşme", 1.4, "sol"),
                              ("Son bildirim", 1.1, "sol"), ("SLA", .9, "sol"), (f"{donem.split()[0]} faturası", 1.2, "sag"),
                              ("Fark", 1.1, "sag"), ("Durum", 1.6, "sol")], satirlar)
    st.caption("Son bildirim: sözleşmenin otomatik uzamaması için fesih bildiriminin yapılması gereken son gün. "
               "30 gün ve altı kırmızı, 90 gün ve altı turuncu. " + ortak.SLA_ACIKLAMA)
