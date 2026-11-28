"""Fatura ayrıntısı: tutarlar, bulgular (kaynaklı), kodla hesap, belgeler; takip ajanı ve karar."""

from __future__ import annotations

from datetime import timedelta

import streamlit as st

from mutabik import store
from mutabik.agent import runner, tools
from mutabik.engine.conflicts import ALAN_ADLARI, deger_yaz
from mutabik.engine.deadlines import yenileme_tutari
from mutabik.engine.money import KDV_ORANI, kdv, tarih_yaz, tl, tl_yaz, yuzde_yaz
from mutabik.explain import aciklama_yaz
from mutabik.portfolio import FATURALAR, KISILER, KONTROL_YETKILILERI, MUHASEBE, PROJELER, donem_adi

from . import belgeler, h, kayitlar, nav, ortak
from .pano import yeni_kontrol_dugmesi


def tutar2(x) -> str:
    return f"{tl(x):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def aciklama(d, b) -> str:
    anahtar = f"{b.id}|{b.tutar_net}|{b.aciklama}"
    if anahtar not in d.aciklamalar:
        metin, _ = aciklama_yaz(b)
        d.aciklamalar[anahtar] = metin
        store.kaydet(d)
    return d.aciklamalar[anahtar]


def mesaj_durumu(d, bulgu_id):
    return next((m for m in d.mesajlar if m.bulgu_id == bulgu_id), None)


def bulgu_html(d, s, b) -> str:
    birim = ortak.bulgu_birimi(s, b)
    m = mesaj_durumu(d, b.id)
    durum = ""
    if m and m.durum == "gonderildi":
        durum = h.etiket("İş sahibine soruldu", "yakin")
    elif m and m.durum == "taslak":
        durum = h.etiket("Soru taslağı hazır", "yz")
    elif m and m.durum == "cevaplandi":
        durum = h.etiket(f"{m.cevaplayan or 'İş sahibi'} cevapladı", "ok")

    if b.tur == "miktar_farki":
        kisa = f"Faturada {b.detay.get('faturalanan_miktar')} {birim}, onaylı hizmet kabulünde {b.detay.get('onayli_miktar')} {birim}."
    elif b.tur == "sla_indirimi":
        if b.detay.get("yontem") == "birlesik":
            dayanak = f"{s.sla.toplam} kaydın {s.sla.birlesik_basarili}'i tüm hedefleri tuttu: {yuzde_yaz(s.sla.birlesik_oran)} "
        else:
            dayanak = f"Hedef bazlı en düşük oran {yuzde_yaz(b.detay['kullanilan_oran'])} "
        kisa = (h.e(dayanak) + f"(hedef {yuzde_yaz(b.detay['hedef'])}). Sözleşmeye göre {yuzde_yaz(b.detay['indirim_orani'])} "
                f"indirim uygulanmalı.<br><span class='m-soluk m-kucuk'>Ayrı ayrı: ilk yanıt {yuzde_yaz(s.sla.ilk_yanit_oran)} · "
                f"çözüm {yuzde_yaz(s.sla.cozum_oran)} · birleşik {yuzde_yaz(s.sla.birlesik_oran)} "
                f"(sözleşmedeki yöntem: {kayitlar.YONTEM.get(b.detay.get('yontem'), b.detay.get('yontem'))})</span>")
    else:
        kisa = h.e(b.aciklama)
    ton = "yakin" if b.tur == "eksik_kanit" else "risk"
    kaynaklar = " · ".join(h.e(h.madde_kisa(k)) for k in dict.fromkeys(b.kaynaklar))
    return h.tek(f"""<div style="padding:12px 0;border-top:1px solid #EEF0F3">
      <div style="display:flex;justify-content:space-between;gap:10px;align-items:center">
        <div style="display:flex;gap:8px;align-items:center"><i style="width:8px;height:8px;border-radius:50%;background:{h.TONLAR[ton][2]}"></i>
        <b>{h.e(ortak.bulgu_basligi(b, birim))}</b>{durum}</div>
        <b>{h.tutar(b.tutar_net, ton) if b.tutar_net is not None else ''}</b></div>
      <div style="font-size:13.5px;color:#344054;margin:4px 0 0 16px">{kisa}</div>
      <div style="margin-left:16px">{h.yz_notu(aciklama(d, b))}</div>
      <div class="m-soluk m-kucuk" style="margin-left:16px">Kaynak: {kaynaklar}</div></div>""")


