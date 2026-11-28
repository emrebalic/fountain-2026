"""Kritik tarihler: acil fesih bildirimi ve yaklaşan tarihler (kalan gün kodla, DEMO_TODAY'e göre).

Renk: son gün 30 gün içindeyse ve kaçarsa sözleşme kendiliğinden uzayacaksa kırmızı; 90 gün içindeyse turuncu.
"""

from __future__ import annotations

import streamlit as st

from mutabik import config, store
from mutabik.engine.deadlines import yenileme_tutari
from mutabik.engine.money import tarih_yaz, tl_yaz, yuzde_yaz
from mutabik.portfolio import FATURALAR, KISILER, SATINALMA, donem_adi

from . import h, nav, ortak


def bildirim_metni(f, d, s) -> str:
    k = s.kritik
    sla = f" {donem_adi(d.vaka)} döneminde birleşik SLA oranı {yuzde_yaz(s.sla.birlesik_oran)} olarak gerçekleşmiş, sözleşmedeki hedefin altında kalmıştır." \
        if s.sla and s.sla_indirimi else ""
    return (f"Sayın {f.tedarikci} yetkilisi,\n\n{f.sozlesme_no} sayılı {f.sozlesme_adi} kapsamında, sözleşmenin "
            f"{tarih_yaz(k.bitis)} tarihinde sona ermesinin ardından aynı şartlarla otomatik olarak yenilenmesini "
            f"istemediğimizi, {s.sure.fesih_ihbar_gun} günlük bildirim süresine uygun olarak bildiririz.{sla}\n\n"
            "Hizmet seviyesi, faturalama kanıtı ve indirim kademelerine ilişkin güncellenmiş şartlarla yeni bir "
            "sözleşme için görüşmeye açığız.\n\nSaygılarımızla,\nAtlas Lojistik A.Ş. — Satın Alma")


def acil_kart(kod, d, s, kisi) -> None:
    f, k = FATURALAR[kod], s.kritik
    sahip = KISILER[f.sorumlu]
    tutar = yenileme_tutari(s.faturalanan_net, k.otomatik_yenileme_ay)
    cakisma = next((b for b in s.bulgular if b.tur == "cakisma"), None)
    with st.container(key=f"kutu_acil_{kod}"):
        h.yaz(f'<div style="display:flex;gap:16px;align-items:flex-start">'
              f'<div style="min-width:76px;text-align:center;border:1px solid #FECDCA;background:#FEF3F2;border-radius:6px;padding:8px 6px;color:#B42318">'
              f'<div style="font-size:28px;font-weight:600;line-height:1" class="m-sayi">{k.kalan_gun}</div><div class="m-kucuk">gün kaldı</div></div>'
              f'<div style="flex:1">{h.etiket("Acil: fesih bildirimi", "risk")}'
              f'<div style="font-size:18px;font-weight:600;margin-top:6px">{h.e(f.tedarikci)} · {h.e(f.hizmet)}</div>'
              f'<div class="m-soluk">Son bildirim {ortak.kisa_tarih(k.son_bildirim)} · sözleşme {ortak.kisa_tarih(k.bitis)} tarihinde bitiyor</div></div></div>')
        satirlar = [["Kaçarsa", f"Sözleşme {k.otomatik_yenileme_ay} ay aynı şartlarla uzar, yaklaşık <b>{tl_yaz(tutar)}</b> taahhüt "
                                f"({h.e(donem_adi(d.vaka).split()[0])} faturası × {k.otomatik_yenileme_ay})"]]
        if s.sla and s.sla_indirimi:
            satirlar.append(["Performans", f'<span style="color:#B42318">{h.e(donem_adi(d.vaka))} birleşik SLA '
                                           f"{yuzde_yaz(s.sla.birlesik_oran)}</span> (hedef {yuzde_yaz(d.vaka.sla_kurallari[0].hedef_oran)})"])
        if cakisma:
            satirlar.append(["Dikkat", f'{h.e(cakisma.detay["gecerli_kaynak"])} bildirim süresini '
                                       f'{h.e(cakisma.detay["gecerli"])} yaptı (ana sözleşmede farklı)'])
        satirlar.append(["Karar", f"{h.avatar(SATINALMA, 20)} <b>{h.e(KISILER[SATINALMA].ad)}</b> (Satın Alma) · "
                                  f"görüş: {h.e(sahip.ad)}"])
        h.yaz('<div style="margin-top:12px">' + h.tablo([("", "sol"), ("", "sol")],
                                                         [[f'<span class="m-soluk">{a}</span>', b] for a, b in satirlar],
                                                         baslikli=False) + "</div>")
        oneri = ("Koşullu fesih bildirimi gönder, SLA performansına göre yeniden pazarlık aç." if s.sla and s.sla_indirimi
                 else "Yenileme kararından önce performansı ve fiyatları gözden geçir.")
        h.yaz(f'<div class="m-uyari bilgi" style="margin-top:10px"><b>Öneri:</b> {h.e(oneri)}</div>')
        c1, c2, _ = st.columns([1.3, 1.3, 2], vertical_alignment="center")
        if c1.button("Bildirim taslağı hazırla", type="primary", key=f"bildirim_{kod}", disabled=kisi != SATINALMA,
                     width="stretch"):
            d.bildirim_taslagi = bildirim_metni(f, d, s)
            store.kaydet(d)
            h.bildir("Fesih bildirimi taslağı hazırlandı.")
            st.rerun()
        with c2:
            with st.container(key=f"cta2_yenileme_{kod}"):
                nav.link("yenileme", "Yenileme önerisini aç", icon=":material/arrow_forward:", f=kod)
        if kisi != SATINALMA:
            st.caption(f"Yenileme / fesih kararı Satın Alma'dadır ({KISILER[SATINALMA].ad}). Sağ üstten kullanıcıyı değiştirebilirsiniz.")
        if d.bildirim_taslagi:
            st.text_area("Fesih bildirimi taslağı (gönderim kararı Yenileme sayfasında kaydedilir)", d.bildirim_taslagi,
                         height=220, key=f"bildirim_metin_{kod}")
        if d.yenileme_karari:
            h.yaz(f'<div class="m-uyari ok">Satın Alma kararı: <b>{h.e(d.yenileme_karari.karar)}</b> · '
                  f'{h.e(d.yenileme_karari.zaman)}</div>')


