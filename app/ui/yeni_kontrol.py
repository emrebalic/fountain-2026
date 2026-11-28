"""Yeni fatura kontrolü: belgeler → yapay zekâ okur → kod hesaplar → sonuç (adım göstergesiyle)."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import streamlit as st

from mutabik import portfolio, store
from mutabik.engine.money import tl_yaz
from mutabik.extract.extractor import belge_cikar, manifest_oku
from mutabik.llm.client import LLMHatasi, OnbellekteYok
from mutabik.portfolio import FATURALAR, KISILER, KONTROL_YETKILILERI, donem_adi

from . import h

ADIMLAR = ["Belgeler alındı", "Yapay zekâ okudu", "Kod hesapladı", "Sonuç hazır"]
TURLER = {"sozlesme": "Ana sözleşme", "ek_protokol": "Ek protokol", "fatura": "Fatura", "kabul": "Hizmet kabulü",
          "destek": "Destek kayıtları", "saha_fisi": "Saha fişi (görüntü)"}
TUR_IPUCLARI = [("protokol", "ek_protokol"), ("sozlesme", "sozlesme"), ("sözleşme", "sozlesme"), ("fatura", "fatura"),
                ("kabul", "kabul"), ("destek", "destek"), ("sla", "destek"), ("fis", "saha_fisi"), ("fiş", "saha_fisi")]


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
            parcalar.append(f'<div class="ok"><span class="daire" style="background:#1B7F55">✓</span>{ad}</div>')
        elif i == tamam:
            parcalar.append(f'<div class="sira"><span class="daire" style="background:#2F6FED">{i + 1}</span>{ad}</div>')
        else:
            parcalar.append(f'<div class="bekle"><span class="daire" style="background:#C7CBD3">{i + 1}</span>{ad}</div>')
    return '<div class="m-adim">' + "".join(parcalar) + "</div>"


def ozet_maddeleri(d, s) -> list[tuple[str, str, str]]:
    v = d.vaka
    if not s.kalemler:
        return [("#B35C00", "Okundu", "Belgelerde fatura satırı bulunamadı.")]
    k = s.kalemler[0]
    belirsiz = sum(1 for x in v.fiyat_kurallari + v.sla_kurallari + v.sure_alanlari + v.kabul_kayitlari if x.belirsiz)
    okundu = f"{k.faturalanan_miktar} {k.birim} (fatura), {k.onayli_miktar} {k.birim} (onaylı kabul)"
    if s.sla:
        okundu += f", {s.sla.birlesik_basarili}/{s.sla.toplam} talep (SLA)"
    okundu += f". {'Belirsiz alan yok' if not belirsiz else f'{belirsiz} belirsiz alan insan onayına ayrıldı'}."
    eslesti = ", ".join([f"fiyat {h.madde_kisa(x.kaynak)}" for x in v.fiyat_kurallari]
                        + [f"SLA kuralı {h.madde_kisa(x.kaynak)}" for x in v.sla_kurallari])
    out = [("#1B7F55", "Okundu", okundu), ("#1B7F55", "Eşleşti", eslesti + "."),
           ("#1B7F55", "Hesaplandı", "miktar, fiyat, SLA ve KDV ayrı ayrı (Decimal, kodla).")]
    for m in d.mesajlar:
        durum = {"taslak": "soru taslağı hazır, gönderim onayınızı bekliyor", "gonderildi": "mesaj gitti, cevap bekleniyor",
                 "cevaplandi": "cevap geldi, hesap güncellendi"}[m.durum]
        out.append(("#6D5DD3", "Soruldu", f"{m.alici_rol}: {durum}."))
    return out


def goster(durumlar, kisi) -> None:
    belgeli = [k for k, f in FATURALAR.items() if f.belgeli]
    h.yaz(f'<div class="m-kirinti"><a href="{h.link(s="pano")}" target="_self">Faturalar</a> / Yeni kontrol</div>'
          '<div class="m-h1">Yeni fatura kontrolü</div>')
    kod = st.selectbox("Fatura", belgeli, format_func=lambda k: f"{FATURALAR[k].tedarikci} · {FATURALAR[k].hizmet} · {donem_adi(durumlar[k].vaka)}",
                       label_visibility="collapsed", key="yeni_secim")
    f = FATURALAR[kod]
    d = durumlar[kod]

    adim_yer = st.empty()
    adim_yer.markdown(h.tek(adim_html(4 if d.vaka else 0)), unsafe_allow_html=True)
    st.write("")

    sol, sag = st.columns([1, 1], gap="medium")
    with sol:
        with st.container(key=f"kart_yeni_belgeler_{kod}"):
            h.yaz('<div style="font-weight:700;font-size:18px;margin-bottom:10px">Belgeler</div>')
            yuklenen = st.file_uploader("Dosyaları buraya bırakın — PDF, taranmış belge, fotoğraf", type=["pdf", "png", "jpg", "jpeg"],
                                        accept_multiple_files=True, key=f"yukle_{kod}")
            turler = {}
            if yuklenen:
                st.caption("Her belgenin türünü kontrol edin (dosya adından tahmin edildi):")
                for i, dosya in enumerate(yuklenen):
                    tahmin = tur_tahmini(dosya.name)
                    turler[dosya.name] = st.selectbox(dosya.name, list(TURLER), index=list(TURLER).index(tahmin),
                                                      format_func=TURLER.get, key=f"tur_{kod}_{i}_{dosya.name}")
            satirlar = []
            for b in f.belgeler:
                tfg, tbg = h.TONLAR[{"PDF": "kirmizi", "FOTO": "amber", "XML": "mavi", "CSV": "yesil"}[b.tur]]
                satirlar.append(f'<div class="m-belge"><div class="tur" style="color:{tfg};background:{tbg}">{b.tur}</div>'
                                f'<div><div class="ad">{h.e(b.ad)}</div><div class="alt">{h.e(b.aciklama)}</div></div>'
                                f'<div class="sag">{h.pill(b.etiket, "yesil" if b.etiket != "Kurallar" else "mavi")}</div></div>')
            h.yaz("".join(satirlar))
            calistir = st.button("Kontrolü çalıştır", type="primary", width="stretch", key=f"calistir_{kod}",
                                 disabled=kisi not in KONTROL_YETKILILERI)
            st.caption("Kontrol yeniden çalıştırılırsa bu faturadaki sorular ve onaylar sıfırlanır.")

    if calistir:
        adim_yer.markdown(h.tek(adim_html(1)), unsafe_allow_html=True)
        try:
            with st.spinner("Yapay zekâ belgeleri okuyor (kaynak + güven puanıyla)…"):
                # Önce yüklenen belgeler okunur; okuma başarısız olursa mevcut sorular ve onaylar korunur.
                ciktilar = []
                if yuklenen:
                    man = manifest_oku(portfolio.config.DATA_DIR / kod)
                    for dosya in yuklenen:
                        with tempfile.TemporaryDirectory() as tmp:
                            yol = Path(tmp) / dosya.name
                            yol.write_bytes(dosya.getvalue())
                            ciktilar.append((dosya.name, belge_cikar(yol, turler[dosya.name], man.kalem, man.birim)))
                yeni = portfolio.durum_hazirla(kod, yeniden=True)
                for ad, c in ciktilar:
                    for alan in c.__dict__:
                        getattr(yeni.vaka, alan).extend(getattr(c, alan))
                    yeni.vaka.belgeler.append(ad)
                if ciktilar:
                    store.kaydet(yeni)
        except OnbellekteYok:
            st.error("Yüklenen belge daha önce okunmadığı için önbellekte yok; internetsiz modda yeni belge okunamaz.")
            st.caption("Yeni belge yüklemek için .env içinde USE_CACHE=0 yapın ve uygulamayı yeniden başlatın "
                       "(EACHLABS_API_KEY gerekir). Bu faturadaki sorular ve onaylar değiştirilmedi.")
            return
        except LLMHatasi as e:
            st.error(f"Belgeler okunamadı. Ayrıntı: {e}")
            st.caption("İnternet bağlantısını veya .env içindeki EACHLABS_API_KEY'i kontrol edin. "
                       "Bu faturadaki sorular ve onaylar değiştirilmedi.")
            return
        adim_yer.markdown(h.tek(adim_html(2)), unsafe_allow_html=True)
        time.sleep(0.3)
        adim_yer.markdown(h.tek(adim_html(3)), unsafe_allow_html=True)
        time.sleep(0.3)
        st.rerun()

    if d.vaka is None:
        return
    s = portfolio.sonuc(d)
    with sag:
        maddeler = "".join(f'<div style="display:flex;gap:10px;margin-bottom:10px"><span style="width:10px;height:10px;border-radius:50%;'
                           f'background:{renk};margin-top:7px;flex-shrink:0"></span><div><b>{ad}:</b> {h.e(metin)}</div></div>'
                           for renk, ad, metin in ozet_maddeleri(d, s))
        fark_kutu = (f'<div style="background:#FDECEC;border-radius:14px;padding:16px 20px;display:flex;align-items:center;justify-content:space-between;margin-top:14px">'
                     f'<div><div style="color:#C92A2A">Fazla faturalanan</div><div style="color:#C92A2A;font-size:34px;font-weight:800">{tl_yaz(s.fark_brut)}</div></div>'
                     f'<a class="m-link" href="{h.link(s="fatura", f=kod)}" target="_self"><div style="background:#2F6FED;color:#fff;border-radius:22px;padding:12px 22px;font-weight:700">Sonucu incele</div></a></div>'
                     if s.fark_net > 0 else
                     f'<div style="background:#E6F6EE;border-radius:14px;padding:16px 20px;margin-top:14px;color:#1B7F55;font-weight:700">Fark yok · '
                     f'<a href="{h.link(s="fatura", f=kod)}" target="_self">Sonucu incele</a></div>')
        h.yaz(f'<div class="m-kart"><h3>Kontrol özeti</h3>{maddeler}{fark_kutu}</div>')
        if kisi not in KONTROL_YETKILILERI:
            st.caption("Kontrolü Muhasebe veya Satın Alma başlatır ("
                       + ", ".join(KISILER[k].ad for k in KONTROL_YETKILILERI) + ").")