def uyum_satiri(metin: str, sag: str) -> str:
    return (f'<div style="padding:9px 0;border-top:1px solid #EEF0F3;display:flex;justify-content:space-between;font-size:13.5px">'
            f'<span><i style="width:8px;height:8px;border-radius:50%;background:{h.TONLAR["ok"][2]};display:inline-block;'
            f'margin-right:8px"></i>{metin}</span><span style="color:{h.TONLAR["ok"][0]}">{sag}</span></div>')


def hesap_html(s) -> str:
    satirlar = []
    cok = len(s.kalemler) > 1
    for k in s.kalemler:
        on = f"{k.kalem}: " if cok else ""
        for f in k.kabuller:
            if f.kayit.durum == "onayli" and f.bedel is not None:
                ek = f" ({tarih_yaz(f.kayit.baslangic)[:5]}–{tarih_yaz(f.kayit.bitis)[:5]})" if len(k.kabuller) > 1 and not cok else ""
                satirlar.append((f"{on}{f.kayit.miktar} {k.birim} × {tl_yaz(f.birim_fiyat)}{ek}", tutar2(f.bedel), ""))
        if k.belirsiz_miktar:
            satirlar.append((f"{on}Doğrulanamayan {k.belirsiz_miktar} {k.birim}, onay bekliyor (hesaba katılmadı)", "0,00",
                             f"color:{h.TONLAR['yakin'][0]}"))
    if s.sla_indirimi:
        satirlar.append((f"SLA indirimi {yuzde_yaz(s.sla_indirim.indirim_orani)}", "−" + tutar2(s.sla_indirimi),
                         f"color:{h.TONLAR['risk'][0]}"))
    satirlar.append((f"KDV {yuzde_yaz(KDV_ORANI)}", tutar2(kdv(s.dogru_net)), ""))
    govde = "".join(f'<div class="m-hesap"><span>{h.e(a)}</span><span class="tut" style="{st_}">{t}</span></div>'
                    for a, t, st_ in satirlar)
    return (f'<div class="m-kutu"><h4>Hesap <span class="m-soluk m-kucuk" style="font-weight:400">kodla yapıldı, '
            f'Decimal</span></h4>{govde}<div class="m-hesap toplam"><span>Ödenmesi gereken (KDV dahil)</span>'
            f'<span class="tut">{tutar2(s.dogru_brut)} TL</span></div></div>')


def alanlar_tablosu(v) -> None:
    satirlar = kayitlar.kurallar(v) + [x for x in kayitlar.kanitlar(v) if x.grup != "Kayıt"]
    kayit = [x for x in kayitlar.kanitlar(v) if x.grup == "Kayıt"]
    hucreler = [[h.e(x.grup), h.e(x.ne), h.e(x.deger), f'<span class="m-soluk m-kucuk">{h.e(x.kaynak)}</span>',
                 f"{x.kayit.guven:.2f}", h.e(x.durum)] for x in satirlar]
    siniflar = ["belirsiz" if x.belirsiz else "" for x in satirlar]
    if kayit:
        ort = sum(x.kayit.guven for x in kayit) / len(kayit)
        belirsiz = sum(1 for x in kayit if x.belirsiz)
        hucreler.append(["Kayıt", "Olay / destek / teslimat kayıtları", f"{len(kayit)} kayıt (zaman damgalarıyla)",
                         f'<span class="m-soluk m-kucuk">{h.e(kayit[0].kaynak.rsplit(",", 1)[0])}</span>', f"{ort:.2f}",
                         f"{belirsiz} belirsiz" if belirsiz else "Net"])
        siniflar.append("belirsiz" if belirsiz else "")
    h.yaz(h.tablo([("Tür", "sol"), ("Alan", "sol"), ("Değer", "sol"), ("Kaynak", "sol"), ("Güven", "sag"), ("Durum", "sol")],
                  hucreler, siniflar))


