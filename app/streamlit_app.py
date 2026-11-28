"""Mutabık — Streamlit arayüzü (tasarım: sol menü, üst çubuk, kart tabanlı sayfalar).

Sayfa, fatura ve kişi adres çubuğunda tutulur: ?s=fatura&f=vaka1_atlas_netorbit&k=AA
"""

from __future__ import annotations

import streamlit as st

from mutabik import config, portfolio
from mutabik.llm.client import LLMHatasi
from mutabik.portfolio import KISILER, MUHASEBE, ORGANIZASYON, PERSONALAR, PROJELER
from ui import fatura, h, harita, kritik, onaylarim, pano, sozlesmeler, takvim, tedarikciler, yeni_kontrol, yenileme

st.set_page_config(page_title="Mutabık", page_icon="✅", layout="wide", initial_sidebar_state="expanded")
h.css()
h.bildirimleri_goster()

qp = st.query_params
kisi = qp.get("k") if qp.get("k") in PERSONALAR else MUHASEBE
is_sahibi_mi = KISILER[kisi].rol == "İş sahibi"
sayfa = qp.get("s") or ("onaylarim" if is_sahibi_mi else "pano")

try:
    with st.spinner("Faturalar ve belgeler hazırlanıyor…"):
        durumlar = portfolio.hepsini_hazirla()
except LLMHatasi as hata:
    st.error("Demo belgeleri okunamadı, bu yüzden faturalar hazırlanamadı.")
    st.markdown(
        "- İnternetsiz çalışmak için `.env` dosyasına `USE_CACHE=1` yazın (kayıtlı sonuçlar `data/cache/` altında).\n"
        "- Canlı çalışmak için `.env` içindeki `EACHLABS_API_KEY` ve model adlarını kontrol edin.\n"
        "- Önbellek eksikse bir kez canlı çalıştırın: `uv run python scripts/warm_cache.py`"
    )
    with st.expander("Teknik ayrıntı"):
        st.code(str(hata))
    st.stop()
sonuclar = {kod: portfolio.sonuc(d) for kod, d in durumlar.items()}

# ---------------- Sol menü ----------------
inceleme = sum(1 for kod, d in durumlar.items()
               if portfolio.kolon(d, sonuclar[kod]) in ("İnceleme gerekli", "İş sahibine soruldu"))
kritik_say = sum(1 for s in sonuclar.values() if s.kritik and s.kritik.bulgu and s.kritik.kalan_gun >= 0)
bekleyen_onay = sum(1 for d in durumlar.values() for m in d.mesajlar
                    if m.durum == "gonderildi" and m.alici_rol == KISILER[kisi].ad)

NAV = [
    ("pano", "📥", "Faturalar", inceleme, "kirmizi"),
    ("sozlesmeler", "📄", "Sözleşmeler", 0, None),
    ("takvim", "📅", "Takvim", 0, None),
    ("kritik", "🔔", "Kritik tarihler", kritik_say, "amber"),
    ("tedarikciler", "👥", "Tedarikçiler", 0, None),
    ("harita", "🔗", "İlişki haritası", 0, None),
]
if is_sahibi_mi:
    NAV.insert(0, ("onaylarim", "✋", "Onayınız gerekenler", bekleyen_onay, "mor"))

aktif_nav = {"fatura": "pano", "yeni": "pano", "yenileme": "kritik"}.get(sayfa, sayfa)

with st.sidebar:
    ad, alt, kisa = ORGANIZASYON
    parcalar = [
        '<div class="m-logo"><span class="kutu">✓</span>Mutabık</div>',
        f'<div class="m-org">{h.logo_kutu(kisa, "#E8590C", 40)}<div><div class="ad">{ad}</div><div class="alt">{alt}</div></div></div>',
    ]
    for kod, ikon, etiket, rozet, ton in NAV:
        rozet_html = ""
        if rozet:
            fg, bg = h.TONLAR[ton]
            rozet_html = f'<span class="rozet" style="color:{fg};background:{bg}">{rozet}</span>'
        parcalar.append(f'<a class="m-link" href="{h.link(s=kod)}" target="_self"><div class="m-nav {"aktif" if kod == aktif_nav else ""}">'
                        f'<span class="ikon">{ikon}</span>{etiket}{rozet_html}</div></a>')
    parcalar.append('<div class="m-baslik-kucuk">PROJELER</div>')
    for p in PROJELER.values():
        parcalar.append(f'<div class="m-proje"><span class="nokta" style="background:{p.renk}"></span>{h.e(p.ad)}'
                        f'<span class="ekip">{h.ekip(p.ekip, 24)}</span></div>')
    h.yaz("".join(parcalar))
    st.write("")
    st.caption(f"Demo tarihi: {config.demo_today():%d.%m.%Y} · "
               + ("önbellekten (internetsiz)" if config.use_cache() else "canlı LLM, önbellek açık"))
    with st.popover("Demoyu baştan başlat", width="stretch"):
        st.write("Tüm sorular, cevaplar ve onaylar silinir; faturalar ilk hâline döner.")
        if st.button("Evet, sıfırla", key="sifirla", type="primary", width="stretch"):
            portfolio.sifirla_hepsi()
            h.bildir("Demo baştan başlatıldı.", "🔄")
            st.rerun()

# ---------------- Üst çubuk ----------------
c_ara, c_bos, c_yeni, c_kisi = st.columns([5, 2.3, 1.9, 0.8], vertical_alignment="center")
with c_ara:
    arama = st.text_input("Ara", placeholder="🔍  Fatura, tedarikçi veya madde ara", label_visibility="collapsed", key="arama")
with c_yeni:
    if not is_sahibi_mi:
        h.yaz(f'<a class="m-link" href="{h.link(s="yeni")}" target="_self"><div style="background:#2F6FED;color:#fff;'
              f'border-radius:22px;padding:10px 18px;font-weight:700;text-align:center;white-space:nowrap">＋ Yeni kontrol</div></a>')
with c_kisi, st.container(key="kisi_secici"):
    with st.popover(kisi, help=f"{KISILER[kisi].ad} · {KISILER[kisi].unvan}"):
        st.markdown("**Kullanıcı değiştir**")
        secim = st.radio("Kullanıcı", PERSONALAR, index=PERSONALAR.index(kisi), label_visibility="collapsed",
                         format_func=lambda k: f"{KISILER[k].ad} · {KISILER[k].unvan}")
        if secim != kisi:
            st.query_params.clear()
            st.query_params["k"] = secim
            st.rerun()

# ---------------- Sayfalar ----------------
SAYFALAR = {
    "pano": lambda: pano.goster(durumlar, sonuclar, kisi, arama),
    "yeni": lambda: yeni_kontrol.goster(durumlar, kisi),
    "fatura": lambda: fatura.goster(qp.get("f"), durumlar, sonuclar, kisi),
    "sozlesmeler": lambda: sozlesmeler.goster(qp.get("f"), durumlar, sonuclar),
    "kritik": lambda: kritik.goster(durumlar, sonuclar, kisi),
    "yenileme": lambda: yenileme.goster(qp.get("f") or "vaka1_atlas_netorbit", durumlar, sonuclar, kisi),
    "tedarikciler": lambda: tedarikciler.goster(durumlar, sonuclar),
    "takvim": lambda: takvim.goster(durumlar, sonuclar, qp.get("ay")),
    "harita": lambda: harita.goster(durumlar, sonuclar),
    "onaylarim": lambda: onaylarim.goster(durumlar, sonuclar, kisi),
}
SAYFALAR.get(sayfa, SAYFALAR["pano"])()
