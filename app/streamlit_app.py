"""Mutabık — Streamlit arayüzü.

Gezinme st.navigation + st.page_link ile yapılır (sayfa yenilenmez). Ayrıntı görünümleri aynı sayfanın
sorgu parametreleridir: ?f=<fatura kodu>, ?t=<tedarikçi kodu>, ?q=<arama>. Kullanıcı ?k=AA ile taşınır.
"""

from __future__ import annotations

import streamlit as st

from mutabik import config, portfolio
from mutabik.llm.client import LLMHatasi
from mutabik.portfolio import KISILER, MUHASEBE, ORGANIZASYON, PERSONALAR, PROJELER
from ui import (
    arama,
    fatura,
    genel,
    h,
    harita,
    kritik,
    nav,
    onaylarim,
    pano,
    sozlesmeler,
    takvim,
    tedarikciler,
    yeni_kontrol,
    yenileme,
)

st.set_page_config(page_title="Mutabık", layout="wide", initial_sidebar_state="expanded")
h.css()
h.bildirimleri_goster()

# ---------------- Kullanıcı (persona) ----------------
qk = st.query_params.get("k")
if qk in PERSONALAR:
    st.session_state["kisi"] = qk
kisi = st.session_state.setdefault("kisi", MUHASEBE)
is_sahibi_mi = KISILER[kisi].rol == "İş sahibi"

# ---------------- Veri ----------------
try:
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
qp = st.query_params

# ---------------- Sayfalar ----------------
SAYFALAR = {
    "genel": st.Page(lambda: genel.goster(durumlar, sonuclar, kisi), title="Genel bakış", url_path="genel",
                     default=not is_sahibi_mi),
    "faturalar": st.Page(lambda: pano.goster(durumlar, sonuclar, kisi), title="Faturalar", url_path="faturalar"),
    "fatura": st.Page(lambda: fatura.goster(qp.get("f"), durumlar, sonuclar, kisi), title="Fatura", url_path="fatura"),
    "yeni": st.Page(lambda: yeni_kontrol.goster(durumlar, kisi), title="Yeni kontrol", url_path="yeni-kontrol"),
    "sozlesmeler": st.Page(lambda: sozlesmeler.goster(None, durumlar, sonuclar, kisi), title="Sözleşmeler",
                           url_path="sozlesmeler"),
    "sozlesme": st.Page(lambda: sozlesmeler.goster(qp.get("f"), durumlar, sonuclar, kisi), title="Sözleşme",
                        url_path="sozlesme"),
    "tedarikciler": st.Page(lambda: tedarikciler.goster(None, durumlar, sonuclar), title="Tedarikçiler",
                            url_path="tedarikciler"),
    "tedarikci": st.Page(lambda: tedarikciler.goster(qp.get("t"), durumlar, sonuclar), title="Tedarikçi",
                         url_path="tedarikci"),
    "kritik": st.Page(lambda: kritik.goster(durumlar, sonuclar, kisi), title="Kritik tarihler", url_path="kritik-tarihler"),
    "takvim": st.Page(lambda: takvim.goster(durumlar, sonuclar), title="Takvim", url_path="takvim"),
    "harita": st.Page(lambda: harita.goster(durumlar, sonuclar), title="İlişki haritası", url_path="iliski-haritasi"),
    "yenileme": st.Page(lambda: yenileme.goster(qp.get("f") or "vaka1_atlas_netorbit", durumlar, sonuclar, kisi),
                        title="Yenileme önerisi", url_path="yenileme"),
    "arama": st.Page(lambda: arama.goster(st.session_state.get("son_arama") or qp.get("q", ""), durumlar, sonuclar),
                     title="Arama", url_path="arama"),
    "onaylarim": st.Page(lambda: onaylarim.goster(durumlar, sonuclar, kisi), title="Onayınız gerekenler",
                         url_path="onaylarim", default=is_sahibi_mi),
}
nav.kaydet(SAYFALAR)
aktif = st.navigation(list(SAYFALAR.values()), position="hidden")

# ---------------- Sol menü ----------------
inceleme = sum(1 for kod, d in durumlar.items()
               if portfolio.kolon(d, sonuclar[kod]) in ("İnceleme gerekli", "İş sahibine soruldu"))
acil = sum(1 for s in sonuclar.values() if s.kritik and s.kritik.bulgu and s.kritik.kalan_gun >= 0)
bekleyen = sum(1 for d in durumlar.values() for m in d.mesajlar if m.durum == "gonderildi" and m.alici_rol == KISILER[kisi].ad)

MENU = [
    ("genel", "Genel bakış", ":material/space_dashboard:", 0),
    ("faturalar", "Faturalar", ":material/receipt_long:", inceleme),
    ("sozlesmeler", "Sözleşmeler", ":material/description:", 0),
    ("tedarikciler", "Tedarikçiler", ":material/storefront:", 0),
    ("kritik", "Kritik tarihler", ":material/event_upcoming:", acil),
    ("takvim", "Takvim", ":material/calendar_month:", 0),
    ("harita", "İlişki haritası", ":material/account_tree:", 0),
]
if is_sahibi_mi:
    MENU.insert(0, ("onaylarim", "Onayınız gerekenler", ":material/inbox:", bekleyen))