def goster(durumlar, sonuclar, kisi) -> None:
    h.sayfa_basi("Fesih ve yenileme tarihleri", "Kritik tarihler",
                 f"Bugün {tarih_yaz(config.demo_today())}. Son bildirim günü kaçarsa sözleşme kendiliğinden uzar. "
                 "30 gün ve altı kırmızı, 90 gün ve altı turuncu.")
    tarihli = [(kod, sonuclar[kod]) for kod in FATURALAR if sonuclar[kod].kritik]
    acil = [(kod, s) for kod, s in tarihli if s.kritik.bulgu and s.kritik.kalan_gun >= 0]
    for kod, s in acil:
        acil_kart(kod, durumlar[kod], s, kisi)
        st.write("")

    h.bolum("Tüm sözleşmeler", "kalan güne göre sıralı")
    satirlar = []
    for kod, s in sorted(tarihli, key=lambda x: x[1].kritik.kalan_gun):
        f, k = FATURALAR[kod], s.kritik
        tonk = h.kalan_gun_tonu(k.kalan_gun, bool(k.otomatik_yenileme_ay))
        satirlar.append((kod, [
            f'<b class="m-sayi" style="color:{h.TONLAR[tonk][0]}">{k.son_bildirim:%d.%m.%Y}</b>',
            f'<span class="m-sayi" style="color:{h.TONLAR[tonk][0]};font-weight:600">{k.kalan_gun} gün</span>',
            nav.linkci("tedarikciler", f.tedarikci, t=kod),
            h.ikili("Fesih bildirimi son günü", f"sözleşme {k.bitis:%d.%m.%Y} tarihinde bitiyor"),
            h.ikili(f"{k.otomatik_yenileme_ay} ay uzar" if k.otomatik_yenileme_ay else "Uzamaz",
                    f"≈ {tl_yaz(yenileme_tutari(s.faturalanan_net, k.otomatik_yenileme_ay))}"),
            h.etiket({"risk": "Acil", "yakin": "Yaklaşıyor", "gri": "Planlı"}[tonk], tonk),
        ]))
    h.satir_tablosu("kritik", [("Son gün", 1, "sol"), ("Kalan", .8, "sol"), ("Tedarikçi", 1.5, "sol"),
                               ("Olay", 2.2, "sol"), ("Kaçarsa", 1.5, "sol"), ("Durum", 1, "sol")], satirlar)