def belirsiz_kurallar(v) -> list[tuple[str, str, int, object]]:
    """İnsan onayı bekleyen sözleşme / kayıt alanları: (etiket, liste adı, sıra, kayıt).

    Belirsiz hizmet kabul kayıtları burada yoktur; onları takip ajanı iş sahibine sorar.
    """
    out = []
    for i, k in enumerate(v.fiyat_kurallari):
        if k.belirsiz:
            out.append((f"Birim fiyat {tl_yaz(k.birim_fiyat)}/{k.birim}", "fiyat_kurallari", i, k))
    for i, k in enumerate(v.sla_kurallari):
        if k.belirsiz:
            out.append((f"SLA kuralı (hedef {yuzde_yaz(k.hedef_oran)})", "sla_kurallari", i, k))
    for i, a in enumerate(v.sure_alanlari):
        if a.belirsiz:
            out.append((f"{ALAN_ADLARI[a.alan]}: {deger_yaz(a.alan, a.deger)}", "sure_alanlari", i, a))
    for i, t in enumerate(v.destek_talepleri):
        if t.belirsiz:
            out.append((f"Kayıt {t.id}", "destek_talepleri", i, t))
    return out


def belirsiz_onay_paneli(d, kisi) -> None:
    bekleyen = belirsiz_kurallar(d.vaka)
    if not bekleyen:
        return
    yetkili = kisi in KONTROL_YETKILILERI
    st.markdown(f"**İnsan onayı bekleyen {len(bekleyen)} alan.** Belgeyle karşılaştırıp doğruysa onaylayın; "
                "onaylanana kadar hesaba girmez.")
    for etiket, liste_adi, i, kayit in bekleyen:
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.markdown(f"{h.e(etiket)}  \n<span class='m-soluk m-kucuk'>{h.e(kayit.kaynak)} · güven "
                    f"{kayit.guven:.2f}</span>", unsafe_allow_html=True)
        if c2.button("Onayla", key=f"kural_onay_{d.kod}_{liste_adi}_{i}", disabled=not yetkili, width="stretch"):
            liste = getattr(d.vaka, liste_adi)
            liste[i] = kayit.onayla(KISILER[kisi].ad)
            d.ajan_kaydi.append(store.AjanAdimi(zaman=store.zaman_damgasi(), tur="insan",
                                                metin=f"{KISILER[kisi].ad} belirsiz alanı onayladı: {etiket} ({kayit.kaynak})."))
            store.kaydet(d)
            h.bildir(f"Onaylandı: {etiket}. Hesap güncellendi.")
            st.rerun()
    if not yetkili:
        st.caption(f"Sözleşme alanlarını Muhasebe veya Satın Alma onaylar "
                   f"({', '.join(KISILER[k].ad for k in KONTROL_YETKILILERI)}).")


def talep_metni(v, f, s) -> str:
    kalemler = [f"- {ad}: {tl_yaz(t)}" for ad, t in (("Miktar farkı", s.miktar_farki), ("Fiyat farkı", s.fiyat_farki),
                                                     ("Uygulanmamış SLA indirimi", s.sla_indirimi)) if t]
    return (f"Sayın {v.tedarikci} yetkilisi,\n\n{f.fatura_no} numaralı {donem_adi(v)} faturanız sözleşme, hizmet kabul ve "
            f"SLA kayıtlarına göre kontrol edilmiştir. Faturalanan {tl_yaz(s.faturalanan_net)} net tutar yerine "
            f"{tl_yaz(s.dogru_net)} net ({tl_yaz(s.dogru_brut)} KDV dahil) faturalanması gerekmektedir.\n\n"
            "Fark kalemleri:\n" + "\n".join(kalemler) +
            f"\n\nToplam fark: {tl_yaz(s.fark_net)} net / {tl_yaz(s.fark_brut)} KDV dahil. Düzeltme faturası "
            f"düzenlemenizi rica ederiz.\n\nSaygılarımızla,\n{v.musteri} — Muhasebe")


