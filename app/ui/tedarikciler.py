"""Tedarikçiler: liste ve tedarikçi ayrıntısı (iletişim, sözleşme, faturalar, SLA, kritik tarihler, belgeler)."""

from __future__ import annotations

import streamlit as st

from mutabik import renewal
from mutabik.engine.money import D, tarih_yaz, tl_yaz, yuzde_yaz
from mutabik.portfolio import FATURALAR, KISILER, PROJELER, donem_adi

from . import belgeler, h, nav, ortak


def liste(durumlar, sonuclar) -> None:
    farkli = sum(1 for s in sonuclar.values() if s.fark_net > 0)
    ihlal = sum(1 for s in sonuclar.values() if s.sla and s.sla_indirimi)
    h.sayfa_basi("Dış kaynak hizmet tedarikçileri", "Tedarikçiler",
                 f"{len(FATURALAR)} aktif tedarikçi · {farkli} faturada fark · {ihlal} SLA ihlali")
    donem = donem_adi(next(iter(durumlar.values())).vaka)
    satirlar = []
    for kod, f in FATURALAR.items():
        d, s = durumlar[kod], sonuclar[kod]
        temsilci = KISILER[f.tedarikci_kisi]
        metin, ton = ortak.sozlesme_durumu(d, s)
        satirlar.append((kod, [
            nav.linkci("tedarikciler", f.tedarikci, t=kod),
            h.ikili(h.e(f.hizmet), h.e(PROJELER[f.proje].ad)),
            h.ikili(h.e(temsilci.ad), f'<span class="m-kir">{h.e(temsilci.eposta)}</span>'),
            ortak.sla_hucre(d, s),
            h.fark(s.fark_net),
            f'<span class="m-sayi">{s.sure.bitis:%d.%m.%Y}</span>' if s.sure else "—",
            h.etiket(metin, ton),
        ]))
    h.satir_tablosu("tedarikciler", [("Tedarikçi", 1.6, "sol"), ("Hizmet", 1.4, "sol"), ("Temsilci", 2, "sol"),
                                     (f"SLA ({donem.split()[0]})", .9, "sol"), ("Fark", 1, "sag"), ("Bitiş", .9, "sol"),
                                     ("Durum", 1.5, "sol")], satirlar)
    st.caption(ortak.SLA_ACIKLAMA)


def _sla_bolumu(kod, d, s) -> None:
    h.bolum("Hizmet seviyesi (SLA)", "")
    if not (s.sla and s.sla.birlesik_oran is not None):
        h.yaz(f'<div class="m-uyari bilgi">{h.e(ortak.SLA_YOK)}</div>')
        return
    kural = d.vaka.sla_kurallari[0]
    hedef = kural.hedef_oran
    satirlar = [
        ["İlk yanıt", f"≤ {kural.ilk_yanit_dk} dk", f"{s.sla.ilk_yanit_basarili}/{s.sla.toplam}", yuzde_yaz(s.sla.ilk_yanit_oran)],
        ["Çözüm", f"≤ {kural.cozum_dk} dk", f"{s.sla.cozum_basarili}/{s.sla.toplam}", yuzde_yaz(s.sla.cozum_oran)],
        ["<b>Birleşik</b> (iki hedef birlikte)", f"en az {yuzde_yaz(hedef)}", f"{s.sla.birlesik_basarili}/{s.sla.toplam}",
         f'<b style="color:{h.TONLAR["risk" if s.sla.birlesik_oran < hedef else "ok"][0]}">{yuzde_yaz(s.sla.birlesik_oran)}</b>'],
    ]
    h.yaz(h.tablo([("Ölçüt", "sol"), ("Sözleşme hedefi", "sol"), ("Tutan kayıt", "sag"), (donem_adi(d.vaka), "sag")], satirlar))
    st.caption(ortak.SLA_ACIKLAMA + " Oranlar kayıtlardaki zaman damgalarından kodla hesaplanır.")
    a = renewal.analiz(kod)
    if a and a.veri_yeterli:
        gecmis = [[renewal._ay_adi(x["ay"]),
                   f'<span style="color:{h.TONLAR["risk" if D(x["birlesik_sla"]) < a.sla_hedef else "ok"][0]}">'
                   f'{yuzde_yaz(D(x["birlesik_sla"]))}</span>',
                   f'{D(x["kanitsiz_saat"])} saat', tl_yaz(D(x["kanitsiz_tl"]))] for x in a.aylar]
        h.bolum("Son 6 ay", f"{a.hedef_alti_ay_sayisi}/{a.ay_sayisi} ay hedefin altında")
        h.yaz(h.tablo([("Ay", "sol"), ("Birleşik SLA", "sag"), ("Kanıtsız faturalanan", "sag"), ("Tutar", "sag")], gecmis))


