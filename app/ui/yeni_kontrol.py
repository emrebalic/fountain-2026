"""Yeni kontrol: mevcut bir faturaya belge ekle → yapay zekâ okur → kod hesaplar → sonuç.

Yüklenen belgeler `data/<kod>/yuklenen/` altına kalıcı kaydedilir, belge listelerinde görünür ve açılabilir.
(Sıfırdan yeni tedarikçi / fatura oluşturma henüz yok; SPEC yol haritasında.)
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from mutabik import config, portfolio
from mutabik.engine.money import tl_yaz
from mutabik.extract.extractor import BELGE_TURLERI, belge_cikar, manifest_oku
from mutabik.llm.client import LLMHatasi, OnbellekteYok
from mutabik.portfolio import FATURALAR, KISILER, KONTROL_YETKILILERI, donem_adi

from . import belgeler, h, nav

ADIMLAR = ["Belgeler alındı", "Yapay zekâ okudu", "Kod hesapladı", "Sonuç hazır"]
TUR_IPUCLARI = [("cetvel", "fiyat_cetveli"), ("protokol", "ek_protokol"), ("sozlesme", "sozlesme"), ("sözleşme", "sozlesme"),
                ("fatura", "fatura"), ("kabul", "kabul"), ("cizelge", "kabul"), ("çizelge", "kabul"), ("sayim", "kabul"),
                ("destek", "destek"), ("sla", "destek"), ("olay", "hizmet_kayitlari"), ("teslimat", "hizmet_kayitlari"),
                ("fis", "saha_fisi"), ("fiş", "saha_fisi")]


def tur_tahmini(dosya_adi: str) -> str:
    """Dosya adından belge türü önerisi; kullanıcı her zaman değiştirebilir."""
    ad = dosya_adi.casefold()
    for ipucu, tur in TUR_IPUCLARI:
        if ipucu in ad:
            return tur
    return "saha_fisi" if Path(ad).suffix in {".png", ".jpg", ".jpeg"} else "fatura"


def adim_html(tamam: int) -> str:
    parcalar = []
    for i, ad in enumerate(ADIMLAR):
        if i < tamam:
            renk, zemin, isaret = "#067647", "#ECFDF3", "Tamam"
        elif i == tamam:
            renk, zemin, isaret = "#1E2A4F", "#EEF1F8", "Sırada"
        else:
            renk, zemin, isaret = "#98A2B3", "#F7F8FA", "Bekliyor"
        parcalar.append(f'<div style="padding:8px 12px;background:{zemin};border-left:1px solid #E5E7EB">'
                        f'<div class="m-kucuk" style="color:{renk}">{i + 1}. {isaret}</div>'
                        f'<div style="font-weight:600;color:{renk}">{ad}</div></div>')
    return ('<div style="display:grid;grid-template-columns:repeat(4,1fr);border:1px solid #E5E7EB;border-radius:6px;'
            'overflow:hidden;margin-bottom:14px">' + "".join(parcalar) + "</div>")


def ozet_maddeleri(d, s) -> list[tuple[str, str, str]]:
    v = d.vaka
    if not s.kalemler:
        return [("yakin", "Okundu", "Belgelerde fatura satırı bulunamadı.")]
    belirsiz = sum(1 for x in v.fiyat_kurallari + v.sla_kurallari + v.sure_alanlari + v.kabul_kayitlari if x.belirsiz)
    okundu = "; ".join(f"{k.kalem}: {k.faturalanan_miktar} {k.birim} faturada, {k.onayli_miktar} onaylı" for k in s.kalemler)
    if s.sla:
        okundu += f"; {s.sla.birlesik_basarili}/{s.sla.toplam} kayıt SLA hedefinde"
    okundu += f". {'Belirsiz alan yok' if not belirsiz else f'{belirsiz} belirsiz alan insan onayına ayrıldı'}."
    eslesti = ", ".join([f"fiyat {h.madde_kisa(x.kaynak)}" for x in v.fiyat_kurallari]
                        + [f"SLA {h.madde_kisa(x.kaynak)}" for x in v.sla_kurallari])
    out = [("ok", "Okundu", okundu), ("ok", "Eşleşti", eslesti + "."),
           ("ok", "Hesaplandı", "miktar, fiyat, SLA ve KDV ayrı ayrı (Decimal, kodla).")]
    for m in d.mesajlar:
        durum = {"taslak": "soru taslağı hazır, gönderim onayınızı bekliyor", "gonderildi": "mesaj gitti, cevap bekleniyor",
                 "cevaplandi": "cevap geldi, hesap güncellendi"}[m.durum]
        out.append(("yz", "Soruldu", f"{m.alici_rol}: {durum}."))
    return out


def goster(durumlar, kisi) -> None:
    kodlar = list(FATURALAR)
    secili = st.query_params.get("f")
    h.sayfa_basi("Faturalar / Yeni kontrol", "Yeni fatura kontrolü",
                 "Mevcut bir faturaya belge ekleyin ve kontrolü yeniden çalıştırın. Yapay zekâ belgeleri okur, kod hesaplar.")
    kod = st.selectbox("Fatura", kodlar, index=kodlar.index(secili) if secili in kodlar else 0,
                       format_func=lambda k: f"{FATURALAR[k].tedarikci} · {FATURALAR[k].fatura_no} · {donem_adi(durumlar[k].vaka)}",
                       key="yeni_secim")
    d = durumlar[kod]
    adim_yer = st.empty()
    adim_yer.markdown(h.tek(adim_html(4 if d.vaka else 0)), unsafe_allow_html=True)

    sol, sag = st.columns([1.2, 1], gap="medium")
    with sol:
        with st.container(key=f"kutu_yukle_{kod}"):
            h.yaz('<b style="font-size:14px">Belge ekle</b>')
            yuklenen = st.file_uploader("PDF veya taranmış belge / fotoğraf", type=["pdf", "png", "jpg", "jpeg"],
                                        accept_multiple_files=True, key=f"yukle_{kod}")
            turler = {}
            if yuklenen:
                st.caption("Her belgenin türünü kontrol edin (dosya adından tahmin edildi):")
                for i, dosya in enumerate(yuklenen):
                    tahmin = tur_tahmini(dosya.name)
                    turler[dosya.name] = st.selectbox(dosya.name, list(BELGE_TURLERI), index=list(BELGE_TURLERI).index(tahmin),
                                                      format_func=BELGE_TURLERI.get, key=f"tur_{kod}_{i}_{dosya.name}")
            yetkili = kisi in KONTROL_YETKILILERI
            calistir = st.button("Kontrolü çalıştır", type="primary", width="stretch", key=f"calistir_{kod}",
                                 disabled=not yetkili)
            st.caption("Kontrol yeniden çalıştırılırsa bu faturadaki sorular ve onaylar sıfırlanır. Yüklenen belgeler "
                       "saklanır ve faturanın belge listesinde açılabilir."
                       + ("" if yetkili else f" Kontrolü Muhasebe veya Satın Alma başlatır "
                          f"({', '.join(KISILER[k].ad for k in KONTROL_YETKILILERI)})."))
        belgeler.liste(kod, d.vaka, f"yeni_{kod}", baslik="Bu faturanın belgeleri")

    if calistir:
        adim_yer.markdown(h.tek(adim_html(1)), unsafe_allow_html=True)
        kalemler = manifest_oku(config.DATA_DIR / kod).kalem_listesi
        kaydedilen = []
        try:
            with st.spinner("Yapay zekâ belgeleri okuyor (kaynak ve güven puanıyla)…"):
                # Önce yalnızca yeni belgeler okunur; okunamazsa mevcut sorular ve onaylar korunur.
                for dosya in yuklenen or []:
                    tanim = portfolio.belge_kaydet(kod, dosya.name, dosya.getvalue(), turler[dosya.name])
                    kaydedilen.append(tanim.dosya)
                    belge_cikar(config.DATA_DIR / kod / tanim.dosya, tanim.tur, kalemler)
                adim_yer.markdown(h.tek(adim_html(2)), unsafe_allow_html=True)
                portfolio.durum_hazirla(kod, yeniden=True)
        except OnbellekteYok:
            for dosya in kaydedilen:
                portfolio.belge_kaldir(kod, dosya)
            st.error("Yüklenen belge daha önce okunmadığı için önbellekte yok; internetsiz modda yeni belge okunamaz.")
            st.caption("Yeni belge okumak için .env içinde USE_CACHE=0 yapın ve uygulamayı yeniden başlatın "
                       "(EACHLABS_API_KEY gerekir). Bu faturadaki sorular ve onaylar değiştirilmedi.")
            return
        except LLMHatasi as e:
            for dosya in kaydedilen:
                portfolio.belge_kaldir(kod, dosya)
            st.error(f"Belgeler okunamadı. Ayrıntı: {e}")
            st.caption("İnternet bağlantısını veya .env içindeki EACHLABS_API_KEY'i kontrol edin. "
                       "Bu faturadaki sorular ve onaylar değiştirilmedi.")
            return
        h.bildir("Kontrol tamamlandı." + (f" {len(kaydedilen)} belge eklendi." if kaydedilen else ""))
        st.rerun()

    if d.vaka is None:
        return
    s = portfolio.sonuc(d)
    with sag:
        maddeler = "".join(f'<div style="display:flex;gap:10px;margin-bottom:8px;font-size:13.5px">'
                           f'<i style="width:8px;height:8px;border-radius:50%;background:{h.TONLAR[ton][2]};margin-top:6px;flex-shrink:0"></i>'
                           f'<div><b>{ad}:</b> {h.e(metin)}</div></div>' for ton, ad, metin in ozet_maddeleri(d, s))
        sonuc = (f'<div class="m-uyari risk" style="margin-top:10px">Fazla faturalanan: '
                 f'<b class="m-sayi">{tl_yaz(s.fark_brut)}</b> (KDV dahil)</div>' if s.fark_net > 0 else
                 '<div class="m-uyari ok" style="margin-top:10px">Fark yok; fatura sözleşmeyle uyumlu.</div>')
        h.yaz(f'<div class="m-kutu"><h4>Kontrol özeti</h4>{maddeler}{sonuc}</div>')
        nav.link("faturalar", "Sonucu fatura sayfasında incele", icon=":material/arrow_forward:", f=kod)