def takip_karti(kod, d, kisi) -> None:
    f = FATURALAR[kod]
    sahip = KISILER[f.sorumlu]
    with st.container(key=f"kutu_takip_{kod}"):
        durumlar = {m.durum for m in d.mesajlar}
        etiket = ("Cevap bekleniyor", "yakin") if "gonderildi" in durumlar else ("Taslak hazır", "yz") if "taslak" in durumlar \
            else ("Cevaplandı", "ok") if durumlar else ("Soru yok", "gri")
        h.yaz(f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">'
              f'<b style="font-size:14px">Takip ajanı</b>{h.etiket(*etiket)}</div>'
              f'<div class="m-soluk m-kucuk" style="margin-bottom:8px">Eksik kanıtı iş sahibine sorar: '
              f'<b style="color:#111827">{h.e(sahip.ad)}</b>, {h.e(sahip.unvan)}</div>')
        sorulmamis = [b for b in tools.bulgulari_getir(d)["sorulacak_bulgular"] if not b["zaten_soruldu"]]
        if not d.mesajlar and not sorulmamis:
            st.caption("İş sahibine sorulacak bir bulgu yok.")
        if sorulmamis and kisi != sahip.kod:
            if st.button("Soru taslağı hazırlat", key=f"taslak_{kod}", width="stretch"):
                with st.spinner("Ajan bulguları okuyor ve soru yazıyor…"):
                    runner.soru_taslaklari(d)
                store.kaydet(d)
                st.rerun()
        for m in d.mesajlar:
            if m.durum == "taslak":
                h.yaz('<div class="m-yz" style="margin-bottom:4px"><div class="ust">Yapay zekâ taslağı</div>'
                      'Göndermeden önce düzenleyebilirsiniz. Gönderim insan onayıyla yapılır.</div>')
                yeni = st.text_area("Soru taslağı", m.soru, key=f"soru_{kod}_{m.id}", height=120, label_visibility="collapsed")
                st.caption("Kaynak: " + " · ".join(h.madde_kisa(k) for k in m.kaynaklar))
                if st.button(f"Gönder: {m.alici_rol}", type="primary", key=f"gonder_{kod}_{m.id}", width="stretch"):
                    m.soru = yeni.strip()
                    tools.gelen_kutusuna_gonder(d, m.id, insan_onayi=True)
                    runner._kayit(d, "insan", f"{KISILER[kisi].ad} {m.id} mesajını {m.alici_rol} kişisine gönderdi.")
                    store.kaydet(d)
                    h.bildir(f"Soru {m.alici_rol} kişisinin gelen kutusuna gönderildi.")
                    st.rerun()
                continue
            h.yaz(h.yz_notu(m.soru, "Gönderilen soru"))
            if m.durum == "gonderildi":
                st.caption(f"{m.alici_rol} kişisinin cevabı bekleniyor. Sağ üstten kullanıcıyı {sahip.ad} yaparak "
                           "cevap ekranını açabilirsiniz.")
            else:
                h.yaz(f'<div class="m-uyari bilgi" style="margin:6px 0"><b>{h.e(m.cevaplayan or "İş sahibi")}:</b> '
                      f'{h.e(m.cevap or "")}</div>')
                if m.sonuc:
                    (st.success if m.ajan_yorumu in ("onay", "ret") else st.warning)(m.sonuc)
        if d.ajan_kaydi:
            with st.expander("Ajan kaydı"):
                for a in d.ajan_kaydi:
                    st.text(f"{a.zaman} [{a.tur}] {a.metin[:300]}")