def yenileme_karti(kod) -> None:
    """Yenileme önerisi kartı. Öneri yalnızca en az 6 aylık performans geçmişi olan tedarikçide üretilir."""
    a = renewal.analiz(kod)
    if not (a and a.veri_yeterli):
        ay = a.ay_sayisi if a else 0
        h.yaz(f'<div class="m-uyari bilgi m-kucuk"><b>Yenileme önerisi yok.</b> Madde önerisi için en az 6 aylık '
              f'performans geçmişi gerekir; bu tedarikçide {ay} ay var.</div>')
        return
    son = D(a.aylar[-1]["birlesik_sla"])
    with st.container(key=f"kutu_yenileme_{kod}"):
        h.yaz(f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">'
              f'<b style="font-size:15px">Yenileme önerisi hazır</b>{h.rozet("Yapay zekâ taslağı", "yz")}</div>'
              f'<div class="m-kucuk m-soluk" style="margin-bottom:8px">Son 6 aydaki sapmalardan yeni sözleşme için madde '
              f'taslağı. Hukuk birimi onayı gerekir.</div>'
              + h.tablo([("", "sol"), ("", "sag")], [
                  ["SLA hedefin altında", f'<b style="color:{h.TONLAR["risk"][0]}">{a.hedef_alti_ay_sayisi}/{a.ay_sayisi} ay</b>'],
                  ["Son ay birleşik SLA", f'<b style="color:{h.TONLAR["risk"][0]}">{yuzde_yaz(son)}</b> '
                                          f'<span class="m-soluk">(hedef {yuzde_yaz(a.sla_hedef)})</span>'],
                  ["Kanıtsız faturalanan", f"{a.kanitsiz_toplam_saat} saat · {tl_yaz(a.kanitsiz_toplam_tl)}"],
              ], baslikli=False))
        st.write("")
        with st.container(key=f"cta_yenileme_{kod}"):
            nav.link("yenileme", "Yenileme önerisini aç", icon=":material/arrow_forward:", f=kod)


