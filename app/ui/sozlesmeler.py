"""Sözleşmeler: liste ve ayrıntı (süre, yenileme, çakışma, kaynağa bağlı kurallar tablosu, sözleşme belgeleri)."""

from __future__ import annotations

import streamlit as st

from mutabik.engine.conflicts import ALAN_ADLARI
from mutabik.engine.money import tarih_yaz
from mutabik.portfolio import FATURALAR, KISILER, PROJELER, belgeler as belge_listesi

from . import belgeler, h, kayitlar, nav, ortak


def liste(durumlar, sonuclar) -> None:
    h.sayfa_basi("Hizmet sözleşmeleri", "Sözleşmeler",
                 "Sözleşme, ek protokol ve fiyat cetvellerinden çıkarılan kurallar; her kural kaynak maddesine bağlı.")
    satirlar = []
    for kod, f in FATURALAR.items():
        d, s = durumlar[kod], sonuclar[kod]
        v = d.vaka
        cakisma = sum(1 for b in s.bulgular if b.tur == "cakisma")
        ekler = [b for b in belge_listesi(kod) if b.tur in ("ek_protokol", "fiyat_cetveli")]
        sure = s.sure
        metin, ton = ortak.sozlesme_durumu(d, s)
        satirlar.append((kod, [
            nav.linkci("sozlesmeler", f.sozlesme_adi[0].upper() + f.sozlesme_adi[1:], f=kod),
            h.ikili(h.e(f.tedarikci), f'<span class="m-sayi">{h.e(f.sozlesme_no)}</span>'),
            h.e(PROJELER[f.proje].ad),
            f'<span class="m-sayi">{tarih_yaz(sure.bitis)}</span>' if sure else "—",
            f"{sure.otomatik_yenileme_ay} ay" if sure and sure.otomatik_yenileme_ay else "—",
            ortak.kalan_hucre(s),
            h.ikili(f"{len(kayitlar.kurallar(v))} kural", ", ".join(h.e(b.ad) for b in ekler) or "ek yok"),
            h.etiket(f"{cakisma} çakışma", "yakin") if cakisma else '<span class="m-soluk">—</span>',
            h.etiket(metin, ton),
        ]))
    h.satir_tablosu("sozlesmeler", [("Sözleşme", 2, "sol"), ("Tedarikçi", 1.5, "sol"), ("Proje", 1.1, "sol"),
                                    ("Bitiş", .9, "sol"), ("Yenileme", .8, "sol"), ("Son bildirim", 1, "sol"),
                                    ("Kurallar", 1.5, "sol"), ("Çakışma", 1, "sol"), ("Durum", 1.5, "sol")], satirlar)


def kural_tablosu(v, gecersiz: set[tuple[str, str]]) -> None:
    satirlar = kayitlar.kurallar(v)
    hucreler, siniflar = [], []
    for x in satirlar:
        gecmedi = (x.kaynak, x.ne) in gecersiz
        deger = f"<s>{h.e(x.deger)}</s>" if gecmedi else f"<b>{h.e(x.deger)}</b>"
        durum = ("Geçersiz, ek protokolle değişti" if gecmedi else x.durum)
        ton = "gri" if gecmedi else "yakin" if x.belirsiz else "ok"
        madde = h.rozet(h.madde_kisa(x.kaynak), "yakin" if ("Ek Protokol" in x.kaynak or "Ek-" in x.kaynak) else "ana")
        hucreler.append([madde, h.e(x.grup), h.e(x.ne), deger,
                         f'<span class="m-soluk m-kucuk">{h.e(x.kaynak)}</span>', f"{x.kayit.guven:.2f}", h.etiket(durum, ton)])
        siniflar.append("gecersiz" if gecmedi else "belirsiz" if x.belirsiz else "")
    h.yaz(h.tablo([("Madde", "sol"), ("Konu", "sol"), ("Kural", "sol"), ("Değer", "sol"), ("Kaynak", "sol"),
                   ("Güven", "sag"), ("Durum", "sol")], hucreler, siniflar, genislikler=[9, 9, 23, 22, 17, 6, 14]))


