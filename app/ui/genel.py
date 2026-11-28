"""Genel bakış: üstte sözleşme istatistikleri, ortada sözleşme tablosu, sağda tespitler
(riskler, yaklaşan tarihler, yükümlülükler)."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from mutabik import config
from mutabik.engine.money import tarih_yaz, tl_yaz
from mutabik.portfolio import FATURALAR, ORGANIZASYON, PROJELER, donem_adi

from . import h, nav, ortak


def _tespitler(durumlar, sonuclar) -> None:
    riskler = []
    for kod, s in sonuclar.items():
        for b in ortak.para_bulgulari(s):
            ton = "yakin" if b.tur == "eksik_kanit" else "risk"
            riskler.append((b.tutar_net or Decimal(0), ton, ortak.tedarikci_kisa(kod),
                            ortak.bulgu_basligi(b, ortak.bulgu_birimi(s, b))))
        for b in s.bulgular:
            if b.tur == "cakisma":
                riskler.append((Decimal(0), "yakin", ortak.tedarikci_kisa(kod),
                                f"Madde çakışması: {' ↔ '.join(t['deger'] for t in b.detay['taraflar'])}"))
    riskler.sort(key=lambda r: r[0], reverse=True)

    tarihler = sorted(((kod, s.kritik) for kod, s in sonuclar.items() if s.kritik and s.kritik.kalan_gun >= 0),
                      key=lambda x: x[1].kalan_gun)
    yukumlulukler = [(kod, y) for kod, d in durumlar.items() for y in d.vaka.yukumlulukler]

    def oge(ton, sol, sag=""):
        return (f'<div class="oge"><i style="background:{h.TONLAR[ton][2]}"></i><div class="sol">{sol}</div>'
                f'<div class="sag">{sag}</div></div>')

    govde = ['<div class="grup" style="padding-top:10px">Riskler</div>']
    govde += [oge(ton, h.ikili(f"<b>{h.e(ted)}</b>", h.e(baslik)), h.tutar(t, "risk") if t else "")
              for t, ton, ted, baslik in riskler] or [oge("ok", "Açık risk yok")]
    govde.append('<div class="grup">Yaklaşan tarihler</div>')
    for kod, k in tarihler[:5]:
        ton = h.kalan_gun_tonu(k.kalan_gun, bool(k.otomatik_yenileme_ay))
        govde.append(oge(ton, h.ikili(f"<b>{h.e(ortak.tedarikci_kisa(kod))}</b>",
                                      f'Fesih bildirimi son günü <span class="m-sayi">{tarih_yaz(k.son_bildirim)}</span>'),
                         f'<span class="m-sayi" style="color:{h.TONLAR[ton][0]};font-weight:600">{k.kalan_gun} gün</span>'))
    govde.append('<div class="grup">Yükümlülükler</div>')
    govde += [oge("ana", h.ikili(f"<b>{h.e(ortak.tedarikci_kisa(kod))}</b>", h.e(y.ne)),
                  f'<span class="m-soluk m-kucuk">{h.e(h.madde_kisa(y.kaynak))}</span>')
              for kod, y in yukumlulukler[:6]] or [oge("gri", "Süreli yükümlülük bulunmadı")]
    # Başlık, soldaki "Sözleşmeler" bölüm başlığıyla aynı hizada dursun diye panelin dışında.
    h.bolum("Tespitler", h.rozet("Yapay zekâ + kod", "yz"))
    h.yaz(f'<div class="m-panel">{"".join(govde)}<div style="padding:8px 14px;font-size:12px;color:#6B7280;'
          f'border-top:1px solid #EEF0F3">Belgeleri yapay zekâ okudu; tutarlar, oranlar ve tarihler kodla hesaplandı.</div></div>')
    st.write("")
    nav.link("faturalar", "Fatura bulgularına git", icon=":material/arrow_forward:")
    nav.link("kritik", "Kritik tarihlere git", icon=":material/arrow_forward:")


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

    sol, sag = st.columns([2.7, 1], gap="medium")
    with sol:
        h.bolum("Sözleşmeler", "Tedarikçi adına tıklayınca sözleşme ayrıntısı açılır")
        satirlar = []
        for kod, f in FATURALAR.items():
            d, s = durumlar[kod], sonuclar[kod]
            metin, ton = ortak.sozlesme_durumu(d, s)
            satirlar.append((kod, [
                nav.linkci("sozlesmeler", f.tedarikci, f=kod),
                h.ikili(h.e(f.hizmet), h.e(PROJELER[f.proje].ad)),
                ortak.kalan_hucre(s),
                ortak.sla_hucre(d, s),
                h.tutar(s.faturalanan_net),
                h.fark(s.fark_net),
                h.etiket(metin, ton),
            ]))
        h.satir_tablosu("genel", [("Tedarikçi", 1.7, "sol"), ("Hizmet", 1.4, "sol"), ("Son bildirim", 1.1, "sol"),
                                  ("SLA", .9, "sol"), (f"{donem.split()[0]} faturası", 1.2, "sag"),
                                  ("Fark", 1.1, "sag"), ("Durum", 1.7, "sol")], satirlar)
        st.caption("Son bildirim: sözleşmenin otomatik uzamaması için fesih bildiriminin yapılması gereken son gün. "
                   "30 gün ve altı kırmızı, 90 gün ve altı turuncu. " + ortak.SLA_ACIKLAMA)
    with sag:
        _tespitler(durumlar, sonuclar)
