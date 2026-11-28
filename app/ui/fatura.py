"""Fatura detayı: tutarlar, bulgular (kaynaklı), kodla hesap, belgeler; takip ajanı ve karar."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from mutabik import config, store
from mutabik.agent import runner, tools
from mutabik.engine.conflicts import ALAN_ADLARI, deger_yaz
from mutabik.engine.deadlines import yenileme_tutari
from mutabik.engine.money import KDV_ORANI, kdv, tarih_yaz, tl, tl_yaz, yuzde_yaz
from mutabik.explain import aciklama_yaz
from mutabik.extract.reader import pdf_metni
from mutabik.portfolio import AYLAR, FATURALAR, KISILER, KONTROL_YETKILILERI, MUHASEBE, PROJELER, donem_adi, kolon

from . import h

DURUM_ETIKETI = {
    "İnceleme gerekli": ("İNCELEME GEREKLİ", "kirmizi"),
    "İş sahibine soruldu": ("İŞ SAHİBİNE SORULDU", "amber"),
    "Uyumlu": ("UYUMLU", "yesil"),
    "ERP'ye gönderildi": ("ONAYLANDI", "gri"),
}


YONTEM_ADI = {"birlesik": "birleşik", "hedef_bazli": "hedef bazlı", "belirsiz": "belirsiz"}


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


def bulgu_html(d, s, b, birim: str) -> str:
    kaynak_ciplari = "".join(h.pill(h.madde_kisa(k), "mavi") for k in dict.fromkeys(b.kaynaklar))
    m = mesaj_durumu(d, b.id)
    if m and m.durum == "gonderildi":
        kaynak_ciplari += h.pill("İş sahibine soruldu", "amber")
    elif m and m.durum == "taslak":
        kaynak_ciplari += h.pill("Soru taslağı hazır", "mor")
    elif m and m.durum == "cevaplandi":
        kaynak_ciplari += h.pill(f"{m.cevaplayan or 'İş sahibi'} cevapladı", "yesil")

    if b.tur == "miktar_farki":
        baslik = f"Kanıtsız {b.detay.get('fark_miktar')} {birim}"
        kisa = f"Faturada {b.detay.get('faturalanan_miktar')} {birim}, onaylı kabulde {b.detay.get('onayli_miktar')} {birim}."
    elif b.tur == "sla_indirimi":
        baslik = "Uygulanmayan SLA indirimi"
        if b.detay.get("yontem") == "birlesik":
            dayanak = f"{s.sla.toplam} talebin {s.sla.birlesik_basarili}'si tüm hedefleri tuttu: {yuzde_yaz(s.sla.birlesik_oran)} "
        else:
            dayanak = f"Hedef bazlı en düşük oran {yuzde_yaz(b.detay['kullanilan_oran'])} "
        kisa = (dayanak +
                f"(hedef {yuzde_yaz(b.detay['hedef'])}). {yuzde_yaz(b.detay['indirim_orani'])} indirim uygulanmalı."
                f"<br><span style='color:#6B7280;font-size:13px'>Hedef bazlı: ilk yanıt {yuzde_yaz(s.sla.ilk_yanit_oran)} · "
                f"çözüm {yuzde_yaz(s.sla.cozum_oran)} · birleşik {yuzde_yaz(s.sla.birlesik_oran)} "
                f"(sözleşme yöntemi: {YONTEM_ADI.get(b.detay.get('yontem'), b.detay.get('yontem'))})</span>")
    elif b.tur == "fiyat_farki":
        baslik = "Yeni fiyat geçerlilik tarihinden önce uygulanmış"
        kisa = h.e(b.aciklama)
    elif b.detay.get("miktar"):
        baslik = f"Doğrulanamayan {b.detay['miktar']} {b.detay.get('birim', birim)}"
        kisa = h.e(b.aciklama)
    else:
        baslik = b.baslik
        kisa = h.e(b.aciklama)
    ton = "amber" if b.tur == "eksik_kanit" else "kirmizi"
    fg, bg = h.TONLAR[ton]
    yz = aciklama(d, b)
    return h.tek(f"""
    <div class="m-bulgu"><div class="ikon" style="color:{fg};background:{bg}">!</div><div class="gov">
      <div class="bas"><span>{h.e(baslik)}</span><span style="color:{fg}">{tl_yaz(b.tutar_net) if b.tutar_net is not None else ''}</span></div>
      <div class="aci">{kisa}</div>
      <div class="yz">✦ {h.e(yz)}</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap">{kaynak_ciplari}</div>
    </div></div>""")


def uyum_satiri(metin: str, sag: str) -> str:
    return h.tek(f"""<div class="m-bulgu" style="align-items:center"><div class="ikon" style="color:#1B7F55;background:#E6F6EE">✓</div>
    <div class="gov" style="display:flex;justify-content:space-between"><span style="font-weight:700">{metin}</span>
    <span style="color:#1B7F55;font-weight:600">{sag}</span></div></div>""")


def hesap_html(v, s) -> str:
    satirlar = []
    for k in s.kalemler:
        for f in k.kabuller:
            if f.kayit.durum == "onayli" and f.bedel is not None:
                ek = f" ({tarih_yaz(f.kayit.baslangic)[:5]}–{tarih_yaz(f.kayit.bitis)[:5]})" if len(k.kabuller) > 1 else ""
                satirlar.append((f"{f.kayit.miktar} {k.birim} × {tl_yaz(f.birim_fiyat)}{ek}", tutar2(f.bedel), ""))
        if k.belirsiz_miktar:
            satirlar.append((f"Doğrulanamayan {k.belirsiz_miktar} {k.birim} — onay bekliyor, hesaba katılmadı", "0,00", "color:#B35C00"))
    if s.sla_indirimi:
        oran = yuzde_yaz(s.sla_indirim.indirim_orani)
        satirlar.append((f"SLA indirimi {oran}", "-" + tutar2(s.sla_indirimi), "color:#C92A2A"))
    satirlar.append((f"KDV {yuzde_yaz(KDV_ORANI)}", tutar2(kdv(s.dogru_net)), ""))
    govde = "".join(f'<div class="m-hesap"><span>{h.e(a)}</span><span class="tut" style="{st_}">{t}</span></div>' for a, t, st_ in satirlar)
    return h.tek(f"""<div class="m-kart"><h3>Hesap <span style="font-size:13px;color:#6B7280;font-weight:500">kodla yapıldı</span></h3>
    {govde}<div class="m-hesap toplam"><span>Ödenmesi gereken</span><span class="tut">{tutar2(s.dogru_brut)} TL</span></div></div>""")


def durum_yaz(k) -> str:
    if getattr(k, "insan_onayi", False):
        return f"Onaylandı ({k.onaylayan})"
    return "Belirsiz — insan onayı bekliyor" if k.belirsiz else "Net"


def alanlar_tablosu(v) -> None:
    satirlar = []
    for k in v.fiyat_kurallari:
        gec = f"{tarih_yaz(k.gecerlilik_baslangic)}'dan itibaren" if k.gecerlilik_baslangic else "sözleşme süresince"
        satirlar.append(("Birim fiyat", f"{tl_yaz(k.birim_fiyat)}/{k.birim} ({gec})", k))
    for k in v.sla_kurallari:
        satirlar.append(("SLA", f"İlk yanıt ≤ {k.ilk_yanit_dk} dk, çözüm ≤ {k.cozum_dk} dk, {k.hesaplama_yontemi} hedef {yuzde_yaz(k.hedef_oran)}", k))
    for a in v.sure_alanlari:
        satirlar.append((ALAN_ADLARI[a.alan], deger_yaz(a.alan, a.deger), a))
    for f in v.fatura_satirlari:
        satirlar.append(("Fatura satırı", f"{f.miktar} {f.birim} × {tl_yaz(f.birim_fiyat)}", f))
    for k in v.kabul_kayitlari:
        satirlar.append(("Hizmet kabulü", f"{k.miktar} ({tarih_yaz(k.baslangic)}–{tarih_yaz(k.bitis)})", k))
    if v.destek_talepleri:
        ort = sum(t.guven for t in v.destek_talepleri) / len(v.destek_talepleri)
        satirlar.append(("Destek kayıtları", f"{len(v.destek_talepleri)} talep (zaman damgalarıyla)",
                         type("T", (), {"kaynak": v.destek_talepleri[0].kaynak.rsplit(",", 1)[0], "guven": ort,
                                        "belirsiz": any(t.belirsiz for t in v.destek_talepleri), "insan_onayi": False})()))
    df = pd.DataFrame([{"Alan": a, "Değer": dg, "Kaynak": k.kaynak, "Güven": f"{k.guven:.2f}", "Durum": durum_yaz(k)}
                       for a, dg, k in satirlar])
    stil = df.style.apply(lambda r: ["background-color:#FFF3BF" if r["Durum"].startswith("Belirsiz") else "" for _ in r], axis=1)
    st.dataframe(stil, hide_index=True, width="stretch")


def belirsiz_kurallar(v) -> list[tuple[str, str, int, object]]:
    """İnsan onayı bekleyen sözleşme / destek kayıtları: (etiket, liste adı, sıra, kayıt).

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
            out.append((f"Destek talebi {t.id}", "destek_talepleri", i, t))
    return out