def goster(kod, durumlar, sonuclar, kisi) -> None:
    if kod not in FATURALAR:
        liste(durumlar, sonuclar)
        return
    f, d, s = FATURALAR[kod], durumlar[kod], sonuclar[kod]
    v = d.vaka
    proje = PROJELER[f.proje]
    cakismalar = [b for b in s.bulgular if b.tur == "cakisma"]
    gecersiz = {(t["kaynak"], ALAN_ADLARI[c.detay["alan"]]) for c in cakismalar for t in c.detay["taraflar"]
                if t["kaynak"] != c.detay.get("gecerli_kaynak")}
    metin, ton = ortak.sozlesme_durumu(d, s)

    def sag():
        nav.link("tedarikciler", f"{f.tedarikci} sayfası", icon=":material/storefront:", t=kod)
        nav.link("faturalar", "Kasım faturası", icon=":material/receipt_long:", f=kod)

    h.sayfa_basi(f"Sözleşmeler / {h.e(f.tedarikci)}",
                 f"{h.e(f.sozlesme_adi[0].upper() + f.sozlesme_adi[1:])} {h.etiket(metin, ton)}",
                 f'<span class="m-sayi">{h.e(f.sozlesme_no)}</span> · {h.e(f.tedarikci_unvan)} · {h.e(proje.ad)} · '
                 f"iş sahibi {h.e(KISILER[f.sorumlu].ad)}", sag=sag, oran=(4, 1.2))

    sure = s.sure
    sozlesme_belgeleri = [b for b in belge_listesi(kod) if b.sozlesme_belgesi]
    h.serit([
        ("Bitiş", tarih_yaz(sure.bitis) if sure else "—",
         f"başlangıç {tarih_yaz(sure.baslangic)}" if sure and sure.baslangic else None, None),
        ("Otomatik yenileme", f"{sure.otomatik_yenileme_ay} ay" if sure and sure.otomatik_yenileme_ay else "Yok",
         f"fesih bildirimi {sure.fesih_ihbar_gun} gün önce" if sure else None, None),
        ("Son bildirim günü", f"{s.kritik.son_bildirim:%d.%m.%Y}" if s.kritik else "—",
         f"{s.kritik.kalan_gun} gün kaldı" if s.kritik and s.kritik.kalan_gun >= 0 else None,
         h.kalan_gun_tonu(s.kritik.kalan_gun) if s.kritik else None),
        ("Belgeler", str(len(sozlesme_belgeleri)), ", ".join(b.ad for b in sozlesme_belgeleri), None),
    ])

    for c in cakismalar:
        taraflar = "".join(
            f'<td style="width:50%;padding:10px 14px;border:1px solid {"#F79009" if t["kaynak"] == c.detay.get("gecerli_kaynak") else "#E5E7EB"};'
            f'background:#fff;border-radius:6px"><div class="m-kucuk m-soluk">{h.e(t["kaynak"])}'
            f'{" · <b style=color:#B54708>geçerli</b>" if t["kaynak"] == c.detay.get("gecerli_kaynak") else ""}</div>'
            f'<div style="font-weight:600;font-size:15px">{"" if t["kaynak"] == c.detay.get("gecerli_kaynak") else "<s>"}'
            f'{h.e(t["deger"])} önce bildirim{"" if t["kaynak"] == c.detay.get("gecerli_kaynak") else "</s>"}</div></td>'
            for t in c.detay["taraflar"])
        son = f" Son gün: {tarih_yaz(s.kritik.son_bildirim)}." if s.kritik else ""
        h.yaz(f'<div class="m-uyari yakin"><b>{h.e(c.baslik)}</b>'
              f'<table style="width:100%;border-collapse:separate;border-spacing:8px 8px;margin:4px -8px"><tr>{taraflar}</tr></table>'
              f'<span class="m-kucuk">{h.e(c.aciklama)}{son}</span></div>')

    h.bolum("Çıkarılan kurallar", "Her kural kaynak maddeye bağlı · güven 0,80 altı sarı ve insan onayına gider")
    kural_tablosu(v, gecersiz)
    if not v.sla_kurallari:
        h.yaz(f'<div class="m-uyari bilgi" style="margin-top:10px">{h.e(ortak.SLA_YOK)}</div>')
    belgeler.liste(kod, v, f"sozlesme_{kod}", filtre=lambda b: b.sozlesme_belgesi, baslik="Sözleşme belgeleri")