def detay(kod, durumlar, sonuclar) -> None:
    f, d, s = FATURALAR[kod], durumlar[kod], sonuclar[kod]
    v = d.vaka
    temsilci = KISILER[f.tedarikci_kisi]
    sahip = KISILER[f.sorumlu]
    metin, ton = ortak.sozlesme_durumu(d, s)
    h.sayfa_basi("Tedarikçiler", f"{h.e(f.tedarikci)} {h.etiket(metin, ton)}",
                 f"{h.e(f.tedarikci_unvan)} · {h.e(f.hizmet)} · {h.e(PROJELER[f.proje].ad)}")
    h.serit([
        ("Temsilci", h.e(temsilci.ad), f'<span class="m-kir">{h.e(temsilci.eposta)}</span><br>{h.e(temsilci.telefon)}', None),
        ("İş sahibi (Atlas)", h.e(sahip.ad), h.e(sahip.unvan), None),
        (f"{donem_adi(v)} faturası", tl_yaz(s.faturalanan_net), "KDV hariç", None),
        ("Fark", tl_yaz(s.fark_net) if s.fark_net > 0 else "Yok", "ödeme öncesi yakalandı" if s.fark_net > 0 else "uyumlu",
         "risk" if s.fark_net > 0 else "ok"),
    ])

    sol, sag = st.columns([1.7, 1], gap="medium")
    with sol:
        h.bolum("Sözleşme ve fatura", "")
        satirlar = [
            (f"soz_{kod}", [nav.linkci("sozlesmeler", f.sozlesme_adi[0].upper() + f.sozlesme_adi[1:], f=kod),
                            f'<span class="m-sayi">{h.e(f.sozlesme_no)}</span>',
                            f"{tarih_yaz(s.sure.baslangic) if s.sure and s.sure.baslangic else '—'} – "
                            f"{tarih_yaz(s.sure.bitis) if s.sure else '—'}", ""]),
            (f"fat_{kod}", [nav.linkci("faturalar", f"{donem_adi(v)} faturası", f=kod),
                            f'<span class="m-sayi">{h.e(f.fatura_no)}</span>',
                            h.etiket(*ortak.fatura_durumu(d, s)), h.fark(s.fark_net)]),
        ]
        h.satir_tablosu(f"ted_{kod}", [("Kayıt", 1.8, "sol"), ("No", 1.2, "sol"), ("Durum / süre", 1.6, "sol"),
                                       ("Fark", 1, "sag")], satirlar)
        bulgular = ortak.para_bulgulari(s)
        if bulgular:
            h.bolum("Bulgular", f"{len(bulgular)} bulgu")
            h.yaz(h.tablo([("Bulgu", "sol"), ("Açıklama", "sol"), ("Tutar", "sag")],
                          [[f"<b>{h.e(ortak.bulgu_basligi(b, ortak.bulgu_birimi(s, b)))}</b>", h.e(b.aciklama),
                            h.tutar(b.tutar_net, "risk") if b.tutar_net else "—"] for b in bulgular]))
        _sla_bolumu(kod, d, s)
        belgeler.liste(kod, v, f"ted_{kod}")
    with sag:
        h.bolum("Yenileme", "")
        yenileme_karti(kod)
        h.bolum("Kritik tarihler", "")
        k = s.kritik
        if k:
            tonk = h.kalan_gun_tonu(k.kalan_gun, bool(k.otomatik_yenileme_ay))
            h.yaz(h.tablo([("Olay", "sol"), ("Tarih", "sol"), ("Kalan", "sag")], [
                ["Fesih bildirimi son günü", f"{k.son_bildirim:%d.%m.%Y}",
                 f'<b style="color:{h.TONLAR[tonk][0]}">{k.kalan_gun} gün</b>'],
                ["Sözleşme bitişi", f"{k.bitis:%d.%m.%Y}", ""],
                ["Otomatik yenileme", f"{k.otomatik_yenileme_ay} ay" if k.otomatik_yenileme_ay else "yok", ""],
            ]))
        h.bolum("Yükümlülükler", "sözleşmeden")
        if v.yukumlulukler:
            h.yaz(h.tablo([("Kim", "sol"), ("Ne", "sol"), ("Kaynak", "sol")],
                          [[h.e(y.kim), h.e(y.ne), f'<span class="m-soluk m-kucuk">{h.e(h.madde_kisa(y.kaynak))}</span>']
                           for y in v.yukumlulukler]))
        else:
            st.caption("Süreli yükümlülük bulunmadı.")
        h.bolum("Kişiler", "")
        h.yaz(h.tablo([("Taraf", "sol"), ("Kişi", "sol"), ("İletişim", "sol")], [
            ["Tedarikçi", f"{h.e(temsilci.ad)}<span class='m-ikincil'>{h.e(temsilci.unvan)}</span>",
             f"<span class='m-kir'>{h.e(temsilci.eposta)}</span><span class='m-ikincil'>{h.e(temsilci.telefon)}</span>"],
            ["İş sahibi", f"{h.e(sahip.ad)}<span class='m-ikincil'>{h.e(sahip.unvan)}</span>", "Atlas Lojistik"],
        ]))
        st.caption("İletişim bilgileri demo için uydurulmuştur.")


def goster(kod, durumlar, sonuclar) -> None:
    if kod in FATURALAR:
        detay(kod, durumlar, sonuclar)
    else:
        liste(durumlar, sonuclar)