def belirsiz_onay_paneli(d, kisi) -> None:
    bekleyen = belirsiz_kurallar(d.vaka)
    if not bekleyen:
        return
    yetkili = kisi in KONTROL_YETKILILERI
    st.markdown(f"**İnsan onayı bekleyen {len(bekleyen)} alan** — belgeyle karşılaştırıp doğruysa onaylayın; "
                "onaylanana kadar hesaba girmez.")
    for etiket, liste_adi, i, kayit in bekleyen:
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.markdown(f"{h.e(etiket)}  \n<span style='color:#6B7280;font-size:13px'>{h.e(kayit.kaynak)} · güven "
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
    with st.container(key=f"kart_takip_{kod}"):
        durumlar = {m.durum for m in d.mesajlar}
        etiket = ("Bekleniyor", "amber") if "gonderildi" in durumlar else ("Taslak hazır", "mor") if "taslak" in durumlar \
            else ("Cevaplandı", "yesil") if durumlar else ("Soru yok", "gri")
        h.yaz(f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:12px"><span style="font-size:20px">💬</span>'
              f'<span style="font-weight:700;font-size:18px">Takip ajanı</span><span style="margin-left:auto">{h.pill(*etiket)}</span></div>'
              f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">{h.avatar(sahip.kod)}'
              f'<b>{sahip.ad}</b><span style="color:#6B7280">· {sahip.unvan}, iş sahibi</span></div>')
        sorulmamis = [b for b in tools.bulgulari_getir(d)["sorulacak_bulgular"] if not b["zaten_soruldu"]]
        if not d.mesajlar and not sorulmamis:
            st.caption("İş sahibine sorulacak bir bulgu yok.")
        if sorulmamis and kisi != sahip.kod:
            if st.button("Ajan: soru taslağı hazırla", key=f"taslak_{kod}", width="stretch"):
                with st.spinner("Ajan bulguları okuyor ve soru yazıyor…"):
                    runner.soru_taslaklari(d)
                store.kaydet(d)
                st.rerun()
        for m in d.mesajlar:
            if m.durum == "taslak":
                yeni = st.text_area("Soru taslağı (göndermeden önce düzenleyebilirsiniz)", m.soru, key=f"soru_{kod}_{m.id}", height=120)
                st.caption("Kaynak: " + " · ".join(h.madde_kisa(k) for k in m.kaynaklar))
                if st.button(f"Gönder → {m.alici_rol}", type="primary", key=f"gonder_{kod}_{m.id}", width="stretch"):
                    m.soru = yeni.strip()
                    tools.gelen_kutusuna_gonder(d, m.id, insan_onayi=True)
                    runner._kayit(d, "insan", f"{KISILER[kisi].ad} {m.id} mesajını {m.alici_rol} kişisine gönderdi.")
                    store.kaydet(d)
                    h.bildir(f"Soru {m.alici_rol} kişisinin gelen kutusuna gönderildi.", "📨")
                    st.rerun()
                continue
            h.yaz(f'<div style="background:#EFEDFD;border-radius:14px;padding:12px 16px;margin-bottom:10px;color:#2A2350">{h.e(m.soru)}</div>')
            if m.durum == "gonderildi":
                h.yaz(f'<div style="color:#6B7280;font-size:13.5px;margin-bottom:8px">{h.e(m.alici_rol)} kişisinin cevabı bekleniyor. '
                      f'<a href="{h.link(s="onaylarim", k=sahip.kod)}" target="_self">{h.e(sahip.ad)} olarak aç →</a></div>')
            else:
                h.yaz(f'<div style="background:#F3F5F9;border-radius:14px;padding:12px 16px;margin-bottom:8px">'
                      f'<b>{h.e(m.cevaplayan or "İş sahibi")}:</b> {h.e(m.cevap or "")}</div>')
                if m.sonuc:
                    (st.success if m.ajan_yorumu in ("onay", "ret") else st.warning)(m.sonuc)
        if d.ajan_kaydi:
            with st.expander("Ajan kaydı"):
                for a in d.ajan_kaydi:
                    st.text(f"{a.zaman} [{a.tur}] {a.metin[:300]}")


def karar_karti(kod, d, s, kisi) -> None:
    f, v = FATURALAR[kod], d.vaka
    with st.container(key=f"kart_karar_{kod}"):
        onayci = KISILER[MUHASEBE]
        h.yaz(f'<div style="font-weight:700;font-size:18px;margin-bottom:10px">Karar</div>'
              f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">{h.avatar(onayci.kod)}'
              f'<span style="color:#6B7280">Onaylayacak:</span><b>{h.e(onayci.ad)}</b></div>')
        onay = d.muhasebe_onayi
        if onay:
            st.success(f"✅ {onay.karar} — {onay.zaman}")
            if kisi == MUHASEBE and onay.geri_alinabilir and st.button("Kararı geri al", key=f"geri_{kod}", width="stretch"):
                d.muhasebe_onayi = None
                store.kaydet(d)
                h.bildir("Karar geri alındı.", "↩️")
                st.rerun()
            return
        bekleyen = [b for b in s.bulgular if b.tur == "eksik_kanit" and b.durum == "beklemede"]
        if s.fark_net > 0:
            st.write(f"{v.tedarikci}'ten {tl_yaz(s.dogru_brut)}'lik düzeltme faturası istenmesi öneriliyor.")
        else:
            st.write("Fatura sözleşmeyle uyumlu; olduğu gibi onaylanabilir.")
        if bekleyen:
            st.warning(f"{tl_yaz(s.belirsiz_bedel)} tutarındaki kalem iş sahibinin onayını bekliyor; karar öncesi cevabı bekleyin.")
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


def fesih_karti(kod, d, s) -> None:
    k = s.kritik
    if not (k and k.bulgu and k.kalan_gun >= 0):
        return
    tutar = yenileme_tutari(s.faturalanan_net, k.otomatik_yenileme_ay)
    h.yaz(f"""<a class="m-link" href="{h.link(s='kritik')}" target="_self"><div class="m-uyari">
      <div class="m-gun"><div class="s">{k.kalan_gun}</div><div class="y">gün</div></div>
      <div><div style="font-weight:700;color:#7A3E00">Fesih bildirimi · {k.son_bildirim.day} {AYLAR[k.son_bildirim.month - 1]}</div>
      <div style="color:#7A3E00;font-size:14px">Kaçarsa sözleşme {k.otomatik_yenileme_ay} ay uzar (≈ {tl_yaz(tutar)}, {h.e(donem_adi(d.vaka).split()[0])} faturası × {k.otomatik_yenileme_ay})</div></div>
    </div></a>""")


def goster(kod, durumlar, sonuclar, kisi) -> None:
    if kod not in FATURALAR:
        st.info("Fatura bulunamadı veya seçilmedi.")
        h.yaz(f'<a href="{h.link(s="pano")}" target="_self">← Fatura panosuna dön</a>')
        return
    f, d, s = FATURALAR[kod], durumlar[kod], sonuclar[kod]
    v = d.vaka
    proje = PROJELER[f.proje]
    etiket, ton = DURUM_ETIKETI[kolon(d, s)]
    birim = v.fatura_satirlari[0].birim if v.fatura_satirlari else ""
    donem = donem_adi(v)

    h.yaz(f'<div class="m-kirinti"><a href="{h.link(s="pano")}" target="_self">Faturalar</a> / {h.e(f.tedarikci)} / {donem}</div>'
          f'<div class="m-h1">{h.e(f.tedarikci.split()[0])} · {donem} faturası {h.durum_etiketi(etiket, ton)}</div>'
          f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">{h.proje_cipi(f.proje)}{h.ekip(proje.ekip)}'
          f'<span style="color:#6B7280">Projede {len(proje.ekip)} kişi</span></div>')

    sol, sag = st.columns([2.15, 1], gap="medium")
    with sol:
        c = st.columns(3)
        c[0].markdown(h.tek(f'<div class="m-metrik"><div class="et">Faturada</div><div class="deg">{tl_yaz(s.faturalanan_brut)}</div>'
                            f'<div class="alt">KDV dahil</div></div>'), unsafe_allow_html=True)
        c[1].markdown(h.tek(f'<div class="m-metrik"><div class="et">Olması gereken</div><div class="deg">{tl_yaz(s.dogru_brut)}</div>'
                            f'<div class="alt">Sözleşmeye göre</div></div>'), unsafe_allow_html=True)
        if s.fark_net > 0:
            c[2].markdown(h.tek(f'<div class="m-metrik kirmizi"><div class="et">Fazla faturalanan</div><div class="deg">{tl_yaz(s.fark_brut)}</div>'
                                f'<div class="alt">{tl_yaz(s.fark_net)} net + KDV</div></div>'), unsafe_allow_html=True)
        else:
            c[2].markdown(h.tek('<div class="m-metrik" style="background:#E6F6EE"><div class="et" style="color:#1B7F55">Fark</div>'
                                '<div class="deg" style="color:#1B7F55">Yok</div><div class="alt">Sözleşmeyle uyumlu</div></div>'), unsafe_allow_html=True)
        st.write("")

        fatura_bulgulari = [b for b in s.bulgular if b.tur in ("miktar_farki", "fiyat_farki", "sla_indirimi", "eksik_kanit")]
        govde = "".join(bulgu_html(d, s, b, birim) for b in fatura_bulgulari)
        uyumlar = []
        if s.fiyat_farki == 0:
            for kural in v.fiyat_kurallari[:1]:
                uyumlar.append(uyum_satiri(f"Birim fiyat · {tl_yaz(kural.birim_fiyat)}/{kural.birim}", f"{h.madde_kisa(kural.kaynak)} ile uyumlu"))
        if s.sla and s.sla_indirimi == 0 and s.sla.birlesik_oran is not None:
            uyumlar.append(uyum_satiri(f"SLA · {yuzde_yaz(s.sla.birlesik_oran)}", "hedefin üzerinde"))
        if s.miktar_farki == 0 and not s.belirsiz_bedel:
            for k in s.kalemler:
                uyumlar.append(uyum_satiri(f"Miktar · {k.faturalanan_miktar} {k.birim}", "kabul kaydıyla uyumlu"))
        with st.spinner("Bulgu açıklamaları yazılıyor…"):
            h.yaz(f'<div class="m-kart"><h3>Bulgular <span class="m-pill" style="background:#EEF0F4">{len(fatura_bulgulari)}</span></h3>'
                  f'{govde}{"".join(uyumlar)}</div>')
        h.yaz(hesap_html(v, s))

        with st.container(key=f"kart_belgeler_{kod}"):
            h.yaz('<div style="font-weight:700;font-size:18px;margin-bottom:10px">Belgeler</div>')
            satirlar = []
            for b in f.belgeler:
                tfg, tbg = h.TONLAR[{"PDF": "kirmizi", "FOTO": "amber", "XML": "mavi", "CSV": "yesil"}[b.tur]]
                satirlar.append(f'<div class="m-belge"><div class="tur" style="color:{tfg};background:{tbg}">{b.tur}</div>'
                                f'<div><div class="ad">{h.e(b.ad)}</div><div class="alt">{h.e(b.aciklama)}</div></div>'
                                f'<div class="sag">{h.pill(b.etiket, "yesil" if b.etiket != "Kurallar" else "mavi")}</div></div>')
            h.yaz("".join(satirlar))
            with st.expander("Çıkarılan alanlar — her alanın kaynağı ve güven puanı (0,80 altı sarı, insan onayına gider)",
                             expanded=bool(belirsiz_kurallar(v))):
                alanlar_tablosu(v)
                belirsiz_onay_paneli(d, kisi)
            if f.belgeli:
                with st.expander("Belgeyi görüntüle"):
                    secim = st.selectbox("Belge", [b.ad for b in f.belgeler], key=f"onizle_{kod}", label_visibility="collapsed")
                    yol = config.DATA_DIR / kod / secim
                    if yol.suffix.lower() == ".pdf":
                        st.text(pdf_metni(yol))
                    else:
                        st.image(str(yol), width=480)

    with sag:
        takip_karti(kod, d, kisi)
        karar_karti(kod, d, s, kisi)
        fesih_karti(kod, d, s)
        cakisma = [b for b in s.bulgular if b.tur == "cakisma"]
        for c_ in cakisma:
            h.yaz(f'<a class="m-link" href="{h.link(s="sozlesmeler", f=kod)}" target="_self"><div class="m-kart" style="background:#FFF4E5;border-color:#F8DDB3">'
                  f'<b style="color:#7A3E00">⚠ {h.e(c_.baslik)}</b><div style="color:#7A3E00;font-size:14px;margin-top:4px">'
                  f'{" ↔ ".join(t["deger"] for t in c_.detay["taraflar"])} · geçerli: {c_.detay.get("gecerli") or "karar bekliyor"}</div></div></a>')