with st.sidebar:
    ad, alt, _ = ORGANIZASYON
    h.yaz(f'{h.LOGO}<div class="m-org">{h.e(ad)} · {h.e(alt)}</div>')
    sayac_css = []
    menu = st.container(key="menu")
    for anahtar, etiket, ikon, sayi in MENU:
        with menu, st.container(key=f"nav_{anahtar}"):
            nav.link(anahtar, etiket, icon=ikon)
        if sayi:
            renk = {"kritik": "#B42318", "faturalar": "#B54708"}.get(anahtar, "#175CD3")
            sayac_css.append(f'.st-key-nav_{anahtar} a::after{{content:"{sayi}";color:{renk};}}')
    # Etkin menü öğesi: ayrıntı sayfalarında üst sayfa vurgulanır (fatura → Faturalar vb.).
    aktif_anahtar = next((k for k, p in SAYFALAR.items() if p is aktif or p.url_path == aktif.url_path), "")
    ust = nav.UST_SAYFA.get(aktif_anahtar, aktif_anahtar)
    sayac_css.append(f'.st-key-nav_{ust} a{{background:#E8EBF2 !important;}}'
                     f'.st-key-nav_{ust} a span{{color:#1E2A4F !important;font-weight:600 !important;}}')
    st.markdown(f"<style>{''.join(sayac_css)}</style>", unsafe_allow_html=True)
    h.yaz('<div class="m-menu-bas">Projeler</div>' + "".join(
        f'<div class="m-proje"><i style="background:{p.renk}"></i>{h.e(p.ad)}</div>' for p in PROJELER.values()))
    st.write("")
    st.caption(f"{config.demo_today():%d.%m.%Y}")

# ---------------- Üst çubuk: arama ve kullanıcı ----------------


def _ara():
    st.session_state["_arama_git"] = True


@st.dialog("Demoyu sıfırla")
def _sifirla_onayi():
    st.write("Tüm sorular, cevaplar, onaylar ve yüklenen belgeler silinir; faturalar ilk hâline döner.")
    c1, c2 = st.columns(2)
    if c1.button("Vazgeç", width="stretch", key="sifirla_vazgec"):
        st.rerun()
    if c2.button("Sıfırla", type="primary", width="stretch", key="sifirla"):
        portfolio.sifirla_hepsi()
        h.bildir("Demo baştan başlatıldı.")
        st.rerun()


def _kisi_avatari_css(secici: str, kod: str) -> str:
    renk = KISILER[kod].renk
    return (f'{secici} button::before{{content:"{kod}";background:{renk}1F;color:{renk};}}')


c_ara, _, c_kisi = st.columns([5, 2.4, 2.6], vertical_alignment="center")
with c_ara:
    st.text_input("Ara", placeholder="Ara: tedarikçi, fatura no, sözleşme maddesi, belge, kişi (Enter)",
                  label_visibility="collapsed", key="arama_kutusu", on_change=_ara)
with c_kisi, st.container(key="kisi_secici", horizontal_alignment="right"):
    ben = KISILER[kisi]
    css = [_kisi_avatari_css(".st-key-kisi_secici [data-testid='stPopover']", kisi)]
    with st.popover(ben.ad, width="content"):
        h.yaz(f'<div class="m-kisi-bas">{h.avatar(kisi, 36)}<div><b>{h.e(ben.ad)}</b>'
              f'<span class="m-ikincil">{h.e(ben.unvan)} · {h.e(ben.rol)}</span></div></div>'
              '<div class="m-menu-bas" style="margin:10px 2px 4px">Demo kullanıcısını değiştir</div>')
        with st.container(key="kisi_menu"):
            for k in PERSONALAR:
                kk = KISILER[k]
                css.append(_kisi_avatari_css(f".st-key-kisi_sec_{k}", k))
                with st.container(key=f"kisi_sec_{k}"):
                    if st.button(f"{kk.ad} · {kk.unvan}", key=f"kisi_btn_{k}", type="tertiary", width="stretch",
                                 icon=":material/check:" if k == kisi else None, icon_position="right"):
                        if k != kisi:
                            st.session_state["kisi"] = k
                            st.query_params.clear()
                            st.query_params["k"] = k
                            nav.git("onaylarim" if kk.rol == "İş sahibi" else "genel")
        st.divider()
        with st.container(key="kisi_sifirla"):
            if st.button("Demoyu sıfırla", icon=":material/restart_alt:", type="tertiary", key="sifirla_ac",
                         help="Sunum öncesi demoyu ilk hâline döndürür"):
                _sifirla_onayi()
    st.markdown(f"<style>{''.join(css)}</style>", unsafe_allow_html=True)

if st.session_state.pop("_arama_git", False) and st.session_state.get("arama_kutusu", "").strip():
    st.session_state["son_arama"] = st.session_state["arama_kutusu"].strip()
    nav.git("arama", q=st.session_state["son_arama"])

aktif.run()