def karar_karti(kod, d, s, kisi) -> None:
    f, v = FATURALAR[kod], d.vaka
    with st.container(key=f"kutu_karar_{kod}"):
        onayci = KISILER[MUHASEBE]
        h.yaz(f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">'
              f'<b style="font-size:14px">Karar</b><span style="display:flex;gap:6px;align-items:center" class="m-kucuk">'
              f'{h.avatar(onayci.kod, 22)}<span>Onaylayacak: <b>{h.e(onayci.ad)}</b></span></span></div>')
        onay = d.muhasebe_onayi
        if onay:
            h.yaz(f'<div class="m-uyari ok"><b>{h.e(onay.karar)}</b><br><span class="m-kucuk">{h.e(onay.zaman)}'
                  f'{" · " + h.e(onay.not_) if onay.not_ else ""}</span></div>')
            if kisi == MUHASEBE and onay.geri_alinabilir and st.button("Kararı geri al", key=f"geri_{kod}", width="stretch"):
                d.muhasebe_onayi = None
                store.kaydet(d)
                h.bildir("Karar geri alındı.")
                st.rerun()
            return
        bekleyen = [b for b in s.bulgular if b.tur == "eksik_kanit" and b.durum == "beklemede"]
        if s.fark_net > 0:
            st.markdown(f"{v.tedarikci}'ten **{tl_yaz(s.dogru_brut)}** (KDV dahil) tutarında düzeltme faturası "
                        "istenmesi öneriliyor.")
        else:
            st.markdown("Fatura sözleşmeyle uyumlu; olduğu gibi onaylanabilir.")
        if bekleyen:
            h.yaz(f'<div class="m-uyari yakin">{tl_yaz(s.belirsiz_bedel)} tutarındaki kalem iş sahibinin onayını '
                  "bekliyor; karar öncesi cevabı bekleyin.</div>")
        if kisi != MUHASEBE:
            st.caption(f"Fatura onayı Muhasebe'dedir ({onayci.ad}). Sağ üstten kullanıcıyı değiştirebilirsiniz.")
        yetkili = kisi == MUHASEBE
        if s.fark_net > 0:
            if st.button("Düzeltme faturası iste", type="primary", key=f"duzelt_{kod}", width="stretch", disabled=not yetkili):
                d.muhasebe_onayi = store.Onay(rol="Muhasebe", karar=f"Düzeltme faturası istendi: {tl_yaz(s.fark_net)} net / "
                                              f"{tl_yaz(s.fark_brut)} brüt (simülasyon)", zaman=store.zaman_damgasi(),
                                              ozet={"dogru_net": str(s.dogru_net), "fark_net": str(s.fark_net)}, not_=KISILER[kisi].ad)
                store.kaydet(d)
                h.bildir(f"Düzeltme faturası talebi kaydedildi ({v.tedarikci}).")
                st.rerun()
        if st.button("Olduğu gibi onayla" if s.fark_net > 0 else "Onayla ve ERP'ye gönder",
                     type="secondary" if s.fark_net > 0 else "primary", key=f"oldugu_{kod}", width="stretch", disabled=not yetkili):
            d.muhasebe_onayi = store.Onay(rol="Muhasebe", karar=f"Fatura olduğu gibi onaylandı: {tl_yaz(s.faturalanan_net)} net "
                                          "ve ERP'ye aktarıldı (simülasyon)", zaman=store.zaman_damgasi(), not_=KISILER[kisi].ad)
            store.kaydet(d)
            h.bildir("Fatura onaylandı ve ERP'ye gönderildi (simülasyon).")
            st.rerun()
        if s.fark_net > 0:
            with st.expander("Tedarikçiye gidecek talep metni"):
                st.text(talep_metni(v, f, s))


def fesih_uyarisi(kod, d, s) -> None:
    k = s.kritik
    if not (k and k.bulgu and k.kalan_gun >= 0):
        return
    tutar = yenileme_tutari(s.faturalanan_net, k.otomatik_yenileme_ay)
    h.yaz(f'<div class="m-uyari risk"><b>Fesih bildirimine {k.kalan_gun} gün kaldı</b> · son gün '
          f'{ortak.kisa_tarih(k.son_bildirim)}<br><span class="m-kucuk">Kaçarsa sözleşme {k.otomatik_yenileme_ay} ay uzar '
          f'(yaklaşık {tl_yaz(tutar)}: {h.e(donem_adi(d.vaka).split()[0])} faturası × {k.otomatik_yenileme_ay}).</span></div>')
    nav.link("kritik", "Kritik tarihlerde aç", icon=":material/arrow_forward:")


def goster(kod, durumlar, sonuclar, kisi) -> None:
    if kod not in FATURALAR:
        st.info("Fatura bulunamadı veya seçilmedi.")
        nav.link("faturalar", "Faturalara dön")
        return
    f, d, s = FATURALAR[kod], durumlar[kod], sonuclar[kod]
    v = d.vaka
    metin, ton = ortak.fatura_durumu(d, s)
    donem = donem_adi(v)

    def sag():
        yeni_kontrol_dugmesi(kisi, kod)

    h.sayfa_basi(f"Faturalar / {h.e(f.tedarikci)}",
                 f"{h.e(f.tedarikci)} · {h.e(donem)} faturası {h.etiket(metin, ton)}",
                 f'<span class="m-sayi">{h.e(f.fatura_no)}</span> · {h.e(f.hizmet)} · {h.e(PROJELER[f.proje].ad)} · '
                 f"iş sahibi {h.e(KISILER[f.sorumlu].ad)}", sag=sag, oran=(5, 1.2))
    vade = v.donem_bitis + timedelta(days=f.vade_gun)
    h.serit([
        ("Faturada", tl_yaz(s.faturalanan_brut), "KDV dahil", None),
        ("Olması gereken", tl_yaz(s.dogru_brut), "sözleşmeye göre, KDV dahil", None),
        ("Fazla faturalanan" if s.fark_net > 0 else "Fark", tl_yaz(s.fark_brut) if s.fark_net > 0 else "Yok",
         f"{tl_yaz(s.fark_net)} net + KDV" if s.fark_net > 0 else "sözleşmeyle uyumlu", "risk" if s.fark_net > 0 else "ok"),
        ("Ödeme vadesi", f"{vade:%d.%m.%Y}", f"fatura tarihinden {f.vade_gun} gün", None),
    ])

    sol, sag_kol = st.columns([2.1, 1], gap="medium")
    with sol:
        fatura_bulgulari = ortak.para_bulgulari(s)
        uyumlar = []
        if s.fiyat_farki == 0:
            for kural in v.fiyat_kurallari[:1]:
                uyumlar.append(uyum_satiri(f"Birim fiyat · {tl_yaz(kural.birim_fiyat)}/{kural.birim}",
                                           f"{h.madde_kisa(kural.kaynak)} ile uyumlu"))
        if s.sla and s.sla_indirimi == 0 and s.sla.birlesik_oran is not None:
            uyumlar.append(uyum_satiri(f"SLA · {yuzde_yaz(s.sla.birlesik_oran)}", "hedefin üzerinde"))
        elif not s.sla:
            uyumlar.append(uyum_satiri("SLA maddesi yok", "yalnızca miktar ve fiyat kontrol edildi"))
        if s.miktar_farki == 0 and not s.belirsiz_bedel:
            for k in s.kalemler:
                uyumlar.append(uyum_satiri(f"Miktar · {k.kalem}: {k.faturalanan_miktar} {k.birim}", "kabul kaydıyla uyumlu"))
        with st.spinner("Bulgu açıklamaları yazılıyor…"):
            govde = "".join(bulgu_html(d, s, b) for b in fatura_bulgulari)
        h.yaz(f'<div class="m-kutu"><h4>Bulgular <span class="m-soluk m-kucuk" style="font-weight:400">'
              f'{len(fatura_bulgulari)} bulgu</span></h4>{govde}{"".join(uyumlar)}</div>')
        h.yaz(hesap_html(s))
        belgeler.liste(kod, v, f"fatura_{kod}")
        with st.expander("Çıkarılan alanlar: her alanın kaynağı ve güven puanı (0,80 altı sarı, insan onayına gider)",
                         expanded=bool(belirsiz_kurallar(v))):
            alanlar_tablosu(v)
            belirsiz_onay_paneli(d, kisi)

    with sag_kol:
        takip_karti(kod, d, kisi)
        st.write("")
        karar_karti(kod, d, s, kisi)
        st.write("")
        fesih_uyarisi(kod, d, s)
        for c_ in [b for b in s.bulgular if b.tur == "cakisma"]:
            h.yaz(f'<div class="m-uyari yakin"><b>{h.e(c_.baslik)}</b><br><span class="m-kucuk">'
                  f'{" ↔ ".join(h.e(t["deger"]) for t in c_.detay["taraflar"])} · geçerli: '
                  f'{h.e(c_.detay.get("gecerli") or "karar bekliyor")}</span></div>')
            nav.link("sozlesmeler", "Sözleşmede yan yana gör", icon=":material/arrow_forward:", f=kod)
        st.write("")
        nav.link("tedarikciler", f"{f.tedarikci} tedarikçi sayfası", icon=":material/storefront:", t=kod)
